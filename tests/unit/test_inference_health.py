import numpy as np
import pytest

from app.monitoring.detector import (Detection, DetectorError, FakeDetector, VirtualClock)
from app.monitoring.inference_health import InferenceConfig, InferenceMonitor
from app.monitoring.source import Frame


def frame(i=0):
    return Frame(i, i / 10, i / 10, np.zeros((8, 8, 3), dtype=np.uint8))


class Scripted:
    """Detector whose latency / failure is chosen per call."""

    def __init__(self, clock, script):
        self.clock, self.script, self.i = clock, script, 0

    def detect(self, image):
        step = self.script[min(self.i, len(self.script) - 1)]
        self.i += 1
        if step == "fail":
            raise DetectorError("boom rtsp://admin:pw123@cam/stream")
        self.clock.advance(step)
        return []


def run(script, **cfg):
    clock = VirtualClock()
    mon = InferenceMonitor(InferenceConfig(**cfg), clock=clock)
    det = Scripted(clock, script)
    for i in range(len(script)):
        mon.run(det, frame(i))
    return mon


def kinds(mon):
    return [o.kind for o in mon.observations]


def test_healthy_detector_emits_nothing_and_quiet_scene_is_not_a_fault():
    clock = VirtualClock()
    mon = InferenceMonitor(clock=clock)
    det = FakeDetector(clock, latency_s=0.05, detections=[])   # zero detections, healthy
    for i in range(50):
        assert mon.run(det, frame(i)) == []
    assert mon.observations == [] and mon.stats()["detections_total"] == 0


def test_three_consecutive_failures_mark_service_down_once_then_recovered():
    mon = run(["fail"] * 6 + [0.05] * 3)
    assert kinds(mon) == ["INFERENCE_SERVICE_DOWN", "INFERENCE_SERVICE_RECOVERED"]
    assert mon.n_fail == 6


def test_isolated_failures_do_not_mark_service_down():
    assert kinds(run(["fail", 0.05, "fail", 0.05, "fail", 0.05])) == []


def test_error_text_is_redacted():
    mon = run(["fail"] * 3)
    assert "pw123" not in mon.observations[0].detail["error"]


def test_monitor_survives_unexpected_exception_types():
    class Broken:
        def detect(self, image):
            raise ZeroDivisionError("bug")
    mon = InferenceMonitor()
    assert mon.run(Broken(), frame()) is None and mon.n_fail == 1


def test_sustained_slowness_flags_once_and_single_spike_does_not():
    assert kinds(run([0.05, 1.0, 0.05, 0.05])) == []
    mon = run([0.05] + [1.0] * 5 + [0.05] * 4)
    assert kinds(mon) == ["INFERENCE_LATENCY_HIGH", "INFERENCE_LATENCY_NORMAL"]


def test_latency_hysteresis_requires_clearly_faster_calls():
    # 0.4s is under the 0.5 threshold but above 0.5*0.7=0.35, so it must not clear.
    mon = run([1.0] * 3 + [0.4] * 6)
    assert kinds(mon) == ["INFERENCE_LATENCY_HIGH"]


def test_stats_report_latency():
    mon = run([0.1, 0.2, 0.3])
    s = mon.stats()
    assert s["calls_ok"] == 3 and s["mean_latency_s"] == pytest.approx(0.2)
    assert s["p95_latency_s"] == pytest.approx(0.3)


@pytest.mark.parametrize("kw", [{"latency_threshold_s": 0}, {"latency_exit_ratio": 1.0},
                                {"persistence": 0}, {"fail_threshold": 0}])
def test_config_validation(kw):
    with pytest.raises(ValueError):
        InferenceConfig(**kw)


def test_detection_dataclass_counts_detections():
    clock = VirtualClock()
    mon = InferenceMonitor(clock=clock)
    det = FakeDetector(clock, detections=[Detection("person", 0.9, (0, 0, 1, 1))])
    mon.run(det, frame())
    assert mon.stats()["detections_total"] == 1
