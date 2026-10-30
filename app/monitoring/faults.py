"""Fault injection: wrap a frame iterator and corrupt it in a known, scheduled way.

All times are on the source timeline (``frame_ts``). Faults are SIMULATED and
must be labelled as such in any report.
"""
from dataclasses import dataclass, replace
from typing import Iterable, Iterator

import cv2
import numpy as np

from app.monitoring.source import Frame

# Frame-level faults are applied by inject(); the last three are applied elsewhere:
# inference_fail / inference_slow by FaultyDetector, resource_pressure by feeding the
# resource monitor synthetic samples (nothing is actually burned on the CPU).
FAULT_KINDS = {"interruption", "stop", "freeze", "delay", "darken", "blur",
               "inference_fail", "inference_slow", "resource_pressure"}


@dataclass(frozen=True)
class FaultSpec:
    kind: str
    start: float
    end: float = float("inf")
    param: float = 0.0   # delay seconds | darken factor (0-1) | blur kernel (odd int)

    def __post_init__(self) -> None:
        if self.kind not in FAULT_KINDS:
            raise ValueError(f"unknown fault kind: {self.kind}")
        if self.end <= self.start:
            raise ValueError("fault end must be after start")

    def active(self, ts: float) -> bool:
        return self.start <= ts < self.end


class FaultyDetector:
    """Wraps a detector and misbehaves during scheduled windows (SIMULATED).

    The caller sets ``now`` (source-timeline seconds) before each call.
    inference_fail: raises DetectorError. inference_slow: advances the virtual
    clock by ``param`` seconds before running the real detector.
    """

    def __init__(self, inner, faults: list[FaultSpec], clock) -> None:
        self.inner, self.faults, self.clock = inner, faults, clock
        self.now = 0.0

    def detect(self, image):
        from app.monitoring.detector import DetectorError
        for f in self.faults:
            if f.active(self.now):
                if f.kind == "inference_fail":
                    raise DetectorError("injected failure")
                if f.kind == "inference_slow":
                    self.clock.advance(f.param)
        return self.inner.detect(image)


def inject(frames: Iterable[Frame], faults: list[FaultSpec]) -> Iterator[Frame]:
    held_image: np.ndarray | None = None
    for frame in frames:
        active = [f for f in faults if f.active(frame.frame_ts)]
        kinds = {f.kind for f in active}
        if kinds & {"interruption", "stop"}:
            continue  # frame never delivered
        image, recv = frame.image, frame.recv_ts
        if "freeze" in kinds:
            image = held_image if held_image is not None else image
        else:
            held_image = frame.image
        for f in active:
            if f.kind == "darken":
                image = (image.astype(np.float64) * f.param).astype(np.uint8)
            elif f.kind == "blur":
                k = int(f.param) | 1
                image = cv2.GaussianBlur(image, (k, k), 0)
            elif f.kind == "delay":
                recv += f.param
        yield replace(frame, image=image, recv_ts=recv)
