"""API tests over a database built by the real pipeline. All faults are SIMULATED.

Prerequisite: pip install fastapi httpx2 (skipped otherwise).
"""
import json
import time

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app.api import create_app  # noqa: E402
from app.monitoring.detector import FakeDetector, VirtualClock  # noqa: E402
from app.monitoring.faults import FaultSpec  # noqa: E402
from app.runner import MonitoringPipeline, run_source  # noqa: E402
from app.storage import IncidentStore  # noqa: E402
from tests.helpers import FakeSource, FlatSampler  # noqa: E402

META = {"source": "demo.mp4", "fps": 15.0, "duration_s": 40.0, "mode": "unpaced"}


def make_run(store, faults, detector=None, name="cam0"):
    pipe = MonitoringPipeline(
        15.0, store=store, source_name=name, simulated=bool(faults), detector=detector,
        sampler=FlatSampler(), run_meta={**META, "detector": "none" if detector is None else "fake"})
    run_source(FakeSource(), pipe, paced=False, faults=faults)
    return pipe.run_id


@pytest.fixture()
def env(tmp_path):
    db = str(tmp_path / "t.db")
    store = IncidentStore(db)
    run1 = make_run(store, [FaultSpec("darken", 10, 15, 0.2), FaultSpec("stop", 30)])
    time.sleep(0.05)
    run2 = make_run(store, [], detector=FakeDetector(VirtualClock(), latency_s=0.0))
    store.close()
    results = tmp_path / "results"
    results.mkdir()
    return TestClient(create_app(db, str(results))), run1, run2, results


def test_health_and_runs(env):
    c, run1, run2, _ = env
    assert c.get("/api/health").json() == {"status": "ok", "runs": 2}
    runs = c.get("/api/runs").json()["runs"]
    assert [r["run_id"] for r in runs] == [run2, run1]            # newest first
    r1 = runs[1]
    assert r1["simulated"] and r1["status"] == "finished" and r1["detector"] == "none"
    assert r1["summary"]["frames"] > 0 and r1["fps"] == 15.0


def test_overview_layers_are_honest(env):
    c, run1, run2, _ = env
    o = c.get(f"/api/overview?run_id={run1}").json()
    assert o["layers"]["stream"] == {"status": "incident", "ongoing": 1, "resolved": 0}
    assert o["layers"]["image"] == {"status": "clear", "ongoing": 0, "resolved": 1}
    assert o["layers"]["inference"]["status"] == "not_monitored"      # no detector ran
    assert o["predictions"] == "not_evaluated"
    assert [i["category"] for i in o["active"]] == ["STREAM_UNAVAILABLE"]
    assert [i["category"] for i in o["recent"]] == ["IMAGE_BRIGHTNESS_DEGRADED"]
    assert not o["stale"]
    latest = c.get("/api/overview").json()                           # default = newest run
    assert latest["run"]["run_id"] == run2 and latest["layers"]["inference"]["status"] == "clear"


def test_overview_edge_cases(env, tmp_path):
    c, *_ = env
    assert c.get("/api/overview?run_id=nope").status_code == 404
    empty = tmp_path / "empty.db"
    IncidentStore(str(empty)).close()
    o = TestClient(create_app(str(empty))).get("/api/overview").json()
    assert o["run"] is None and o["active"] == [] and o["stale"] is False


def test_stale_flag_for_a_silent_running_run(tmp_path):
    db = str(tmp_path / "s.db")
    store = IncidentStore(db)
    store.save_run("r1", name="cam0", source="x", fps=15.0, duration_s=40.0, mode="paced",
                   detector="none", simulated=False)
    store._db.execute("UPDATE runs SET updated_at = ?", (time.time() - 120,))
    store._db.commit()
    store.close()
    assert TestClient(create_app(db)).get("/api/overview").json()["stale"] is True


def test_incident_filters(env):
    c, run1, run2, _ = env
    ids = lambda **q: sorted(i["category"] for i in c.get("/api/incidents", params=q).json()["incidents"])  # noqa: E731
    assert len(ids()) == 2 and ids(run_id=run2) == []
    assert ids(category="STREAM_UNAVAILABLE") == ["STREAM_UNAVAILABLE"]
    assert ids(severity="HIGH") == ["STREAM_UNAVAILABLE"]
    assert ids(state="RESOLVED") == ["IMAGE_BRIGHTNESS_DEGRADED"]
    assert ids(simulated="true") != [] and ids(simulated="false") == []
    assert ids(start_after=20) == ["STREAM_UNAVAILABLE"] and ids(start_before=20) == ["IMAGE_BRIGHTNESS_DEGRADED"]
    row = c.get("/api/incidents", params={"category": "STREAM_UNAVAILABLE"}).json()["incidents"][0]
    assert row["run_id"] == run1 and row["layer"] == "stream" and row["ongoing"] is True


@pytest.mark.parametrize("query", ["severity=EXTREME", "state=GONE", "category=MADE_UP", "start_after=abc"])
def test_invalid_filters_are_rejected(env, query):
    assert env[0].get(f"/api/incidents?{query}").status_code == 422


def test_incident_detail_has_everything_the_page_needs(env):
    c, run1, *_ = env
    iid = next(i["id"] for i in c.get("/api/incidents", params={"category": "IMAGE_BRIGHTNESS_DEGRADED"}).json()["incidents"])
    d = c.get(f"/api/incidents/{run1}/{iid}").json()
    assert d["simulated"] and d["state"] == "RESOLVED" and d["layer"] == "image"
    assert [t["state"] for t in d["transitions"]] == ["DETECTED", "INVESTIGATING", "RECOVERING", "RESOLVED"]
    assert d["baseline_comparison"]["metric"] == "brightness" and d["baseline_comparison"]["ratio"] < 0.5
    rep = d["report"]
    assert all(rep[k] for k in ("facts", "leading_hypothesis", "alternatives", "missing_evidence", "next_test"))
    assert len(d["log_excerpts"]) == 4 and len(d["image_samples"]) == 2
    assert d["recovery_evidence"][0]["kind"] == "BRIGHTNESS_NORMAL"


def test_incident_not_found(env):
    c, run1, *_ = env
    assert c.get(f"/api/incidents/{run1}/INC-9999").status_code == 404
    assert c.get(f"/api/incidents/{run1}/INC-9999/report.md").status_code == 404


def test_report_export(env):
    c, run1, *_ = env
    iid = c.get("/api/incidents", params={"category": "STREAM_UNAVAILABLE"}).json()["incidents"][0]["id"]
    r = c.get(f"/api/incidents/{run1}/{iid}/report.md")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
    assert f'filename="{run1}_{iid}.md"' in r.headers["content-disposition"]
    assert "SIMULATED" in r.text and "## Next recommended test" in r.text


def test_results_endpoint_reads_files_and_survives_bad_ones(env):
    c, _, _, results = env
    assert c.get("/api/results").json() == {"benchmark": None, "detection": None}
    (results / "results.json").write_text(json.dumps({"faults": {}}))
    (results / "detection.json").write_text("{ not json")
    out = c.get("/api/results").json()
    assert out["benchmark"]["data"] == {"faults": {}} and out["detection"] is None


def test_config_is_read_only_and_matches_defaults(env):
    cfg = env[0].get("/api/config").json()
    assert cfg["editable"] is False and len(cfg["groups"]) == 5
    quality = next(g for g in cfg["groups"] if g["key"] == "quality")
    assert {s["name"]: s["value"] for s in quality["settings"]}["persistence_frames"] == 10
    stream = next(g for g in cfg["groups"] if g["key"] == "stream")
    assert {s["name"]: s["value"] for s in stream["settings"]}["expected_fps"] is None
    assert all(s["meaning"] for g in cfg["groups"] for s in g["settings"])


def test_old_database_without_run_rows_still_works(tmp_path):
    from app.diagnostics.incidents import EngineConfig, IncidentEngine
    from app.monitoring.stream_health import Observation
    db = str(tmp_path / "old.db")
    store = IncidentStore(db)
    e = IncidentEngine(EngineConfig(), simulated=True)
    e.ingest(Observation("FROZEN_FRAMES", 5.0))
    store.save_incident("legacy", e.incidents[0])
    store.close()
    c = TestClient(create_app(db))
    run = c.get("/api/runs").json()["runs"][0]
    assert run["run_id"] == "legacy" and run["metadata_missing"] and run["simulated"]
    assert c.get("/api/overview").json()["layers"]["inference"]["status"] == "unknown"


def test_unreadable_database_gives_503_with_a_message(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not an sqlite database" * 50)
    r = TestClient(create_app(str(bad))).get("/api/health")
    assert r.status_code == 503 and "database" in r.json()["detail"].lower()


def test_missing_database_is_refused_at_startup(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_app(str(tmp_path / "nope.db"))


def test_ui_is_served(env):
    c = env[0]
    page = c.get("/")
    assert page.status_code == 200 and "When the Camera Lies" in page.text
    assert c.get("/static/app.js").status_code == 200 and c.get("/static/app.css").status_code == 200


def test_home_and_manual_assets_are_served(env):
    c = env[0]
    html = c.get("/").text
    assert "/static/site.js" in html and 'id="appbar"' in html and "rail" not in html   # no sidebar
    site = c.get("/static/site.js")
    assert site.status_code == 200 and "Quick start" in site.text and "does not judge whether" in site.text


def test_image_samples_are_served_as_jpeg(env):
    c, run1, *_ = env
    iid = c.get("/api/incidents", params={"category": "IMAGE_BRIGHTNESS_DEGRADED"}).json()["incidents"][0]["id"]
    d = c.get(f"/api/incidents/{run1}/{iid}").json()
    labels = [m["label"] for m in d["image_samples"]]
    assert labels[0].startswith("Reference") and labels[1].startswith("Last frame")
    r = c.get(d["image_samples"][0]["url"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:2] == b"\xff\xd8"
    assert c.get(f"/api/incidents/{run1}/{iid}/samples/9.jpg").status_code == 404
    assert c.get(f"/api/incidents/{run1}/INC-9999/samples/0.jpg").status_code == 404


def test_3d_bundle_is_served_offline(env):
    c = env[0]
    r = c.get("/static/vendor/pipeline3d.js")
    assert r.status_code == 200 and len(r.content) > 100_000 and "Pipeline3D" in r.text
    assert "cdn" not in c.get("/").text.lower()          # no CDN: works without internet
