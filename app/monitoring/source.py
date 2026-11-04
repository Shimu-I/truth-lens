"""Frame sources.

Two clocks matter and they are kept separate on purpose:
- ``frame_ts``: time on the *source's* timeline (frame_index / fps for files).
- ``recv_ts``: when *we* received the frame (our own clock).

For a file read unpaced, recv_ts == frame_ts (a deterministic virtual clock),
which makes tests reproducible. For a paced file, recv_ts is real monotonic time.
Limitation: for live RTSP the camera's own timestamp is often missing or on an
unsynchronised clock, so latency (recv_ts - frame_ts) is only trustworthy when
both clocks are known to be aligned.
"""
from dataclasses import dataclass
from typing import Iterator

import cv2
import numpy as np


class SourceError(RuntimeError):
    """Raised when a source cannot be opened."""


@dataclass(frozen=True)
class Frame:
    index: int
    frame_ts: float
    recv_ts: float
    image: np.ndarray


class VideoFileSource:
    def __init__(self, path: str, paced: bool = False) -> None:
        self.path = path
        self.paced = paced
        self.t0: float | None = None   # monotonic epoch of recv_ts once frames() starts

    def info(self) -> tuple[float, float]:
        """(fps, duration_s) from container metadata. Raises SourceError if unreadable.

        Duration comes from the reported frame count, which some containers get wrong.
        """
        cap = cv2.VideoCapture(self.path)
        try:
            if not cap.isOpened():
                raise SourceError(f"cannot open video: {self.path}")
            fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            if fps <= 0:
                raise SourceError(f"video reports invalid fps: {self.path}")
            return fps, cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
        finally:
            cap.release()

    def frames(self) -> Iterator[Frame]:
        import time

        cap = cv2.VideoCapture(self.path)
        if not cap.isOpened():
            raise SourceError(f"cannot open video: {self.path}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if fps <= 0:
            cap.release()
            raise SourceError(f"video reports invalid fps: {self.path}")
        start = time.monotonic()
        self.t0 = start
        try:
            i = 0
            while True:
                ok, image = cap.read()
                if not ok:
                    return
                ts = i / fps
                if self.paced:
                    delay = start + ts - time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
                    recv = time.monotonic() - start
                else:
                    recv = ts
                yield Frame(i, ts, recv, image)
                i += 1
        finally:
            cap.release()


class SyntheticSource:
    """Deterministic fake camera for tests and fault scenarios (not real footage)."""

    def __init__(self, fps: float = 15.0, duration_s: float = 40.0,
                 size: tuple[int, int] = (160, 120), static_scene: bool = False,
                 sensor_noise: float = 1.5, seed: int = 7) -> None:
        self.fps = fps
        self.duration_s = duration_s
        self.size = size  # (width, height)
        self.static_scene = static_scene
        self.sensor_noise = sensor_noise
        self.seed = seed

    def frames(self) -> Iterator[Frame]:
        w, h = self.size
        rng = np.random.default_rng(self.seed)
        base = cv2.GaussianBlur(
            rng.integers(60, 160, size=(h, w, 3), dtype=np.uint8), (5, 5), 0)
        n = int(self.duration_s * self.fps)
        for i in range(n):
            img = base.copy()
            if not self.static_scene:
                x = (i * 3) % (w - 30)
                cv2.rectangle(img, (x, 40), (x + 30, 80), (40, 200, 240), -1)
            if self.sensor_noise > 0:
                noise = rng.normal(0, self.sensor_noise, img.shape)
                img = np.clip(img.astype(np.float64) + noise, 0, 255).astype(np.uint8)
            ts = i / self.fps
            yield Frame(i, ts, ts, img)
