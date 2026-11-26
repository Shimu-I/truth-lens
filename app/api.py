"""Read-only JSON API and static UI host.

Every request opens its own IncidentStore, so it sees whatever the runner has just written and
no connection is shared between threads. Storage problems become HTTP 503 with a plain message.
"""
import dataclasses
import json
import os
import time
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from app.diagnostics.incidents import EngineConfig, Incident, State
from app.diagnostics.reports import generate_report
from app.monitoring.quality_monitor import QualityConfig
from app.monitoring.resources import ResourceConfig
from app.monitoring.inference_health import InferenceConfig
from app.monitoring.stream_health import StreamHealthConfig
from app.storage import IncidentStore, StoreError

WEB_DIR = os.path.join(os.path.dirname(__file__), "web")
STALE_AFTER_S = 30.0

LAYER_OF = {
    "STREAM_UNAVAILABLE": "stream", "POSSIBLE_FROZEN_STREAM": "stream",
    "FRAME_DELIVERY_DELAY": "stream",
    "IMAGE_BRIGHTNESS_DEGRADED": "image", "IMAGE_BLUR_SUSPECTED": "image",
    "INFERENCE_SERVICE_UNAVAILABLE": "inference", "INFERENCE_LATENCY_ELEVATED": "inference",
    "RESOURCE_PRESSURE": "resource",
}
LAYERS = ["stream", "image", "inference", "resource"]
Severity = Literal["HIGH", "MEDIUM", "LOW"]
StateName = Literal["DETECTED", "INVESTIGATING", "RECOVERING", "RESOLVED"]

CONFIG_DOC = {
    "stream": ("Stream health", StreamHealthConfig, {
        "expected_fps": ("fps", "Taken from the video file"),
        "gap_factor": ("x frame interval", "A gap longer than this many frame intervals is reported"),
        "latency_threshold_s": ("seconds", "Receive time minus frame time above this is reported as delay"),
        "frozen_run": ("frames", "This many byte-identical frames in a row means possibly frozen"),
        "stall_timeout_s": ("seconds", "No frame for this long means the stream stalled")}),
    "quality": ("Image quality", QualityConfig, {
        "warmup_frames": ("frames", "Frames used to set the baseline; assumed healthy"),
        "persistence_frames": ("frames", "A change must last this long to count"),
        "brightness_enter_ratio": ("of baseline", "Brightness below this is degraded"),
        "brightness_exit_ratio": ("of baseline", "Brightness above this counts as recovered"),
        "blur_enter_ratio": ("of baseline", "Normalised sharpness below this is suspected blur"),
        "blur_exit_ratio": ("of baseline", "Sharpness above this counts as recovered")}),
    "inference": ("Inference health", InferenceConfig, {
        "latency_threshold_s": ("seconds", "Slower calls than this count as slow"),
        "latency_exit_ratio": ("of threshold", "Calls must be faster than this share of the threshold to clear"),
        "persistence": ("calls", "Consecutive slow or fast calls needed to change state"),
        "fail_threshold": ("calls", "Consecutive failures before the service is reported down")}),
    "resources": ("System resources", ResourceConfig, {
        "cpu_enter": ("percent", "CPU above this is pressure"), "cpu_exit": ("percent", "CPU below this clears it"),
        "mem_enter": ("percent", "Memory above this is pressure"), "mem_exit": ("percent", "Memory below this clears it"),
        "persistence": ("samples", "Consecutive 1 s samples needed")}),
    "engine": ("Incident engine", EngineConfig, {
        "confirm_s": ("seconds", "An incident still active after this becomes investigating"),
        "quiet_s": ("seconds", "No trigger for this long before recovery starts"),
        "recovery_s": ("seconds", "Recovery must stay clean this long to be verified")}),
}


def _incident_summary(run_id: str, inc: Incident) -> dict:
    return {"run_id": run_id, "id": inc.id, "source": inc.source, "category": inc.category,
            "layer": LAYER_OF.get(inc.category, "other"), "severity": inc.severity,
            "state": inc.state.value, "ongoing": inc.state is not State.RESOLVED,
            "start_ts": inc.start_ts, "end_ts": inc.end_ts, "resolved_ts": inc.resolved_ts,
            "simulated": inc.simulated, "symptom_count": len(inc.symptoms)}


def _obs(o) -> dict:
    return {"kind": o.kind, "ts": o.ts, "frame_index": o.frame_index, "detail": o.detail}


def _read_json(path: str) -> Optional[dict]:
    try:
        with open(path) as fh:
            data = json.load(fh)
        return {"data": data, "modified": os.path.getmtime(path)}
    except (OSError, ValueError):
        return None


def create_app(db_path: str, results_dir: str = "evaluation/results") -> FastAPI:
    if db_path != ":memory:" and not os.path.exists(db_path):
        raise FileNotFoundError(f"database not found: {db_path}")
    app = FastAPI(title="When the Camera Lies", docs_url="/api/docs", openapi_url="/api/openapi.json")

    def open_store() -> IncidentStore:
        try:
            return IncidentStore(db_path)
        except StoreError as e:
            raise HTTPException(503, f"Can't open the database: {e}") from e

    def guarded(fn):
        store = open_store()
        try:
            return fn(store)
        except StoreError as e:
            raise HTTPException(503, f"Database problem: {e}") from e
        finally:
            store.close()

    @app.get("/api/health")
    def health():
        def check(store):
            return {"status": "ok", "runs": len(store.list_runs())}
        return guarded(check)

    @app.get("/api/runs")
    def runs():
        return guarded(lambda s: {"runs": s.list_runs()})

    @app.get("/api/overview")
    def overview(run_id: Optional[str] = None):
        def build(store):
            all_runs = store.list_runs()
            run = next((r for r in all_runs if r["run_id"] == run_id), None) if run_id else \
                (all_runs[0] if all_runs else None)
            if run_id and run is None:
                raise HTTPException(404, f"No run {run_id}")
            if run is None:
                return {"run": None, "layers": {}, "active": [], "recent": [], "stale": False}
            incs = [_incident_summary(run["run_id"], i)
                    for i in store.list_incidents(run_id=run["run_id"])]
            layers = {}
            for layer in LAYERS:
                mine = [i for i in incs if i["layer"] == layer]
                ongoing = [i for i in mine if i["ongoing"]]
                if layer == "inference" and run.get("detector") == "none":
                    status = "not_monitored"
                elif layer == "inference" and run.get("detector") == "unknown":
                    status = "unknown"      # run metadata missing: can't tell if a detector ran
                else:
                    status = "incident" if ongoing else "clear"
                layers[layer] = {"status": status, "ongoing": len(ongoing),
                                 "resolved": len(mine) - len(ongoing)}
            stale = bool(run["status"] == "running" and run["updated_at"] is not None
                         and time.time() - run["updated_at"] > STALE_AFTER_S)
            return {"run": run, "layers": layers, "predictions": "not_evaluated",
                    "active": [i for i in incs if i["ongoing"]][::-1],
                    "recent": [i for i in incs if not i["ongoing"]][::-1][:10],
                    "stale": stale, "server_time": time.time()}
        return guarded(build)

    @app.get("/api/incidents")
    def incidents(run_id: Optional[str] = None, category: Optional[str] = None,
                  severity: Optional[Severity] = None, state: Optional[StateName] = None,
                  simulated: Optional[bool] = None, source: Optional[str] = None,
                  start_after: Optional[float] = None, start_before: Optional[float] = None):
        if category is not None and category not in LAYER_OF:
            raise HTTPException(422, f"Unknown category {category}")

        def build(store):
            rows = store.list_incidents_with_run(
                run_id=run_id, category=category, severity=severity, state=state,
                simulated=simulated, source=source, start_after=start_after,
                start_before=start_before)
            return {"incidents": [_incident_summary(r, i) for r, i in rows]}
        return guarded(build)

    def _load(store, run_id, incident_id):
        inc = store.get_incident(run_id, incident_id)
        if inc is None:
            raise HTTPException(404, f"No incident {incident_id} in run {run_id}")
        return inc

    @app.get("/api/incidents/{run_id}/{incident_id}")
    def incident(run_id: str, incident_id: str):
        def build(store):
            inc = _load(store, run_id, incident_id)
            report = store.get_report(run_id, incident_id)
            first = next((s for s in inc.symptoms if "baseline" in s.detail), None)
            comparison = None
            if first is not None:
                d = first.detail
                comparison = {"metric": "brightness" if first.kind == "BRIGHTNESS_LOW" else "sharpness",
                              "baseline": d["baseline"], "measured": d["value"], "ratio": d["ratio"]}
            return {**_incident_summary(run_id, inc),
                    "symptoms": [_obs(s) for s in inc.symptoms],
                    "recovery_evidence": [_obs(s) for s in inc.recovery_evidence],
                    "transitions": [{"ts": ts, "state": st.value} for ts, st in inc.transitions],
                    "baseline_comparison": comparison,
                    "report": dataclasses.asdict(report) if report else None,
                    "log_excerpts": [json.loads(x) for x in store.get_log_excerpts(run_id, incident_id)],
                    "image_samples": [
                        {**sm, "url": f"/api/incidents/{run_id}/{incident_id}/samples/{sm['index']}.jpg"}
                        for sm in store.list_samples(run_id, incident_id)]}
        return guarded(build)

    @app.get("/api/incidents/{run_id}/{incident_id}/samples/{index}.jpg")
    def sample(run_id: str, incident_id: str, index: int):
        def build(store):
            _load(store, run_id, incident_id)
            jpg = store.get_sample(run_id, incident_id, index)
            if jpg is None:
                raise HTTPException(404, "No such image sample")
            return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300"})
        return guarded(build)

    @app.get("/api/incidents/{run_id}/{incident_id}/report.md")
    def report_markdown(run_id: str, incident_id: str):
        def build(store):
            _load(store, run_id, incident_id)
            report = store.get_report(run_id, incident_id)
            if report is None:
                raise HTTPException(404, "This incident has no stored report")
            return PlainTextResponse(
                report.to_markdown(), media_type="text/markdown",
                headers={"Content-Disposition": f'attachment; filename="{run_id}_{incident_id}.md"'})
        return guarded(build)

    @app.get("/api/results")
    def results():
        return {"benchmark": _read_json(os.path.join(results_dir, "results.json")),
                "detection": _read_json(os.path.join(results_dir, "detection.json"))}

    @app.get("/api/config")
    def config():
        groups = []
        for key, (title, cls, docs) in CONFIG_DOC.items():
            rows = []
            for f in dataclasses.fields(cls):
                unit, meaning = docs.get(f.name, ("", ""))
                value = None if f.default is dataclasses.MISSING else f.default
                rows.append({"name": f.name, "value": value, "unit": unit, "meaning": meaning})
            groups.append({"key": key, "title": title, "settings": rows})
        return {"groups": groups, "editable": False}

    @app.get("/")
    def index():
        return FileResponse(os.path.join(WEB_DIR, "index.html"))

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app
