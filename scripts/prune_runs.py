"""Delete old runs from an incident database, keeping the newest N.

Usage: python -m scripts.prune_runs --db data/incidents.db --keep 20
A run still marked running and updated in the last 5 minutes is never deleted.
"""
import argparse

from app.storage import IncidentStore


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--keep", type=int, required=True)
    a = ap.parse_args()
    store = IncidentStore(a.db)
    removed = store.prune_runs(a.keep)
    store.close()
    print(f"removed {len(removed)} run(s): {', '.join(removed) or '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
