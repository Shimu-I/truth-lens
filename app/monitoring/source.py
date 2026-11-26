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


class LiveSource:
    """A network stream (RTSP/HTTP) or camera device, always real time, with reconnect.

    Camera clocks are not trusted: frame_ts == recv_ts == our monotonic clock since start, so
    latency is NOT measurable from this source (it can only see gaps, freezes and image problems).
    While the stream is down no frames are produced; the pipeline's watchdog thread reports the
    stall. ``max_seconds`` bounds a run (None = until interrupted).

    NOT tested against a real RTSP camera. Tested against a local fake capture and a local
    HTTP MJPEG server (see tests).
    """

    def __init__(self, url, fps: float = 0.0, max_seconds: float | None = None,
                 reconnect_s: float = 2.0, opener=None) -> None:
        self.url = url
        self.fps_hint = fps
        self.max_seconds = max_seconds
        self.reconnect_s = reconnect_s
        self._opener = opener or cv2.VideoCapture
        self.t0: float | None = None
        self.reconnects = 0
        self.paced = True

    def _open(self):
        cap = self._opener(self.url)
        if not cap.isOpened():
            cap.release()
            return None
        return cap

    def info(self) -> tuple[float, float]:
        """(fps, 0.0): the duration of a live source is unknown. Opens the stream once to check it."""
        cap = self._open()
        if cap is None:
            raise SourceError("cannot open stream (check URL, network and credentials)")
        try:
            fps = self.fps_hint or cap.get(cv2.CAP_PROP_FPS) or 0.0
        finally:
            cap.release()
        if fps <= 0 or fps > 240:
            raise SourceError("stream does not report a usable fps; pass --fps")
        return fps, 0.0

    def frames(self) -> Iterator[Frame]:
        import time

        start = time.monotonic()
        self.t0 = start
        cap = self._open()
        if cap is None:
            raise SourceError("cannot open stream (check URL, network and credentials)")
        i = 0
        try:
            while self.max_seconds is None or time.monotonic() - start < self.max_seconds:
                ok, image = cap.read() if cap is not None else (False, None)
                if ok and image is not None:
                    now = time.monotonic() - start
                    yield Frame(i, now, now, image)
                    i += 1
                    continue
                # lost the stream: release, wait, retry until it comes back or the run ends
                if cap is not None:
                    cap.release()
                    cap = None
                deadline = time.monotonic() + self.reconnect_s
                while time.monotonic() < deadline:
                    time.sleep(0.05)
                if self.max_seconds is not None and time.monotonic() - start >= self.max_seconds:
                    break
                cap = self._open()
                if cap is not None:
                    self.reconnects += 1
        finally:
            if cap is not None:
                cap.release()
