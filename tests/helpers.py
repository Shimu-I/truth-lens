"""Shared test helpers."""
from app.monitoring.resources import ResourceSample


class FlatSampler:
    """Resource sampler stand-in: constant load, optionally 98% CPU during a [start, end) window."""

    def __init__(self, cpu=20.0, mem=40.0, hot=None):
        self.cpu, self.mem, self.hot = cpu, mem, hot or (0, 0)

    def sample(self, ts):
        cpu = 98.0 if self.hot[0] <= ts < self.hot[1] else self.cpu
        return ResourceSample(ts, cpu, self.mem)
