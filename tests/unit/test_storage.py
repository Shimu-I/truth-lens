import pytest

from app.diagnostics.incidents import EngineConfig, IncidentEngine, State
from app.diagnostics.reports import generate_report
from app.monitoring.stream_health import Observation
from app.storage import IncidentStore, StoreError, new_run_id

BRIGHT = {"value": 22.0, "baseline": 110.0, "ratio": 0.2, "onset_ts": 9.9, "from": (1, 2)}


def make_engine(events, end=60.0):
    e = IncidentEngine(EngineConfig(), simulated=True)
    for kind, ts, detail in events:
        e.advance(ts)
        e.ingest(Observation(kind, ts, 3, detail))
    e.advance(end)
    return e


def test_incident_roundtrip_preserves_fields():
    e = make_engine([("BRIGHTNESS_LOW", 10.0, BRIGHT), ("BRIGHTNESS_NORMAL", 15.0, {})])
    inc = e.incidents[0]
    s = IncidentStore()
    s.save_incident("r1", inc, ["line1"])
    got = s.get_incident("r1", inc.id)
    assert (got.id, got.category, got.severity, got.state) == (
        inc.id, inc.category, inc.severity, State.RESOLVED)
    assert got.start_ts == inc.start_ts and got.resolved_ts == inc.resolved_ts
    assert got.simulated is True
    assert got.symptoms[0].kind == "BRIGHTNESS_LOW" and got.symptoms[0].detail["value"] == 22.0
    assert got.recovery_evidence[0].kind == "BRIGHTNESS_NORMAL"
    assert got.transitions == inc.transitions
    assert s.get_log_excerpts("r1", inc.id) == ["line1"]


def test_resave_updates_state_instead_of_duplicating():
    e = make_engine([("BRIGHTNESS_LOW", 10.0, BRIGHT)], end=10.5)
    s = IncidentStore()
    s.save_incident("r1", e.incidents[0])
    assert s.get_incident("r1", "INC-0001").state is State.DETECTED
    e.ingest(Observation("BRIGHTNESS_NORMAL", 11.0))
    e.advance(60.0)
    s.save_incident("r1", e.incidents[0])
    assert len(s.list_incidents()) == 1
    assert s.get_incident("r1", "INC-0001").state is State.RESOLVED


def test_same_engine_id_in_two_runs_does_not_collide():
    e = make_engine([("FROZEN_FRAMES", 5.0, {})])
    s = IncidentStore()
    s.save_incident("runA", e.incidents[0])
    s.save_incident("runB", e.incidents[0])
    assert len(s.list_incidents()) == 2
    assert new_run_id() != new_run_id()


def test_filters():
    e = make_engine([("BRIGHTNESS_LOW", 10.0, BRIGHT), ("FROZEN_FRAMES", 30.0, {}),
                     ("BLUR_SUSPECTED", 50.0, BRIGHT)])
    s = IncidentStore()
    for inc in e.incidents:
        s.save_incident("r", inc)
    cats = lambda **kw: sorted(i.category for i in s.list_incidents(**kw))  # noqa: E731
    assert cats(category="POSSIBLE_FROZEN_STREAM") == ["POSSIBLE_FROZEN_STREAM"]
    assert cats(severity="HIGH") == ["POSSIBLE_FROZEN_STREAM"]
    assert cats(start_after=20.0, start_before=40.0) == ["POSSIBLE_FROZEN_STREAM"]
    assert len(cats(simulated=True)) == 3 and cats(simulated=False) == []
    assert len(cats(state="INVESTIGATING")) == 3   # none were ever cleared
    assert cats(state="RESOLVED") == []
    assert cats(source="nope") == []
    assert [i.start_ts for i in s.list_incidents()] == sorted(i.start_ts for i in e.incidents)


def test_report_roundtrip_and_markdown_export():
    e = make_engine([("BRIGHTNESS_LOW", 10.0, BRIGHT), ("BRIGHTNESS_NORMAL", 15.0, {})])
    rep = generate_report(e.incidents[0], e.incidents)
    s = IncidentStore()
    s.save_report("r", rep)
    got = s.get_report("r", rep.incident_id)
    assert got == rep and got.to_markdown() == rep.to_markdown()
    assert s.get_report("r", "missing") is None


def test_missing_incident_returns_none():
    assert IncidentStore().get_incident("r", "INC-9999") is None


def test_file_database_persists_across_connections(tmp_path):
    path = str(tmp_path / "inc.db")
    e = make_engine([("FROZEN_FRAMES", 5.0, {})])
    s = IncidentStore(path)
    s.save_incident("r", e.incidents[0])
    s.close()
    assert len(IncidentStore(path).list_incidents()) == 1


def test_unopenable_path_raises_store_error(tmp_path):
    with pytest.raises(StoreError):
        IncidentStore(str(tmp_path / "no_such_dir" / "x.db"))


def test_closed_database_raises_store_error():
    e = make_engine([("FROZEN_FRAMES", 5.0, {})])
    s = IncidentStore()
    s.close()
    with pytest.raises(Exception) as exc:   # sqlite raises ProgrammingError (a sqlite3.Error)
        s.save_incident("r", e.incidents[0])
    assert isinstance(exc.value, StoreError)


def test_delete_run_removes_everything_for_that_run_only():
    from app.diagnostics.incidents import EngineConfig, IncidentEngine
    from app.monitoring.stream_health import Observation
    store = IncidentStore()
    for rid in ("a", "b"):
        store.save_run(rid, name="c", source="s", fps=10.0, duration_s=1.0, mode="unpaced",
                       detector="none", simulated=False)
        e = IncidentEngine(EngineConfig())
        e.ingest(Observation("FROZEN_FRAMES", 1.0))
        store.save_incident(rid, e.incidents[0])
    assert store.delete_run("a") == 1
    assert store.get_run("a") is None and store.get_incident("a", "INC-0001") is None
    assert store.get_incident("b", "INC-0001") is not None


def test_prune_keeps_newest_and_protects_live_runs():
    import time as _t
    store = IncidentStore()
    for i, rid in enumerate(["r1", "r2", "r3", "live"]):
        store.save_run(rid, name="c", source="s", fps=10.0, duration_s=1.0, mode="m",
                       detector="none", simulated=False)
        store._db.execute("UPDATE runs SET started_at=? WHERE run_id=?", (1000.0 + i, rid))
        if rid != "live":
            store.finish_run(rid, {})
    store._db.execute("UPDATE runs SET updated_at=? WHERE run_id='live'", (_t.time(),))
    store._db.commit()
    removed = store.prune_runs(keep=1)
    assert sorted(removed) == ["r1", "r2", "r3"]
    assert {r["run_id"] for r in store.list_runs()} == {"live"}
    with pytest.raises(ValueError):
        store.prune_runs(0)
