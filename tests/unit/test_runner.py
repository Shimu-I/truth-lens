"""MonitoringPipeline / run_source (unpaced path) with synthetic sources. Faults are SIMULATED."""
import math

import pytest

from app.diagnostics.incidents import State
from app.monitoring.detector import DetectorError, FakeDetector, VirtualClock
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore, StoreError
from tests.helpers import FlatSampler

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


def run(faults=(), store=None, **kw):
    pipe = MonitoringPipeline(FPS, store=store, sampler=kw.pop("sampler", FlatSampler()),
                              simulated=bool(faults), **kw)
    return pipe, run_source(FakeSource(), pipe, paced=False, faults=faults)


def test_clean_run_has_no_incidents():
    _, s = run()
    assert s["incidents"] == [] and s["frames"] == int(DURATION * FPS) and s["store_errors"] == 0


def test_darkness_fault_stored_with_report_and_log_excerpts():
    store = IncidentStore()
    pipe, s = run([FaultSpec("darken", 10, 15, 0.2)], store=store)
    assert [c for _, c, _ in s["incidents"]] == ["IMAGE_BRIGHTNESS_DEGRADED"]
    (inc,) = store.list_incidents(run_id=pipe.run_id)
    assert inc.state is State.RESOLVED and inc.simulated
    assert "SIMULATED" in store.get_report(pipe.run_id, inc.id).to_markdown()
    assert len(store.get_log_excerpts(pipe.run_id, inc.id)) == 4


def test_stop_fault_found_by_watchdog_and_stays_unresolved():
    _, s = run([FaultSpec("stop", 10)])
    assert s["incidents"] == [("INC-0001", "STREAM_UNAVAILABLE", "INVESTIGATING")]


def test_detect_every_limits_detector_calls():
    calls = []

    class Counting:
        def detect(self, image):
            calls.append(1)
            return []

    run(detector=Counting(), detect_every=3)
    assert len(calls) == math.ceil(DURATION * FPS / 3)


def test_failing_detector_creates_inference_incident_and_run_completes():
    class AlwaysFail:
        def detect(self, image):
            raise DetectorError("down")

    _, s = run(detector=AlwaysFail())
    assert ("INC-0001", "INFERENCE_SERVICE_UNAVAILABLE", "INVESTIGATING") in s["incidents"]
    assert s["inference"]["calls_failed"] == int(DURATION * FPS)


def test_healthy_detector_with_no_detections_is_not_an_incident():
    clock = VirtualClock()
    _, s = run(detector=FakeDetector(clock, latency_s=0.0, detections=[]))
    assert s["incidents"] == [] and s["inference"]["detections_total"] == 0


def test_resource_pressure_detected_via_sampler():
    _, s = run(sampler=FlatSampler(hot=(10, 20)))
    assert [(c, st) for _, c, st in s["incidents"]] == [("RESOURCE_PRESSURE", "RESOLVED")]


def test_storage_failure_never_stops_monitoring():
    class BrokenStore:
        def save_incident(self, *a, **k):
            raise StoreError("disk full")

        save_report = save_incident

    _, s = run([FaultSpec("darken", 10, 15, 0.2)], store=BrokenStore(), flush_every_s=0.0)
    assert s["store_errors"] > 0
    assert [c for _, c, _ in s["incidents"]] == ["IMAGE_BRIGHTNESS_DEGRADED"]


def test_invalid_detect_every_rejected():
    with pytest.raises(ValueError):
        MonitoringPipeline(FPS, detect_every=0, sampler=FlatSampler())


def test_report_reflects_that_inference_was_monitored():
    store = IncidentStore()
    pipe, _ = run([FaultSpec("darken", 10, 15, 0.2)], store=store,
                  detector=FakeDetector(VirtualClock(), latency_s=0.0))
    (inc,) = store.list_incidents(run_id=pipe.run_id)
    text = " ".join(store.get_report(pipe.run_id, inc.id).facts)
    assert "Inference service stayed healthy" in text and "NOT monitored" not in text
