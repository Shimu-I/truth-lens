from dataclasses import replace

import numpy as np
import pytest

from app.monitoring.source import Frame, SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig, StreamHealthMonitor


def cfg(**kw):
    return StreamHealthConfig(expected_fps=10.0, **kw)


def mk(i, recv=None, ts=None, img=None):
    ts = i / 10.0 if ts is None else ts
    img = np.full((8, 8, 3), i % 250, dtype=np.uint8) if img is None else img
    return Frame(i, ts, ts if recv is None else recv, img)


def kinds(obs):
    return [o.kind for o in obs]


def test_normal_stream_emits_nothing():
    m = StreamHealthMonitor(cfg())
    assert [o for i in range(50) for o in m.update(mk(i))] == []


def test_gap_detected():
    m = StreamHealthMonitor(cfg())
    m.update(mk(0))
    assert kinds(m.update(mk(1, recv=1.0, ts=0.1))) == ["FRAME_GAP", "FRAME_LATENCY_HIGH"]


def test_latency_is_edge_triggered():
    m = StreamHealthMonitor(cfg(latency_threshold_s=0.5))
    m.update(mk(0))
    first = m.update(mk(1, recv=0.9, ts=0.1))
    second = m.update(mk(2, recv=1.0, ts=0.2))
    assert "FRAME_LATENCY_HIGH" in kinds(first)
    assert "FRAME_LATENCY_HIGH" not in kinds(second)


def test_identical_frames_flag_frozen_once():
    m = StreamHealthMonitor(cfg(frozen_run=5))
    img = np.zeros((8, 8, 3), dtype=np.uint8)
    out = [o for i in range(20) for o in m.update(mk(i, img=img))]
    assert kinds(out) == ["FROZEN_FRAMES"]


def test_static_scene_with_sensor_noise_is_not_frozen():
    m = StreamHealthMonitor(StreamHealthConfig(expected_fps=15.0, frozen_run=5))
    src = SyntheticSource(fps=15.0, duration_s=5.0, static_scene=True, sensor_noise=1.5)
    assert [o for f in src.frames() for o in m.update(f)] == []


def test_stall_watchdog_fires_once_and_resets():
    m = StreamHealthMonitor(cfg(stall_timeout_s=1.0))
    m.update(mk(0))
    assert m.check_stall(0.5) == []
    assert kinds(m.check_stall(1.5)) == ["STREAM_STALLED"]
    assert m.check_stall(2.0) == []          # not repeated
    m.update(mk(1, recv=2.1, ts=0.1))        # stream returns
    assert kinds(m.check_stall(3.5)) == ["STREAM_STALLED"]


def test_watchdog_silent_before_first_frame():
    assert StreamHealthMonitor(cfg()).check_stall(100.0) == []


def test_resolution_change_detected():
    m = StreamHealthMonitor(cfg())
    m.update(mk(0))
    big = np.zeros((16, 16, 3), dtype=np.uint8)
    assert "RESOLUTION_CHANGED" in kinds(m.update(mk(1, img=big)))


@pytest.mark.parametrize("kw", [
    {"expected_fps": 0}, {"gap_factor": 1.0}, {"frozen_run": 1},
    {"stall_timeout_s": 0.1}, {"latency_threshold_s": 0},
])
def test_config_validation(kw):
    base = {"expected_fps": 10.0}
    base.update(kw)
    with pytest.raises(ValueError):
        StreamHealthConfig(**base)
