"""Inference health monitor.

Judges the *service*, not the scene. It uses only signals that are genuinely
available: whether a call succeeded and how long it took (measured by this
application around the call, so it includes any wrapper overhead).

It deliberately does NOT treat "zero detections" as a fault: an empty scene
legitimately produces none. Whether detections are *correct* needs independently
labelled data (evaluation milestone), not a health monitor.
"""
import logging
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Optional

from app.logging_setup import log_event, redact
from app.monitoring.detector import Detection, Detector
from app.monitoring.source import Frame
from app.monitoring.stream_health import Observation


@dataclass(frozen=True)
class InferenceConfig:
    latency_threshold_s: float = 0.5
    latency_exit_ratio: float = 0.7   # recovered below threshold * ratio (hysteresis)
    persistence: int = 3              # consecutive slow/fast calls needed to change state
    fail_threshold: int = 3           # consecutive failures => service down

    def __post_init__(self) -> None:
        if self.latency_threshold_s <= 0:
            raise ValueError("latency_threshold_s must be > 0")
        if not 0 < self.latency_exit_ratio < 1:
            raise ValueError("latency_exit_ratio must be in (0, 1)")
        if self.persistence < 1 or self.fail_threshold < 1:
            raise ValueError("persistence and fail_threshold must be >= 1")


class InferenceMonitor:
    def __init__(self, config: InferenceConfig = InferenceConfig(),
                 clock: Callable[[], float] = time.perf_counter,
                 logger: Optional[logging.Logger] = None) -> None:
        self.config, self.clock, self.logger = config, clock, logger
        self.latencies: deque[float] = deque(maxlen=10000)
        self.n_ok = 0
        self.n_fail = 0
        self.detections_total = 0
        self._fail_run = 0
        self._down = False
        self._slow_run = 0
        self._fast_run = 0
        self._slow_onset: Optional[float] = None
        self._high = False
        self.observations: list[Observation] = []

    def run(self, detector: Detector, frame: Frame) -> Optional[list[Detection]]:
        """Call the detector once. Never raises: failures become observations."""
        start = self.clock()
        try:
            dets = detector.detect(frame.image)
        except Exception as e:  # a monitor must not crash the pipeline
            self._on_failure(e, frame)
            return None
        latency = self.clock() - start
        self.n_ok += 1
        self.detections_total += len(dets)
        self.latencies.append(latency)
        self._on_success(latency, frame)
        return dets

    def _emit(self, kind: str, frame: Frame, detail: dict) -> None:
        o = Observation(kind, frame.recv_ts, frame.index, detail)
        self.observations.append(o)
        if self.logger is not None:
            log_event(self.logger, logging.WARNING, f"inference: {kind}", **detail)

    def _on_failure(self, err: Exception, frame: Frame) -> None:
        self.n_fail += 1
        self._fail_run += 1
        if self._fail_run >= self.config.fail_threshold and not self._down:
            self._down = True
            self._emit("INFERENCE_SERVICE_DOWN", frame, {
                "consecutive_failures": self._fail_run,
                "error_type": type(err).__name__,
                "error": redact(str(err))[:200]})

    def _on_success(self, latency: float, frame: Frame) -> None:
        self._fail_run = 0
        if self._down:
            self._down = False
            self._emit("INFERENCE_SERVICE_RECOVERED", frame, {})
        cfg = self.config
        if not self._high:
            if latency > cfg.latency_threshold_s:
                if self._slow_run == 0:
                    self._slow_onset = frame.recv_ts
                self._slow_run += 1
                if self._slow_run >= cfg.persistence:
                    self._high, self._slow_run, self._fast_run = True, 0, 0
                    self._emit("INFERENCE_LATENCY_HIGH", frame, {
                        "latency_s": round(latency, 4), "threshold_s": cfg.latency_threshold_s,
                        "onset_ts": round(self._slow_onset or frame.recv_ts, 3)})
            else:
                self._slow_run = 0
        else:
            if latency < cfg.latency_threshold_s * cfg.latency_exit_ratio:
                self._fast_run += 1
                if self._fast_run >= cfg.persistence:
                    self._high, self._fast_run = False, 0
                    self._emit("INFERENCE_LATENCY_NORMAL", frame, {"latency_s": round(latency, 4)})
            else:
                self._fast_run = 0

    def stats(self) -> dict:
        lat = sorted(self.latencies)
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else None
        return {"calls_ok": self.n_ok, "calls_failed": self.n_fail,
                "mean_latency_s": (sum(lat) / len(lat)) if lat else None,
                "p95_latency_s": p95, "detections_total": self.detections_total}
