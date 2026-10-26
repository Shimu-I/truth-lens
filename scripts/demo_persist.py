"""Run simulated faults, store the incidents in SQLite, then query and export a report.

Usage: python -m scripts.demo_persist [db_path]
Creates data/incidents.db by default (git-ignored). All incidents are SIMULATED.
"""
import os
import sys

from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig
from app.pipeline import process_and_store
from app.storage import IncidentStore


def main(db_path: str = "data/incidents.db") -> int:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    store = IncidentStore(db_path)
    faults = [FaultSpec("darken", 10, 15, 0.2), FaultSpec("freeze", 22, 27)]
    r = run_scenario("demo", faults, SyntheticSource(fps=15.0, duration_s=40.0),
                     StreamHealthConfig(expected_fps=15.0))
    run_id, _ = process_and_store(r.observations, 50.0, store, simulated=True)
    print(f"run {run_id} stored in {db_path}")
    for inc in store.list_incidents(run_id=run_id):
        print(f"  {inc.id} {inc.category:28} {inc.severity:6} {inc.state.value:9} "
              f"start={inc.start_ts:.1f}s simulated={inc.simulated}")
    first = store.list_incidents(run_id=run_id, category="IMAGE_BRIGHTNESS_DEGRADED")[0]
    out = f"data/report_{run_id}_{first.id}.md"
    with open(out, "w") as fh:
        fh.write(store.get_report(run_id, first.id).to_markdown())
    print(f"exported {out}")
    print("log excerpts:")
    for line in store.get_log_excerpts(run_id, first.id):
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
