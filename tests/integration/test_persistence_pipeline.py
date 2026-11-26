"""Integration: simulated fault -> monitors -> engine -> logs -> reports -> SQLite -> query."""
import json

from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig
from app.pipeline import process_and_store
from app.storage import IncidentStore

DURATION = 40.0


def observations(faults):
    r = run_scenario("it", faults, SyntheticSource(fps=15.0, duration_s=DURATION),
                     StreamHealthConfig(expected_fps=15.0))
    return r.observations


def test_darkness_fault_is_stored_queryable_and_explained(tmp_path):
    store = IncidentStore(str(tmp_path / "wtcl.db"))
    run_id, incs = process_and_store(observations([FaultSpec("darken", 10, 15, 0.2)]),
                                     DURATION + 10, store, simulated=True)
    found = store.list_incidents(run_id=run_id, category="IMAGE_BRIGHTNESS_DEGRADED")
    assert len(found) == 1 and found[0].recovery_verified and found[0].simulated

    report = store.get_report(run_id, found[0].id)
    assert "SIMULATED" in report.to_markdown()
    assert any("frames kept arriving" in f for f in report.facts)

    excerpts = [json.loads(x) for x in store.get_log_excerpts(run_id, found[0].id)]
    assert [e["message"].split("-> ")[1] for e in excerpts] == [
        "DETECTED", "INVESTIGATING", "RECOVERING", "RESOLVED"]
    assert all(e["incident_id"] == found[0].id for e in excerpts)


def test_two_runs_are_kept_separate_and_filterable():
    store = IncidentStore()
    a, _ = process_and_store(observations([FaultSpec("freeze", 10, 15)]), 50, store, True)
    b, _ = process_and_store(observations([FaultSpec("blur", 10, 15, 15)]), 50, store, True)
    assert a != b
    assert [i.category for i in store.list_incidents(run_id=a)] == ["POSSIBLE_FROZEN_STREAM"]
    assert [i.category for i in store.list_incidents(run_id=b)] == ["IMAGE_BLUR_SUSPECTED"]
    assert len(store.list_incidents()) == 2


def test_fault_free_run_stores_nothing():
    store = IncidentStore()
    process_and_store(observations([]), 50, store, simulated=True)
    assert store.list_incidents() == []
