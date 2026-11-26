"""Detector interface, a deterministic fake, and a lazy YOLO adapter.

The monitor only needs ``detect(image) -> list[Detection]`` and a DetectorError
on failure, so the same health logic works for any backend (including, later, a
Frigate-backed one).
"""
from dataclasses import dataclass
from typing import Protocol

import numpy as np


class DetectorError(RuntimeError):
    """The detector could not process a frame."""


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels


class Detector(Protocol):
    def detect(self, image: np.ndarray) -> list[Detection]: ...


class VirtualClock:
    """Deterministic clock for tests and simulated faults (advanced explicitly)."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class FakeDetector:
    """Stand-in detector. SIMULATED: its latency is virtual time, not real compute."""

    def __init__(self, clock: VirtualClock, latency_s: float = 0.05,
                 detections: list[Detection] | None = None) -> None:
        self.clock = clock
        self.latency_s = latency_s
        self.detections = detections or []   # empty = a legitimately quiet scene

    def detect(self, image: np.ndarray) -> list[Detection]:
        self.clock.advance(self.latency_s)
        return list(self.detections)


class YoloDetector:
    """Ultralytics YOLO on CPU. Imported lazily so the rest of the app needs no torch."""

    def __init__(self, model_path: str = "models/yolo11n.pt", conf: float = 0.25,
                 imgsz: int = 640) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as e:
            raise DetectorError("ultralytics is not installed") from e
        try:
            self._model = YOLO(model_path)
        except Exception as e:  # file missing, corrupt weights, ...
            raise DetectorError(f"cannot load model {model_path!r}: {e}") from e
        self.conf, self.imgsz = conf, imgsz

    @property
    def names(self) -> dict[int, str]:
        """Class id -> label name of the loaded model."""
        return dict(self._model.names)

    def detect(self, image: np.ndarray) -> list[Detection]:
        try:
            result = self._model.predict(image, conf=self.conf, imgsz=self.imgsz,
                                         device="cpu", verbose=False)[0]
        except Exception as e:
            raise DetectorError(f"inference failed: {e}") from e
        names = result.names
        out = []
        for cls, conf, box in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist(),
                                  result.boxes.xyxy.tolist()):
            out.append(Detection(names[int(cls)], float(conf), tuple(box)))
        return out
