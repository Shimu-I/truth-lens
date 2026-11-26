"""Shared test helpers."""
from app.monitoring.resources import ResourceSample
from app.monitoring.source import SyntheticSource

FPS, DURATION = 15.0, 40.0


class FakeSource:
    """Adapts SyntheticSource to the VideoFileSource surface that run_source needs."""

    def __init__(self, **kw):
        self.inner = SyntheticSource(fps=FPS, duration_s=DURATION, **kw)
        self.t0 = None

    def info(self):
        return FPS, DURATION

    def frames(self):
        return self.inner.frames()


class FlatSampler:
    """Resource sampler stand-in: constant load, optionally 98% CPU during a [start, end) window."""

    def __init__(self, cpu=20.0, mem=40.0, hot=None):
        self.cpu, self.mem, self.hot = cpu, mem, hot or (0, 0)

    def sample(self, ts):
        cpu = 98.0 if self.hot[0] <= ts < self.hot[1] else self.cpu
        return ResourceSample(ts, cpu, self.mem)
