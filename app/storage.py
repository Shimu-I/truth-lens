"""SQLite persistence for incidents and diagnostic reports.

Engine IDs (INC-0001...) restart every run, so rows are keyed by (run_id, id)
where run_id is generated per run. Loaded incidents are read-only snapshots:
transient engine state (active_states, last_event_ts) is not stored.

All sqlite errors are re-raised as StoreError so callers handle one type.
"""
import json
import sqlite3
import time
import uuid
from dataclasses import asdict
from typing import Optional

from app.diagnostics.incidents import Incident, State
from app.diagnostics.reports import DiagnosticReport
from app.monitoring.stream_health import Observation

SCHEMA = """
CREATE TABLE IF NOT EXISTS incidents (
    run_id TEXT NOT NULL, id TEXT NOT NULL, source TEXT NOT NULL, category TEXT NOT NULL,
    severity TEXT NOT NULL, state TEXT NOT NULL, start_ts REAL NOT NULL,
    end_ts REAL, resolved_ts REAL, simulated INTEGER NOT NULL,
    symptoms TEXT NOT NULL, recovery_evidence TEXT NOT NULL,
    transitions TEXT NOT NULL, log_excerpts TEXT NOT NULL,
    PRIMARY KEY (run_id, id)
);
CREATE TABLE IF NOT EXISTS reports (
    run_id TEXT NOT NULL, incident_id TEXT NOT NULL, report_json TEXT NOT NULL,
    PRIMARY KEY (run_id, incident_id)
);
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, fps REAL, duration_s REAL,
    mode TEXT NOT NULL, detector TEXT NOT NULL, simulated INTEGER NOT NULL,
    started_at REAL NOT NULL, updated_at REAL NOT NULL, status TEXT NOT NULL, summary TEXT
);
CREATE TABLE IF NOT EXISTS samples (
    run_id TEXT NOT NULL, incident_id TEXT NOT NULL, idx INTEGER NOT NULL,
    label TEXT NOT NULL, ts REAL, jpeg BLOB NOT NULL,
    PRIMARY KEY (run_id, incident_id, idx)
);
CREATE INDEX IF NOT EXISTS idx_incidents_filter ON incidents (category, severity, start_ts);
"""


class StoreError(RuntimeError):
    pass


def new_run_id() -> str:
    return uuid.uuid4().hex[:8]


def _obs_from(d: dict) -> Observation:
    return Observation(d["kind"], d["ts"], d.get("frame_index"), d.get("detail") or {})


class IncidentStore:
    def __init__(self, path: str = ":memory:") -> None:
        try:
            # check_same_thread=False: the live pipeline writes from its main and watchdog
            # threads, but only while holding its own lock, so access is serialised.
            self._db = sqlite3.connect(path, check_same_thread=False)
            self._db.row_factory = sqlite3.Row
            if path != ":memory:":
                # WAL lets the web UI read while the runner writes.
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)
        except sqlite3.Error as e:
            raise StoreError(f"cannot open database {path!r}: {e}") from e

    def close(self) -> None:
        self._db.close()

    def save_incident(self, run_id: str, inc: Incident,
                      log_excerpts: Optional[list[str]] = None) -> None:
        """Insert or update (idempotent: re-saving after a state change is expected)."""
        try:
            with self._db:
                self._db.execute(
                    "INSERT OR REPLACE INTO incidents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (run_id, inc.id, inc.source, inc.category, inc.severity, inc.state.value,
                     inc.start_ts, inc.end_ts, inc.resolved_ts, int(inc.simulated),
                     json.dumps([asdict(s) for s in inc.symptoms], default=str),
                     json.dumps([asdict(s) for s in inc.recovery_evidence], default=str),
                     json.dumps([[ts, st.value] for ts, st in inc.transitions]),
                     json.dumps(log_excerpts or [])))
        except sqlite3.Error as e:
            raise StoreError(f"cannot save incident {inc.id}: {e}") from e

    def save_report(self, run_id: str, report: DiagnosticReport) -> None:
        try:
            with self._db:
                self._db.execute("INSERT OR REPLACE INTO reports VALUES (?,?,?)",
                                 (run_id, report.incident_id, json.dumps(asdict(report))))
        except sqlite3.Error as e:
            raise StoreError(f"cannot save report {report.incident_id}: {e}") from e

    @staticmethod
    def _row_to_incident(r: sqlite3.Row) -> Incident:
        inc = Incident(r["id"], r["source"], r["category"], r["severity"], r["start_ts"],
                       state=State(r["state"]), end_ts=r["end_ts"], resolved_ts=r["resolved_ts"],
                       simulated=bool(r["simulated"]))
        inc.last_event_ts = r["end_ts"] if r["end_ts"] is not None else r["start_ts"]
        inc.symptoms = [_obs_from(d) for d in json.loads(r["symptoms"])]
        inc.recovery_evidence = [_obs_from(d) for d in json.loads(r["recovery_evidence"])]
        inc.transitions = [(ts, State(s)) for ts, s in json.loads(r["transitions"])]
        return inc

    def get_incident(self, run_id: str, incident_id: str) -> Optional[Incident]:
        try:
            r = self._db.execute("SELECT * FROM incidents WHERE run_id=? AND id=?",
                                 (run_id, incident_id)).fetchone()
        except sqlite3.Error as e:
            raise StoreError(f"cannot read incident: {e}") from e
        return None if r is None else self._row_to_incident(r)

    def get_log_excerpts(self, run_id: str, incident_id: str) -> list[str]:
        r = self._db.execute("SELECT log_excerpts FROM incidents WHERE run_id=? AND id=?",
                             (run_id, incident_id)).fetchone()
        return [] if r is None else json.loads(r["log_excerpts"])

    def get_report(self, run_id: str, incident_id: str) -> Optional[DiagnosticReport]:
        try:
            r = self._db.execute("SELECT report_json FROM reports WHERE run_id=? AND incident_id=?",
                                 (run_id, incident_id)).fetchone()
        except sqlite3.Error as e:
            raise StoreError(f"cannot read report: {e}") from e
        return None if r is None else DiagnosticReport(**json.loads(r["report_json"]))

    def list_incidents_with_run(self, *, run_id: Optional[str] = None, category: Optional[str] = None,
                                severity: Optional[str] = None, state: Optional[str] = None,
                                source: Optional[str] = None, simulated: Optional[bool] = None,
                                start_after: Optional[float] = None,
                                start_before: Optional[float] = None) -> list[tuple[str, Incident]]:
        """Filtered incidents as (run_id, incident), ordered by start time."""
        clauses, params = [], []
        for col, val in (("run_id", run_id), ("category", category), ("severity", severity),
                         ("state", state), ("source", source)):
            if val is not None:
                clauses.append(f"{col}=?")
                params.append(val)
        if simulated is not None:
            clauses.append("simulated=?")
            params.append(int(simulated))
        if start_after is not None:
            clauses.append("start_ts>=?")
            params.append(start_after)
        if start_before is not None:
            clauses.append("start_ts<=?")
            params.append(start_before)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        try:
            rows = self._db.execute(
                f"SELECT * FROM incidents {where} ORDER BY start_ts, id", params).fetchall()
        except sqlite3.Error as e:
            raise StoreError(f"cannot list incidents: {e}") from e
        return [(r["run_id"], self._row_to_incident(r)) for r in rows]

    def list_incidents(self, **filters) -> list[Incident]:
        return [inc for _, inc in self.list_incidents_with_run(**filters)]

    # -- runs -------------------------------------------------------------------
    def save_run(self, run_id: str, *, name: str, source: str, fps: Optional[float],
                 duration_s: Optional[float], mode: str, detector: str, simulated: bool) -> None:
        now = time.time()
        try:
            with self._db:
                self._db.execute(
                    "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (run_id, name, source, fps, duration_s, mode, detector, int(simulated),
                     now, now, "running", None))
        except sqlite3.Error as e:
            raise StoreError(f"cannot save run {run_id}: {e}") from e

    def touch_run(self, run_id: str) -> None:
        try:
            with self._db:
                self._db.execute("UPDATE runs SET updated_at=? WHERE run_id=?", (time.time(), run_id))
        except sqlite3.Error as e:
            raise StoreError(f"cannot update run {run_id}: {e}") from e

    def finish_run(self, run_id: str, summary: dict) -> None:
        try:
            with self._db:
                self._db.execute("UPDATE runs SET updated_at=?, status='finished', summary=? WHERE run_id=?",
                                 (time.time(), json.dumps(summary, default=str), run_id))
        except sqlite3.Error as e:
            raise StoreError(f"cannot finish run {run_id}: {e}") from e

    @staticmethod
    def _run_row(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["simulated"] = bool(d["simulated"])
        d["summary"] = json.loads(d["summary"]) if d["summary"] else None
        return d

    def list_runs(self) -> list[dict]:
        """Newest first. Runs that only exist as incident rows (older databases) get a minimal entry."""
        try:
            rows = [self._run_row(r) for r in self._db.execute(
                "SELECT * FROM runs ORDER BY started_at DESC").fetchall()]
            known = {r["run_id"] for r in rows}
            for r in self._db.execute(
                    "SELECT run_id, MAX(simulated) AS sim FROM incidents GROUP BY run_id").fetchall():
                if r["run_id"] not in known:
                    rows.append({"run_id": r["run_id"], "name": "unknown", "source": "unknown",
                                 "fps": None, "duration_s": None, "mode": "unknown",
                                 "detector": "unknown", "simulated": bool(r["sim"]),
                                 "started_at": None, "updated_at": None, "status": "unknown",
                                 "summary": None, "metadata_missing": True})
            return rows
        except sqlite3.Error as e:
            raise StoreError(f"cannot list runs: {e}") from e

    def get_run(self, run_id: str) -> Optional[dict]:
        return next((r for r in self.list_runs() if r["run_id"] == run_id), None)

    # -- image samples ---------------------------------------------------------
    def save_samples(self, run_id: str, incident_id: str, samples: list[tuple[str, Optional[float], bytes]]) -> None:
        """Replace the samples of one incident. Each item is (label, ts, jpeg_bytes)."""
        try:
            with self._db:
                self._db.execute("DELETE FROM samples WHERE run_id=? AND incident_id=?", (run_id, incident_id))
                self._db.executemany("INSERT INTO samples VALUES (?,?,?,?,?,?)",
                                     [(run_id, incident_id, i, label, ts, sqlite3.Binary(jpg))
                                      for i, (label, ts, jpg) in enumerate(samples)])
        except sqlite3.Error as e:
            raise StoreError(f"cannot save samples for {incident_id}: {e}") from e

    def list_samples(self, run_id: str, incident_id: str) -> list[dict]:
        try:
            rows = self._db.execute("SELECT idx, label, ts FROM samples WHERE run_id=? AND incident_id=? ORDER BY idx",
                                    (run_id, incident_id)).fetchall()
        except sqlite3.Error as e:
            raise StoreError(f"cannot list samples: {e}") from e
        return [{"index": r["idx"], "label": r["label"], "ts": r["ts"]} for r in rows]

    def get_sample(self, run_id: str, incident_id: str, idx: int) -> Optional[bytes]:
        try:
            r = self._db.execute("SELECT jpeg FROM samples WHERE run_id=? AND incident_id=? AND idx=?",
                                 (run_id, incident_id, idx)).fetchone()
        except sqlite3.Error as e:
            raise StoreError(f"cannot read sample: {e}") from e
        return None if r is None else bytes(r["jpeg"])

    # -- retention --------------------------------------------------------------
    def delete_run(self, run_id: str) -> int:
        """Remove one run and everything stored for it. Returns the number of incidents removed."""
        try:
            with self._db:
                n = self._db.execute("SELECT COUNT(*) FROM incidents WHERE run_id=?", (run_id,)).fetchone()[0]
                self._db.execute("DELETE FROM reports WHERE run_id=?", (run_id,))
                self._db.execute("DELETE FROM samples WHERE run_id=?", (run_id,))
                self._db.execute("DELETE FROM incidents WHERE run_id=?", (run_id,))
                self._db.execute("DELETE FROM runs WHERE run_id=?", (run_id,))
            return n
        except sqlite3.Error as e:
            raise StoreError(f"cannot delete run {run_id}: {e}") from e

    def prune_runs(self, keep: int) -> list[str]:
        """Keep the newest ``keep`` runs that have metadata; delete the rest. Never deletes a run
        that is still marked running and was updated in the last 5 minutes."""
        if keep < 1:
            raise ValueError("keep must be >= 1")
        runs = [r for r in self.list_runs() if not r.get("metadata_missing")]
        now = time.time()
        removed = []
        for r in runs[keep:]:
            if r["status"] == "running" and now - (r["updated_at"] or 0) < 300:
                continue
            self.delete_run(r["run_id"])
            removed.append(r["run_id"])
        return removed

