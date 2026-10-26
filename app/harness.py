"""Scenario runner: inject known faults, run the monitor, score detection.

The watchdog (check_stall) is driven by a *virtual* clock ticking every
``watchdog_period_s`` so results are deterministic. A real deployment would run
the watchdog on a timer thread.
"""
from dataclasses import dataclass

from app.monitoring.faults import FaultSpec, inject
from app.monitoring.quality_monitor import QualityConfig, QualityMonitor
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import Observation, StreamHealthConfig, StreamHealthMonitor

EXPECTED_KINDS: dict[str, set[str]] = {
    "interruption": {"FRAME_GAP", "STREAM_STALLED"},
    "stop": {"STREAM_STALLED"},
    "freeze": {"FROZEN_FRAMES"},
    "delay": {"FRAME_GAP", "FRAME_LATENCY_HIGH"},
    "darken": {"BRIGHTNESS_LOW"},
    "blur": {"BLUR_SUSPECTED"},
}


@dataclass(frozen=True)
class FaultResult:
    fault: FaultSpec
    detected: bool
    detection_delay_s: float | None
    matched_kind: str | None


@dataclass(frozen=True)
class ScenarioResult:
    name: str
    simulated: bool
    fault_results: list[FaultResult]
    false_alarms: list[Observation]
    observations: list[Observation]


def run_scenario(name: str, faults: list[FaultSpec], source: SyntheticSource,
                 config: StreamHealthConfig, grace_s: float = 2.0,
                 watchdog_period_s: float = 0.25,
                 quality_config: QualityConfig = QualityConfig()) -> ScenarioResult:
    monitor = StreamHealthMonitor(config)
    quality = QualityMonitor(quality_config)
    obs: list[Observation] = []
    next_tick = watchdog_period_s

    def tick_until(t: float) -> None:
        nonlocal next_tick
        while next_tick < t:
            obs.extend(monitor.check_stall(next_tick))
            next_tick += watchdog_period_s

    for frame in inject(source.frames(), faults):
        tick_until(frame.recv_ts)
        obs.extend(monitor.update(frame))
        obs.extend(quality.update(frame))
    tick_until(source.duration_s)

    results: list[FaultResult] = []
    matched_obs: set[int] = set()
    for f in faults:
        expected = EXPECTED_KINDS.get(f.kind, set())
        hit = None
        for i, o in enumerate(obs):
            if o.kind in expected and f.start <= o.ts <= f.end + grace_s:
                matched_obs.add(i)
                if hit is None:
                    hit = o
        results.append(FaultResult(f, hit is not None,
                                   None if hit is None else round(hit.ts - f.start, 3),
                                   None if hit is None else hit.kind))
    windows = [(f.start, f.end + grace_s) for f in faults]
    false_alarms = [o for i, o in enumerate(obs)
                    if i not in matched_obs and not any(a <= o.ts <= b for a, b in windows)]
    return ScenarioResult(name, True, results, false_alarms, obs)
