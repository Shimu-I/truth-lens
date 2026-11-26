import numpy as np
import pytest

from app.monitoring.quality_monitor import QualityConfig, QualityMonitor
from app.monitoring.source import Frame


def frame(i, level, noise=True):
    rng = np.random.default_rng(i)
    img = np.full((60, 80, 3), level, dtype=np.float64)
    if noise:
        img += rng.normal(0, 8, img.shape)
    ts = i / 10.0
    return Frame(i, ts, ts, np.clip(img, 0, 255).astype(np.uint8))


def run(levels, cfg=QualityConfig(warmup_frames=5, persistence_frames=3)):
    m = QualityMonitor(cfg)
    obs = []
    for i, lv in enumerate(levels):
        obs += m.update(frame(i, lv))
    return obs


def kinds(obs):
    return [o.kind for o in obs]


def test_silent_during_warmup_and_when_healthy():
    assert run([120] * 30) == []


def test_sustained_darkness_flags_once_then_clears():
    obs = run([120] * 10 + [30] * 12 + [120] * 12)
    assert kinds(obs) == ["BRIGHTNESS_LOW", "BRIGHTNESS_NORMAL"]


def test_blip_shorter_than_persistence_is_ignored():
    assert run([120] * 10 + [30] * 2 + [120] * 10) == []


def test_hysteresis_prevents_flapping_between_thresholds():
    # 0.6 of baseline: above enter (0.5) but below exit (0.75)
    obs = run([120] * 10 + [30] * 6 + [72, 120] * 10)
    assert kinds(obs).count("BRIGHTNESS_LOW") == 1
    assert "BRIGHTNESS_NORMAL" not in kinds(obs)


def test_onset_is_start_of_run_not_confirmation_time():
    obs = run([120] * 10 + [30] * 6)
    assert obs[0].detail["onset_ts"] == pytest.approx(1.0)
    assert obs[0].ts == pytest.approx(1.2)


def test_darkness_alone_is_not_reported_as_blur():
    obs = run([120] * 10 + [30] * 12)
    assert "BLUR_SUSPECTED" not in kinds(obs)


@pytest.mark.parametrize("kw", [
    {"enter": 0.8, "exit_": 0.5}, {"enter": 0.5, "exit_": 0.5}, {"enter": 0, "exit_": 0.5},
])
def test_config_requires_hysteresis_gap(kw):
    with pytest.raises(ValueError):
        QualityConfig(brightness_enter_ratio=kw["enter"], brightness_exit_ratio=kw["exit_"])
