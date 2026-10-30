"""CPU / memory sampling and a pressure monitor.

Measured with psutil. Caveats: ``cpu_percent`` is system-wide and noisy over short
windows; the first psutil call returns a meaningless 0.0 so the sampler primes it.
Pressure is flagged only after ``persistence`` consecutive samples, with hysteresis.
"""
from dataclasses import dataclass
from typing import Optional

import psutil

from app.monitoring.stream_health import Observation


@dataclass(frozen=True)
class ResourceSample:
    ts: float
    cpu_percent: float
    mem_percent: float
    process_rss_mb: Optional[float] = None


class ResourceSampler:
    def __init__(self) -> None:
        self._proc = psutil.Process()
        psutil.cpu_percent(interval=None)  # prime: first call is meaningless

    def sample(self, ts: float) -> ResourceSample:
        return ResourceSample(ts, psutil.cpu_percent(interval=None),
                              psutil.virtual_memory().percent,
                              self._proc.memory_info().rss / (1024 * 1024))


@dataclass(frozen=True)
class ResourceConfig:
    cpu_enter: float = 90.0
    cpu_exit: float = 75.0
    mem_enter: float = 90.0
    mem_exit: float = 80.0
    persistence: int = 5

    def __post_init__(self) -> None:
        if not (0 < self.cpu_exit < self.cpu_enter <= 100
                and 0 < self.mem_exit < self.mem_enter <= 100):
            raise ValueError("need 0 < exit < enter <= 100 for cpu and memory")
        if self.persistence < 1:
            raise ValueError("persistence must be >= 1")


class ResourceMonitor:
    def __init__(self, config: ResourceConfig = ResourceConfig()) -> None:
        self.config = config
        self._high = False
        self._run = 0
        self._run_start: Optional[float] = None

    def update(self, s: ResourceSample) -> list[Observation]:
        c = self.config
        if not self._high:
            crossing = s.cpu_percent > c.cpu_enter or s.mem_percent > c.mem_enter
        else:
            crossing = s.cpu_percent < c.cpu_exit and s.mem_percent < c.mem_exit
        if not crossing:
            self._run, self._run_start = 0, None
            return []
        if self._run == 0:
            self._run_start = s.ts
        self._run += 1
        if self._run < c.persistence:
            return []
        self._high = not self._high
        onset, self._run, self._run_start = self._run_start, 0, None
        detail = {"cpu_percent": round(s.cpu_percent, 1), "mem_percent": round(s.mem_percent, 1),
                  "onset_ts": round(onset if onset is not None else s.ts, 3)}
        return [Observation("RESOURCE_HIGH" if self._high else "RESOURCE_NORMAL", s.ts, None, detail)]
