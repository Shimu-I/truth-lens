"""Stream health monitor.

Emits *observations* (timestamped facts). It does NOT decide what is an incident;
that belongs to the incident engine (later milestone).

Frozen-stream heuristic and its limits: a live camera sensor adds noise, so
byte-identical consecutive frames for a sustained run is strong evidence of a
repeated frame. It is not proof: a stream that is heavily compressed or
denoised could repeat frames legitimately, and a camera that re-encodes a stuck
sensor image with fresh noise would evade this check.
"""
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from app.monitoring.source import Frame


@dataclass(frozen=True)
class Observation:
    kind: str
    ts: float
    frame_index: Optional[int] = None
    detail: dict = field(default_factory=dict)


@dataclass(frozen=True)
class StreamHealthConfig:
    expected_fps: float
    gap_factor: float = 3.0          # interval > gap_factor / fps => FRAME_GAP
    latency_threshold_s: float = 0.5  # recv_ts - frame_ts above this => high latency
    frozen_run: int = 10             # identical consecutive frames => FROZEN_FRAMES
    stall_timeout_s: float = 2.0     # no frame for this long => STREAM_STALLED

    def __post_init__(self) -> None:
        if self.expected_fps <= 0:
            raise ValueError("expected_fps must be > 0")
        if self.gap_factor <= 1:
            raise ValueError("gap_factor must be > 1")
        if self.latency_threshold_s <= 0 or self.stall_timeout_s <= 0:
            raise ValueError("timeouts/thresholds must be > 0")
        if self.frozen_run < 2:
            raise ValueError("frozen_run must be >= 2")
        if self.stall_timeout_s <= self.gap_factor / self.expected_fps:
            raise ValueError("stall_timeout_s must exceed the gap threshold")


class StreamHealthMonitor:
    def __init__(self, config: StreamHealthConfig) -> None:
        self.config = config
        self._last_recv: Optional[float] = None
        self._last_image: Optional[np.ndarray] = None
        self._size: Optional[tuple[int, int]] = None
        self._same_run = 0
        self._frozen_flagged = False
        self._high_latency = False
        self._stalled = False

    def update(self, frame: Frame) -> list[Observation]:
        cfg = self.config
        obs: list[Observation] = []
        h, w = frame.image.shape[:2]

        if self._size is not None and self._size != (w, h):
            obs.append(Observation("RESOLUTION_CHANGED", frame.recv_ts, frame.index,
                                   {"from": self._size, "to": (w, h)}))
        self._size = (w, h)

        if self._last_recv is not None:
            interval = frame.recv_ts - self._last_recv
            if interval > cfg.gap_factor / cfg.expected_fps:
                obs.append(Observation("FRAME_GAP", frame.recv_ts, frame.index,
                                       {"interval_s": round(interval, 3)}))
        self._last_recv = frame.recv_ts
        if self._stalled:
            self._stalled = False
            obs.append(Observation("STREAM_RESUMED", frame.recv_ts, frame.index, {}))

        latency = frame.recv_ts - frame.frame_ts
        if latency > cfg.latency_threshold_s and not self._high_latency:
            self._high_latency = True
            obs.append(Observation("FRAME_LATENCY_HIGH", frame.recv_ts, frame.index,
                                   {"latency_s": round(latency, 3)}))
        elif latency <= cfg.latency_threshold_s and self._high_latency:
            self._high_latency = False
            obs.append(Observation("FRAME_LATENCY_NORMAL", frame.recv_ts, frame.index,
                                   {"latency_s": round(latency, 3)}))

        if self._last_image is not None and self._last_image.shape == frame.image.shape \
                and np.array_equal(self._last_image, frame.image):
            self._same_run += 1
            if self._same_run + 1 >= cfg.frozen_run and not self._frozen_flagged:
                self._frozen_flagged = True
                obs.append(Observation("FROZEN_FRAMES", frame.recv_ts, frame.index,
                                       {"identical_run": self._same_run + 1}))
        else:
            self._same_run = 0
            if self._frozen_flagged:
                self._frozen_flagged = False
                obs.append(Observation("FROZEN_CLEARED", frame.recv_ts, frame.index, {}))
        self._last_image = frame.image
        return obs

    def check_stall(self, now: float) -> list[Observation]:
        """Watchdog: call periodically with the current time on the receive clock."""
        if self._last_recv is None or self._stalled:
            return []
        silent = now - self._last_recv
        if silent > self.config.stall_timeout_s:
            self._stalled = True
            return [Observation("STREAM_STALLED", now, None,
                                {"silent_for_s": round(silent, 3)})]
        return []
