"""Fault -> monitors -> incident engine -> report. All faults are SIMULATED."""
import pytest

from app.diagnostics.incidents import EngineConfig, IncidentEngine, State
from app.diagnostics.reports import generate_report
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig

DURATION = 40.0
CFG = StreamHealthConfig(expected_fps=15.0)


def pipeline(faults):
    r = run_scenario("e2e", faults, SyntheticSource(fps=15.0, duration_s=DURATION), CFG)
    e = IncidentEngine(EngineConfig(), simulated=True)
    e.process(r.observations, end_ts=DURATION + 10)
    return r, e


def test_fault_free_run_creates_no_incidents():
    _, e = pipeline([])
    assert e.incidents == []


@pytest.mark.parametrize("fault,category", [
    (FaultSpec("darken", 10, 15, 0.2), "IMAGE_BRIGHTNESS_DEGRADED"),
    (FaultSpec("blur", 10, 15, 15), "IMAGE_BLUR_SUSPECTED"),
    (FaultSpec("freeze", 10, 15), "POSSIBLE_FROZEN_STREAM"),
    (FaultSpec("interruption", 10, 15), "STREAM_UNAVAILABLE"),
    (FaultSpec("delay", 10, 15, 1.0), "FRAME_DELIVERY_DELAY"),
])
def test_each_fault_produces_exactly_one_resolved_incident(fault, category):
    r, e = pipeline([fault])
    assert r.false_alarms == []
    assert [i.category for i in e.incidents] == [category]
    inc = e.incidents[0]
    assert inc.state is State.RESOLVED and inc.recovery_verified
    assert inc.simulated
    assert 10 <= inc.start_ts <= 15
    assert inc.end_ts is not None and inc.end_ts >= 14.0


def test_darkness_is_classified_as_input_problem_not_connectivity():
    _, e = pipeline([FaultSpec("darken", 10, 15, 0.2)])
    rep = generate_report(e.incidents[0], e.incidents)
    assert any("frames kept arriving" in f for f in rep.facts)
    assert not any(i.category.startswith("STREAM") for i in e.incidents)


def test_permanent_stop_stays_unresolved():
    _, e = pipeline([FaultSpec("stop", 10)])
    assert [i.category for i in e.incidents] == ["STREAM_UNAVAILABLE"]
    assert e.incidents[0].state is State.INVESTIGATING
    assert generate_report(e.incidents[0], e.incidents).recovery == "Not recovered."


def test_two_separate_faults_give_two_incidents():
    _, e = pipeline([FaultSpec("darken", 8, 12, 0.2), FaultSpec("blur", 20, 24, 15)])
    assert sorted(i.category for i in e.incidents) == [
        "IMAGE_BLUR_SUSPECTED", "IMAGE_BRIGHTNESS_DEGRADED"]
