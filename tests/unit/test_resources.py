import pytest

from app.monitoring.resources import (ResourceConfig, ResourceMonitor, ResourceSample,
                                      ResourceSampler)


def run(samples, **cfg):
    m = ResourceMonitor(ResourceConfig(persistence=3, **cfg))
    out = []
    for i, (cpu, mem) in enumerate(samples):
        out += m.update(ResourceSample(float(i), cpu, mem))
    return out


def kinds(obs):
    return [o.kind for o in obs]


def test_normal_usage_is_silent():
    assert run([(30, 40)] * 20) == []


def test_sustained_cpu_flags_then_clears_with_onset():
    obs = run([(30, 40)] * 3 + [(97, 40)] * 5 + [(30, 40)] * 5)
    assert kinds(obs) == ["RESOURCE_HIGH", "RESOURCE_NORMAL"]
    assert obs[0].detail["onset_ts"] == 3.0 and obs[0].ts == 5.0


def test_short_spike_ignored():
    assert run([(30, 40)] * 3 + [(99, 40)] * 2 + [(30, 40)] * 5) == []


def test_memory_pressure_detected():
    assert kinds(run([(30, 40)] * 2 + [(30, 95)] * 4)) == ["RESOURCE_HIGH"]


def test_hysteresis_between_exit_and_enter():
    # 80% is below enter (90) but above exit (75): must stay high.
    obs = run([(97, 40)] * 4 + [(80, 40)] * 8)
    assert kinds(obs) == ["RESOURCE_HIGH"]


@pytest.mark.parametrize("kw", [{"cpu_exit": 95}, {"mem_exit": 90}, {"persistence": 0},
                                {"cpu_enter": 101}])
def test_config_validation(kw):
    with pytest.raises(ValueError):
        ResourceConfig(**kw)


def test_real_sampler_returns_plausible_values():
    s = ResourceSampler().sample(0.0)
    assert 0 <= s.cpu_percent <= 100 and 0 < s.mem_percent <= 100 and s.process_rss_mb > 0
