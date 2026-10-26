import pytest

from app.diagnostics.incidents import EngineConfig, IncidentEngine, State
from app.monitoring.stream_health import Observation

CFG = EngineConfig(confirm_s=2.0, quiet_s=1.0, recovery_s=5.0)


def ob(kind, ts):
    return Observation(kind, ts)


def engine():
    return IncidentEngine(CFG)


def feed(e, items):
    for kind, ts in items:
        e.advance(ts)
        e.ingest(ob(kind, ts))


def test_full_lifecycle_state_condition():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 10.0), ("BRIGHTNESS_NORMAL", 20.0)])
    e.advance(40.0)
    (inc,) = e.incidents
    assert [s for _, s in inc.transitions] == [
        State.DETECTED, State.INVESTIGATING, State.RECOVERING, State.RESOLVED]
    assert inc.end_ts == 20.0
    assert inc.resolved_ts == pytest.approx(26.0)   # 20 + quiet 1 + recovery 5
    assert inc.recovery_verified


def test_repeated_triggers_do_not_create_duplicates():
    e = engine()
    feed(e, [("FRAME_GAP", 1.0), ("FRAME_GAP", 1.5), ("FRAME_GAP", 2.0)])
    assert len(e.incidents) == 1 and len(e.incidents[0].symptoms) == 3


def test_blip_that_clears_quickly_never_becomes_investigating():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 10.0), ("BRIGHTNESS_NORMAL", 10.5)])
    e.advance(30.0)
    states = [s for _, s in e.incidents[0].transitions]
    assert State.INVESTIGATING not in states and states[-1] is State.RESOLVED


def test_retrigger_during_recovery_goes_back_to_investigating_same_incident():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 10.0), ("BRIGHTNESS_NORMAL", 14.0), ("BRIGHTNESS_LOW", 17.0)])
    assert len(e.incidents) == 1
    assert e.incidents[0].state is State.INVESTIGATING
    assert e.incidents[0].end_ts is None


def test_new_incident_after_resolution():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 10.0), ("BRIGHTNESS_NORMAL", 12.0), ("BRIGHTNESS_LOW", 100.0)])
    assert len(e.incidents) == 2
    assert e.incidents[0].state is State.RESOLVED


def test_state_condition_stays_active_until_cleared():
    e = engine()
    feed(e, [("FROZEN_FRAMES", 5.0)])
    e.advance(500.0)
    assert e.incidents[0].state is State.INVESTIGATING


def test_gap_after_outage_is_absorbed_into_outage_incident():
    e = engine()
    feed(e, [("STREAM_STALLED", 12.0), ("STREAM_RESUMED", 15.0), ("FRAME_GAP", 15.0)])
    assert [i.category for i in e.incidents] == ["STREAM_UNAVAILABLE"]


def test_independent_categories_get_independent_incidents():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 1.0), ("FROZEN_FRAMES", 2.0)])
    assert {i.category for i in e.incidents} == {
        "IMAGE_BRIGHTNESS_DEGRADED", "POSSIBLE_FROZEN_STREAM"}


def test_unknown_and_orphan_clear_observations_are_ignored():
    e = engine()
    feed(e, [("RESOLUTION_CHANGED", 1.0), ("BRIGHTNESS_NORMAL", 2.0)])
    assert e.incidents == []


def test_ids_unique_and_config_validated():
    e = engine()
    feed(e, [("BRIGHTNESS_LOW", 1.0), ("FROZEN_FRAMES", 1.0)])
    assert len({i.id for i in e.incidents}) == 2
    with pytest.raises(ValueError):
        EngineConfig(confirm_s=0)
