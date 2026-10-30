"""Incident engine: groups observations into incidents with an explicit lifecycle.

Lifecycle and transition rules (all times on the observation clock):

  DETECTED      opened by the first trigger observation for (source, category).
  INVESTIGATING DETECTED and still active ``confirm_s`` after start (not a blip),
                or re-triggered while RECOVERING.
  RECOVERING    no state-condition outstanding AND no trigger for ``quiet_s``.
  RESOLVED      RECOVERING continued for ``recovery_s`` with no re-trigger.
                This is the recovery verification: "service came back" alone
                is not enough, it must stay clean for ``recovery_s``.

Two kinds of triggers:
  state triggers (e.g. BRIGHTNESS_LOW) stay active until a matching clear
  observation arrives; point triggers (e.g. FRAME_GAP) are momentary and count
  as "active" only for ``quiet_s``.

Dedup: at most one unresolved incident per (source, category). Repeats are added
as symptoms. A FRAME_GAP during a STREAM_UNAVAILABLE incident is a symptom of
that outage, not a separate incident.

IDs are sequential per engine (INC-0001...). Persistence (later) will need
globally unique IDs.
"""
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from app.logging_setup import log_event
from app.monitoring.stream_health import Observation


class State(str, Enum):
    DETECTED = "DETECTED"
    INVESTIGATING = "INVESTIGATING"
    RECOVERING = "RECOVERING"
    RESOLVED = "RESOLVED"


# observation kind -> (category, is_state_trigger, severity)
TRIGGERS: dict[str, tuple[str, bool, str]] = {
    "STREAM_STALLED": ("STREAM_UNAVAILABLE", True, "HIGH"),
    "FRAME_GAP": ("FRAME_DELIVERY_DELAY", False, "MEDIUM"),
    "FRAME_LATENCY_HIGH": ("FRAME_DELIVERY_DELAY", True, "MEDIUM"),
    "FROZEN_FRAMES": ("POSSIBLE_FROZEN_STREAM", True, "HIGH"),
    "BRIGHTNESS_LOW": ("IMAGE_BRIGHTNESS_DEGRADED", True, "MEDIUM"),
    "BLUR_SUSPECTED": ("IMAGE_BLUR_SUSPECTED", True, "LOW"),
    "INFERENCE_SERVICE_DOWN": ("INFERENCE_SERVICE_UNAVAILABLE", True, "HIGH"),
    "INFERENCE_LATENCY_HIGH": ("INFERENCE_LATENCY_ELEVATED", True, "MEDIUM"),
    "RESOURCE_HIGH": ("RESOURCE_PRESSURE", True, "MEDIUM"),
}
# clear observation kind -> trigger kind it clears
CLEARS: dict[str, str] = {
    "STREAM_RESUMED": "STREAM_STALLED",
    "FRAME_LATENCY_NORMAL": "FRAME_LATENCY_HIGH",
    "FROZEN_CLEARED": "FROZEN_FRAMES",
    "BRIGHTNESS_NORMAL": "BRIGHTNESS_LOW",
    "BLUR_CLEARED": "BLUR_SUSPECTED",
    "INFERENCE_SERVICE_RECOVERED": "INFERENCE_SERVICE_DOWN",
    "INFERENCE_LATENCY_NORMAL": "INFERENCE_LATENCY_HIGH",
    "RESOURCE_NORMAL": "RESOURCE_HIGH",
}
# A gap right after an outage belongs to the outage.
ABSORBED_BY: dict[str, str] = {"FRAME_GAP": "STREAM_UNAVAILABLE"}


@dataclass(frozen=True)
class EngineConfig:
    confirm_s: float = 2.0
    quiet_s: float = 1.0
    recovery_s: float = 5.0

    def __post_init__(self) -> None:
        if min(self.confirm_s, self.quiet_s, self.recovery_s) <= 0:
            raise ValueError("engine durations must be > 0")


@dataclass
class Incident:
    id: str
    source: str
    category: str
    severity: str
    start_ts: float
    state: State = State.DETECTED
    last_event_ts: float = 0.0
    end_ts: Optional[float] = None            # when the condition ended
    resolved_ts: Optional[float] = None       # when recovery was verified
    recovering_since: Optional[float] = None
    symptoms: list[Observation] = field(default_factory=list)
    recovery_evidence: list[Observation] = field(default_factory=list)
    active_states: set[str] = field(default_factory=set)
    transitions: list[tuple[float, State]] = field(default_factory=list)
    simulated: bool = False

    @property
    def recovery_verified(self) -> bool:
        return self.state is State.RESOLVED

    def _go(self, state: State, ts: float) -> None:
        self.state = state
        self.transitions.append((round(ts, 3), state))


class IncidentEngine:
    def __init__(self, config: EngineConfig = EngineConfig(), simulated: bool = False,
                 logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.simulated = simulated
        self.logger = logger
        self.incidents: list[Incident] = []
        self._n = 0

    def _log_new(self, inc: Incident, from_idx: int) -> None:
        if self.logger is None:
            return
        for ts, state in inc.transitions[from_idx:]:
            log_event(self.logger, logging.INFO, f"{inc.category} -> {state.value}",
                      incident_id=inc.id, source=inc.source, category=inc.category,
                      severity=inc.severity, at_ts=ts, simulated=inc.simulated)

    def _open(self, source: str, category: str) -> Optional[Incident]:
        for inc in self.incidents:
            if inc.source == source and inc.category == category \
                    and inc.state is not State.RESOLVED:
                return inc
        return None

    @staticmethod
    def _inactive_since(inc: Incident, cfg: EngineConfig) -> Optional[float]:
        return None if inc.active_states else inc.last_event_ts + cfg.quiet_s

    def advance(self, now: float) -> None:
        """Apply time-based transitions up to ``now``."""
        cfg = self.config
        for inc in self.incidents:
            if inc.state is State.RESOLVED:
                continue
            n0 = len(inc.transitions)
            inactive = self._inactive_since(inc, cfg)
            if inc.state is State.DETECTED and now >= inc.start_ts + cfg.confirm_s \
                    and (inactive is None or inactive > inc.start_ts + cfg.confirm_s):
                inc._go(State.INVESTIGATING, inc.start_ts + cfg.confirm_s)
            if inc.state in (State.DETECTED, State.INVESTIGATING) \
                    and inactive is not None and now >= inactive:
                inc.recovering_since = inactive
                inc.end_ts = inc.last_event_ts
                inc._go(State.RECOVERING, inactive)
            if inc.state is State.RECOVERING and inc.recovering_since is not None \
                    and now >= inc.recovering_since + cfg.recovery_s:
                inc.resolved_ts = inc.recovering_since + cfg.recovery_s
                inc._go(State.RESOLVED, inc.resolved_ts)
            self._log_new(inc, n0)

    def ingest(self, obs: Observation, source: str = "cam0") -> Optional[Incident]:
        """Feed one observation. Call ``advance(obs.ts)`` first."""
        if obs.kind in CLEARS:
            inc = self._clear_target(obs.kind, source)
            if inc is not None:
                inc.active_states.discard(CLEARS[obs.kind])
                inc.last_event_ts = obs.ts
                inc.recovery_evidence.append(obs)
            return inc
        if obs.kind not in TRIGGERS:
            return None
        category, is_state, severity = TRIGGERS[obs.kind]
        absorber = ABSORBED_BY.get(obs.kind)
        inc = (absorber and self._open(source, absorber)) or self._open(source, category)
        n0 = len(inc.transitions) if inc is not None else 0
        if inc is None:
            self._n += 1
            # Quality observations are confirmed after a persistence window; the
            # incident starts when the change began (onset), not when confirmed.
            start = min(obs.ts, obs.detail.get("onset_ts", obs.ts))
            inc = Incident(f"INC-{self._n:04d}", source, category, severity, start,
                           last_event_ts=obs.ts, simulated=self.simulated)
            inc.transitions.append((round(obs.ts, 3), State.DETECTED))
            self.incidents.append(inc)
        elif inc.state is State.RECOVERING:
            inc.recovering_since, inc.end_ts = None, None
            inc._go(State.INVESTIGATING, obs.ts)
        inc.symptoms.append(obs)
        inc.last_event_ts = obs.ts
        if is_state:
            inc.active_states.add(obs.kind)
        self._log_new(inc, n0)
        return inc

    def _clear_target(self, clear_kind: str, source: str) -> Optional[Incident]:
        trigger = CLEARS[clear_kind]
        for inc in self.incidents:
            if inc.source == source and trigger in inc.active_states \
                    and inc.state is not State.RESOLVED:
                return inc
        return None

    def process(self, observations: list[Observation], end_ts: float,
                source: str = "cam0") -> list[Incident]:
        """Replay a batch of observations in time order, then advance to ``end_ts``."""
        for o in sorted(observations, key=lambda o: o.ts):
            self.advance(o.ts)
            self.ingest(o, source)
        self.advance(end_ts)
        return self.incidents
