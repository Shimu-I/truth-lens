import cv2
import numpy as np
import pytest

from app.monitoring.quality import compute_quality


def make_textured_frame(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)  # deterministic fixture
    return rng.integers(0, 256, size=(240, 320, 3), dtype=np.uint8)


def test_darkening_reduces_brightness():
    frame = make_textured_frame()
    dark = (frame * 0.2).astype(np.uint8)
    assert compute_quality(dark).mean_brightness < 0.3 * compute_quality(frame).mean_brightness


def test_blur_reduces_laplacian_variance():
    frame = make_textured_frame()
    blurred = cv2.GaussianBlur(frame, (15, 15), 0)
    assert compute_quality(blurred).laplacian_var < 0.1 * compute_quality(frame).laplacian_var


def test_empty_frame_rejected():
    with pytest.raises(ValueError):
        compute_quality(np.empty((0, 0, 3), dtype=np.uint8))
