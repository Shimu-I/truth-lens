"""Fault-injection acceptance tests. Faults are SIMULATED on a synthetic source."""
import pytest

from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig

CFG = StreamHealthConfig(expected_fps=15.0)


def run(faults):
    return run_scenario("t", faults, SyntheticSource(fps=15.0, duration_s=40.0), CFG)


def test_fault_free_run_has_no_false_alarms():
    r = run([])
    assert r.observations == [] and r.false_alarms == []


@pytest.mark.parametrize("fault,max_delay", [
    (FaultSpec("interruption", 10, 11), 3.0),
    (FaultSpec("interruption", 10, 15), 3.0),
    (FaultSpec("freeze", 10, 15), 2.0),
    (FaultSpec("delay", 10, 15, 1.0), 2.0),
    (FaultSpec("stop", 10), 3.0),
])
def test_fault_detected_quickly_without_false_alarms(fault, max_delay):
    r = run([fault])
    fr = r.fault_results[0]
    assert fr.detected, r.observations
    assert fr.detection_delay_s <= max_delay
    assert r.false_alarms == []


def test_long_interruption_caught_by_watchdog_before_resume():
    fr = run([FaultSpec("interruption", 10, 15)]).fault_results[0]
    assert fr.matched_kind == "STREAM_STALLED"
    assert fr.detection_delay_s < 5.0


def test_scenarios_are_deterministic():
    a = run([FaultSpec("freeze", 10, 15)])
    b = run([FaultSpec("freeze", 10, 15)])
    assert a.observations == b.observations
