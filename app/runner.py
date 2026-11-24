"""Live monitoring pipeline: frames -> monitors -> incident engine -> reports -> SQLite.

Thread-safety: ``on_frame`` (main thread) and ``tick`` (watchdog thread) both take
``self._lock``, so monitor state, the engine and the database are used by one thread at a time.

Time bases: stream/quality observations use ``frame.recv_ts``; the watchdog uses ``now`` on
the same receive clock. In paced mode that is real elapsed time, in unpaced mode it is the
video's own timeline (a virtual clock), driven inline by ``run_source``.

A storage failure is logged and counted but never stops monitoring.
"""
import logging
import threading
import time
from typing import Optional

from app.diagnostics.incidents import EngineConfig, IncidentEngine
from app.diagnostics.reports import generate_report
from app.evidence import encode_jpeg
from app.logging_setup import RingBufferHandler, get_logger, log_event
from app.monitoring.detector import Detector
from app.monitoring.faults import inject
from app.monitoring.inference_health import InferenceConfig, InferenceMonitor
from app.monitoring.quality_monitor import QualityConfig, QualityMonitor
from app.monitoring.resources import ResourceConfig, ResourceMonitor, ResourceSampler
from app.monitoring.source import Frame
from app.monitoring.stream_health import Observation, StreamHealthConfig, StreamHealthMonitor
from app.storage import IncidentStore, StoreError, new_run_id

WATCHDOG_PERIOD_S = 0.25


class MonitoringPipeline:
    def __init__(self, expected_fps: float, store: Optional[IncidentStore] = None,
                 run_id: Optional[str] = None, source_name: str = "cam0", simulated: bool = False,
                 detector: Optional[Detector] = None, detect_every: int = 1,
                 stream_cfg: Optional[StreamHealthConfig] = None,
                 quality_cfg: QualityConfig = QualityConfig(),
                 inference_cfg: InferenceConfig = InferenceConfig(),
                 resource_cfg: ResourceConfig = ResourceConfig(),
                 engine_cfg: EngineConfig = EngineConfig(),
                 sampler=None, flush_every_s: float = 5.0,
                 run_meta: Optional[dict] = None, save_samples: bool = True) -> None:
        if detect_every < 1:
            raise ValueError("detect_every must be >= 1")
        self.store, self.run_id = store, run_id or new_run_id()
        self.source_name, self.simulated = source_name, simulated
        self.detector, self.detect_every = detector, detect_every
        self.stream = StreamHealthMonitor(stream_cfg or StreamHealthConfig(expected_fps=expected_fps))
        self.quality = QualityMonitor(quality_cfg)
        self.inference = InferenceMonitor(inference_cfg)
        self.resources = ResourceMonitor(resource_cfg)
        self.sampler = sampler if sampler is not None else ResourceSampler()
        self._ring = RingBufferHandler()
        self._engine_logger = get_logger("engine", self._ring)
        self._logger = get_logger("runner")
        self.engine = IncidentEngine(engine_cfg, simulated=simulated, logger=self._engine_logger)
        self.observations: list[Observation] = []
        self.frames = 0
        self.store_errors = 0
        self._seen_inf = 0
        self._next_sample = 0.0
        self._flush_every = flush_every_s
        self._last_flush = time.monotonic()
        self._lock = threading.Lock()
        self.save_samples = save_samples and store is not None
        self._ref: Optional[tuple[float, object]] = None     # (ts, image) near the end of the baseline window
        self._last: Optional[tuple[float, object]] = None    # most recent frame received
        self._sampled: set[str] = set()                      # incident ids already captured
        self._pending_samples: dict[str, list] = {}
        if self.store is not None and run_meta is not None:
            try:
                self.store.save_run(self.run_id, name=source_name, simulated=simulated, **run_meta)
            except StoreError as e:
                self.store_errors += 1
                log_event(self._logger, logging.ERROR, "cannot record run metadata", error=str(e))

    # -- internals (call with the lock held) ---------------------------------
    def _handle(self, observations: list[Observation]) -> None:
        for o in sorted(observations, key=lambda o: o.ts):
            self.engine.advance(o.ts)
            self.engine.ingest(o, self.source_name)
            self.observations.append(o)
        self._capture_samples()

    def _capture_samples(self) -> None:
        """When an incident first appears, keep a reference image and the last frame received."""
        if not self.save_samples:
            return
        for inc in self.engine.incidents:
            if inc.id in self._sampled:
                continue
            self._sampled.add(inc.id)
            items = []
            try:
                if self._ref is not None:
                    items.append(("Reference: a frame from the start of the run", self._ref[0], encode_jpeg(self._ref[1])))
                if self._last is not None:
                    items.append(("Last frame received when this incident opened", self._last[0], encode_jpeg(self._last[1])))
            except ValueError as e:
                log_event(self._logger, logging.WARNING, "could not save image sample", error=str(e), incident=inc.id)
            if items:
                self._pending_samples[inc.id] = items

    def _flush(self) -> None:
        self._last_flush = time.monotonic()
        if self.store is None:
            return
        try:
            for inc in self.engine.incidents:
                self.store.save_incident(self.run_id, inc, self._ring.excerpts_for(inc.id))
                self.store.save_report(self.run_id, generate_report(
                    inc, self.engine.incidents, inference_monitored=self.detector is not None))
            for inc_id in list(self._pending_samples):
                self.store.save_samples(self.run_id, inc_id, self._pending_samples[inc_id])
                del self._pending_samples[inc_id]
            self.store.touch_run(self.run_id)
        except StoreError as e:
            self.store_errors += 1
            log_event(self._logger, logging.ERROR, "storage failure; monitoring continues",
                      error=str(e), run_id=self.run_id)

    def _maybe_flush(self) -> None:
        if time.monotonic() - self._last_flush >= self._flush_every:
            self._flush()

    # -- public API -----------------------------------------------------------
    def on_frame(self, frame: Frame) -> None:
        with self._lock:
            obs = self.stream.update(frame) + self.quality.update(frame)
            if self.detector is not None and frame.index % self.detect_every == 0:
                self.inference.run(self.detector, frame)
                obs += self.inference.observations[self._seen_inf:]
                self._seen_inf = len(self.inference.observations)
            self.frames += 1
            self._last = (frame.recv_ts, frame.image)
            if self.frames == 30 and self._ref is None:
                self._ref = (frame.recv_ts, frame.image.copy())
            self._handle(obs)
            self._maybe_flush()

    def tick(self, now: float) -> None:
        """Watchdog + resource sampling + time-based incident transitions."""
        with self._lock:
            obs = self.stream.check_stall(now)
            if now >= self._next_sample:
                self._next_sample = now + 1.0
                obs += self.resources.update(self.sampler.sample(now))
            self._handle(obs)
            self.engine.advance(now)
            self._maybe_flush()

    def finish(self, end_ts: float) -> dict:
        """Final transitions up to ``end_ts`` (no look-ahead: unverified recovery stays unverified)."""
        with self._lock:
            self.engine.advance(end_ts)
            self._flush()
            summary = {
                "run_id": self.run_id, "frames": self.frames, "simulated": self.simulated,
                "observations": len(self.observations), "store_errors": self.store_errors,
                "incidents": [(i.id, i.category, i.state.value) for i in self.engine.incidents],
                "inference": self.inference.stats() if self.detector is not None else None,
            }
            if self.store is not None:
                try:
                    self.store.finish_run(self.run_id, {
                        "frames": summary["frames"], "observations": summary["observations"],
                        "store_errors": summary["store_errors"], "inference": summary["inference"],
                        "end_ts": round(end_ts, 3), "incident_count": len(summary["incidents"])})
                except StoreError as e:
                    self.store_errors += 1
                    log_event(self._logger, logging.ERROR, "cannot finish run record", error=str(e))
        self._engine_logger.removeHandler(self._ring)
        return summary


def run_source(source, pipeline: MonitoringPipeline, paced: bool, faults=()) -> dict:
    """Drive ``pipeline`` from ``source`` (a VideoFileSource). Returns the summary."""
    _, duration = source.info()
    frames = inject(source.frames(), list(faults))
    if not paced:
        next_tick = WATCHDOG_PERIOD_S
        for frame in frames:
            while next_tick < frame.recv_ts:
                pipeline.tick(next_tick)
                next_tick += WATCHDOG_PERIOD_S
            pipeline.on_frame(frame)
        while next_tick < duration:
            pipeline.tick(next_tick)
            next_tick += WATCHDOG_PERIOD_S
        return pipeline.finish(duration)

    stop = threading.Event()

    def watchdog() -> None:
        while source.t0 is None and not stop.is_set():
            time.sleep(0.01)
        while not stop.is_set():
            if source.t0 is not None:
                pipeline.tick(time.monotonic() - source.t0)
            stop.wait(WATCHDOG_PERIOD_S)

    thread = threading.Thread(target=watchdog, daemon=True, name="watchdog")
    thread.start()
    try:
        for frame in frames:
            pipeline.on_frame(frame)
    except KeyboardInterrupt:
        pass   # Ctrl-C ends a live run cleanly: the run is still finished and flushed below
    finally:
        stop.set()
        thread.join(timeout=2.0)
    end = max(duration, time.monotonic() - source.t0) if source.t0 is not None else duration
    return pipeline.finish(end)
