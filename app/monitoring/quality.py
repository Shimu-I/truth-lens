"""Per-frame image-quality indicators.

These are *indicators*, not verdicts. Each is affected by scene content:
- mean brightness is low in a legitimately dark scene,
- Laplacian variance is low for a textureless scene.
Interpretation belongs in the incident engine, not here.
"""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class QualityMetrics:
    mean_brightness: float   # 0-255, grayscale mean
    contrast: float          # std-dev of grayscale
    laplacian_var: float     # sharpness indicator


def compute_quality(frame_bgr: np.ndarray) -> QualityMetrics:
    if frame_bgr is None or frame_bgr.size == 0:
        raise ValueError("empty frame")
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    return QualityMetrics(
        mean_brightness=float(gray.mean()),
        contrast=float(gray.std()),
        laplacian_var=float(cv2.Laplacian(gray, cv2.CV_64F).var()),
    )
