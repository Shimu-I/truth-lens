"""Inference / resource faults. All SIMULATED (virtual-time detector, synthetic samples)."""
import pytest

from app.diagnostics.incidents import EngineConfig, IncidentEngine, State
from app.diagnostics.reports import generate_report
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig

DURATION = 40.0
CFG = StreamHealthConfig(expected_fps=15.0)


def run(faults):
    r = run_scenario("inf", faults, SyntheticSource(fps=15.0, duration_s=DURATION), CFG,
                     inference=True)
    e = IncidentEngine(EngineConfig(), simulated=True)
    e.process(r.observations, DURATION + 10)
    return r, e


def test_fault_free_run_with_inference_has_no_observations():
    r, e = run([])
    assert r.observations == [] and e.incidents == []


@pytest.mark.parametrize("fault,category", [
    (FaultSpec("inference_fail", 10, 15), "INFERENCE_SERVICE_UNAVAILABLE"),
    (FaultSpec("inference_slow", 10, 15, 1.0), "INFERENCE_LATENCY_ELEVATED"),
    (FaultSpec("resource_pressure", 10, 20, 98.0), "RESOURCE_PRESSURE"),
])
def test_fault_detected_one_resolved_incident_no_false_alarms(fault, category):
    r, e = run([fault])
    assert r.fault_results[0].detected
    assert r.false_alarms == []
    assert [i.category for i in e.incidents] == [category]
    assert e.incidents[0].state is State.RESOLVED


def test_inference_failure_is_not_confused_with_stream_or_image_problems():
    _, e = run([FaultSpec("inference_fail", 10, 15)])
    cats = {i.category for i in e.incidents}
    assert cats == {"INFERENCE_SERVICE_UNAVAILABLE"}
    rep = generate_report(e.incidents[0], e.incidents, inference_monitored=True)
    assert any("overlapping stream incidents: none" in f for f in rep.facts)


def test_darkness_report_says_inference_stayed_healthy_but_accuracy_unknown():
    r, e = run([FaultSpec("darken", 10, 15, 0.2)])
    rep = generate_report(e.incidents[0], e.incidents, inference_monitored=True)
    text = " ".join(rep.facts)
    assert "Inference service stayed healthy" in text
    assert "Detection accuracy was NOT evaluated" in text
    assert "NOT monitored" not in text


def test_slow_inference_overlapping_resource_pressure_is_cross_referenced():
    _, e = run([FaultSpec("resource_pressure", 10, 20, 98.0),
                FaultSpec("inference_slow", 12, 18, 1.0)])
    slow = next(i for i in e.incidents if i.category == "INFERENCE_LATENCY_ELEVATED")
    text = " ".join(generate_report(slow, e.incidents, True).facts)
    assert "RESOURCE_PRESSURE" in text
