import numpy as np
import pytest

from app.monitoring.faults import FaultSpec, inject
from app.monitoring.source import SyntheticSource
from app.monitoring.quality import compute_quality


def src():
    return SyntheticSource(fps=10.0, duration_s=6.0)


def test_interruption_drops_frames_in_window():
    out = list(inject(src().frames(), [FaultSpec("interruption", 2, 3)]))
    assert len(out) == 60 - 10
    assert not any(2 <= f.frame_ts < 3 for f in out)


def test_stop_drops_everything_after_start():
    out = list(inject(src().frames(), [FaultSpec("stop", 4)]))
    assert max(f.frame_ts for f in out) < 4


def test_freeze_repeats_last_good_image():
    out = {f.index: f for f in inject(src().frames(), [FaultSpec("freeze", 2, 4)])}
    assert np.array_equal(out[25].image, out[19].image)
    assert not np.array_equal(out[45].image, out[19].image)


def test_delay_shifts_only_receive_time():
    out = {f.index: f for f in inject(src().frames(), [FaultSpec("delay", 2, 3, 0.7)])}
    assert out[25].recv_ts == pytest.approx(out[25].frame_ts + 0.7)
    assert out[35].recv_ts == out[35].frame_ts


def test_darken_lowers_brightness():
    clean = {f.index: f for f in src().frames()}
    out = {f.index: f for f in inject(src().frames(), [FaultSpec("darken", 2, 4, 0.2)])}
    assert compute_quality(out[25].image).mean_brightness < \
        0.3 * compute_quality(clean[25].image).mean_brightness


def test_invalid_fault_rejected():
    with pytest.raises(ValueError):
        FaultSpec("explode", 1, 2)
    with pytest.raises(ValueError):
        FaultSpec("freeze", 5, 5)
