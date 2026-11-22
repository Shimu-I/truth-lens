"""A monitor killed with SIGKILL must leave a readable database, and the next run must work.

Real subprocess, real time (about 14 s). Faults are SIMULATED.
"""
import os
import signal
import subprocess
import sys
import time

import pytest

from app.storage import IncidentStore


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    path = tmp_path_factory.mktemp("v") / "v.mp4"
    subprocess.run([sys.executable, "-m", "scripts.make_sample_video", str(path), "40", "15"],
                   check=True, capture_output=True)
    return str(path)


def test_sigkill_leaves_readable_db_and_next_run_works(video, tmp_path):
    db = str(tmp_path / "c.db")
    cmd = [sys.executable, "-m", "app.run", "--source", video, "--paced", "--db", db,
           "--inject", "darken:2:30:0.2"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(13)                                   # fault confirmed (~2 s + 2 s), flushed every 5 s
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    assert p.returncode == -signal.SIGKILL

    store = IncidentStore(db)
    runs = store.list_runs()
    assert len(runs) == 1 and runs[0]["status"] == "running"          # never finished: honest, not "finished"
    incs = store.list_incidents()
    assert [i.category for i in incs] == ["IMAGE_BRIGHTNESS_DEGRADED"]  # flushed before the crash
    assert store.get_report(runs[0]["run_id"], incs[0].id) is not None
    store.close()

    r = subprocess.run([sys.executable, "-m", "app.run", "--source", video, "--db", db],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    store = IncidentStore(db)
    statuses = sorted(x["status"] for x in store.list_runs())
    assert statuses == ["finished", "running"]
    store.close()
