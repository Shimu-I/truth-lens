"""Image-quality monitor: turns per-frame metrics into BRIGHTNESS / BLUR observations.

Method (and its limits):
- A baseline is the median of the first ``warmup_frames`` frames. This ASSUMES the
  warm-up period is healthy and that the scene's normal brightness does not drift
  (no day/night adaptation yet). A legitimately dark scene after warm-up looks
  identical to a fault; only the incident report's alternatives can say so.
- Degradation must persist for ``persistence_frames`` consecutive frames, and
  clearing needs the same persistence against a *different* (looser) threshold
  (hysteresis), so a value flickering at the boundary does not flap.
- Blur is judged on Laplacian variance normalised by brightness^2. Without that,
  plain darkening shrinks edge contrast and would be misread as blur.
  Laplacian variance also depends on scene texture, so it is a hint, not proof.
"""
from dataclasses import dataclass
from statistics import median
from typing import Optional

from app.monitoring.quality import compute_quality
from app.monitoring.source import Frame
from app.monitoring.stream_health import Observation


@dataclass(frozen=True)
class QualityConfig:
    warmup_frames: int = 30
    persistence_frames: int = 10
    brightness_enter_ratio: float = 0.5   # degraded when value < baseline * enter
    brightness_exit_ratio: float = 0.75   # recovered when value > baseline * exit
    blur_enter_ratio: float = 0.3
    blur_exit_ratio: float = 0.6

    def __post_init__(self) -> None:
        if self.warmup_frames < 1 or self.persistence_frames < 1:
            raise ValueError("warmup_frames and persistence_frames must be >= 1")
        for enter, exit_ in ((self.brightness_enter_ratio, self.brightness_exit_ratio),
                             (self.blur_enter_ratio, self.blur_exit_ratio)):
            if not (0 < enter < exit_ <= 1.0):
                raise ValueError("need 0 < enter_ratio < exit_ratio <= 1 (hysteresis)")


class _Hysteresis:
    """Persistence + hysteresis for one metric. Tracks onset of the current run."""

    def __init__(self, enter: float, exit_: float, persistence: int) -> None:
        self.enter, self.exit, self.persistence = enter, exit_, persistence
        self.degraded = False
        self._run = 0
        self._run_start_ts: Optional[float] = None

    def step(self, ratio: float, ts: float) -> Optional[tuple[str, float]]:
        """Returns ("enter"|"exit", onset_ts) when the state changes."""
        crossing = ratio > self.exit if self.degraded else ratio < self.enter
        if not crossing:
            self._run, self._run_start_ts = 0, None
            return None
        if self._run == 0:
            self._run_start_ts = ts
        self._run += 1
        if self._run >= self.persistence:
            onset = self._run_start_ts if self._run_start_ts is not None else ts
            self.degraded = not self.degraded
            self._run, self._run_start_ts = 0, None
            return ("exit" if not self.degraded else "enter", onset)
        return None


class QualityMonitor:
    def __init__(self, config: QualityConfig = QualityConfig()) -> None:
        self.config = config
        self._warm_brightness: list[float] = []
        self._warm_sharp: list[float] = []
        self.baseline_brightness: Optional[float] = None
        self.baseline_sharpness: Optional[float] = None
        self._bright = _Hysteresis(config.brightness_enter_ratio,
                                   config.brightness_exit_ratio, config.persistence_frames)
        self._blur = _Hysteresis(config.blur_enter_ratio, config.blur_exit_ratio,
                                 config.persistence_frames)

    @staticmethod
    def _sharpness(m) -> float:
        return m.laplacian_var / max(m.mean_brightness, 1.0) ** 2

    def update(self, frame: Frame) -> list[Observation]:
        q = compute_quality(frame.image)
        sharp = self._sharpness(q)
        if self.baseline_brightness is None:
            self._warm_brightness.append(q.mean_brightness)
            self._warm_sharp.append(sharp)
            if len(self._warm_brightness) >= self.config.warmup_frames:
                self.baseline_brightness = median(self._warm_brightness)
                self.baseline_sharpness = median(self._warm_sharp)
            return []

        obs: list[Observation] = []
        b_ratio = q.mean_brightness / max(self.baseline_brightness, 1e-6)
        s_ratio = sharp / max(self.baseline_sharpness, 1e-12)
        for hyst, ratio, value, base, on, off in (
            (self._bright, b_ratio, q.mean_brightness, self.baseline_brightness,
             "BRIGHTNESS_LOW", "BRIGHTNESS_NORMAL"),
            (self._blur, s_ratio, sharp, self.baseline_sharpness,
             "BLUR_SUSPECTED", "BLUR_CLEARED"),
        ):
            change = hyst.step(ratio, frame.recv_ts)
            if change:
                kind = on if change[0] == "enter" else off
                obs.append(Observation(kind, frame.recv_ts, frame.index, {
                    "value": round(value, 4), "baseline": round(base, 4),
                    "ratio": round(ratio, 3), "onset_ts": round(change[1], 3)}))
        return obs
