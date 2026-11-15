"""End to end on real video files (generated with OpenCV) and the CLI. Faults are SIMULATED.

The paced test runs in real time (about 8 s) because it exists to prove the watchdog thread works.
"""
import time

import cv2
import numpy as np
import pytest

from app.monitoring.faults import FaultSpec
from app.monitoring.source import SourceError, VideoFileSource
from app.run import main, parse_fault
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore
from tests.helpers import FlatSampler


def make_video(path, seconds, fps=15):
    rng = np.random.default_rng(3)
    base = cv2.GaussianBlur(rng.integers(60, 140, (120, 160, 3), dtype=np.uint8), (5, 5), 0)
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    assert w.isOpened(), "OpenCV cannot write mp4v here"
    for i in range(seconds * fps):
        f = base.copy()
        x = (i * 3) % 120
        cv2.rectangle(f, (x, 40), (x + 30, 80), (40, 200, 240), -1)
        w.write(f)
    w.release()
    return str(path)


def test_source_info_and_missing_file(tmp_path):
    p = make_video(tmp_path / "v.mp4", 4)
    fps, dur = VideoFileSource(p).info()
    assert fps == pytest.approx(15.0) and dur == pytest.approx(4.0, abs=0.2)
    with pytest.raises(SourceError):
        VideoFileSource(str(tmp_path / "nope.mp4")).info()


def test_unpaced_real_file_darkness_incident(tmp_path):
    p = make_video(tmp_path / "v.mp4", 40)
    store = IncidentStore()
    src = VideoFileSource(p)
    pipe = MonitoringPipeline(15.0, store=store, simulated=True, sampler=FlatSampler())
    s = run_source(src, pipe, paced=False, faults=[FaultSpec("darken", 10, 15, 0.2)])
    assert s["frames"] == 600
    assert [(c, st) for _, c, st in s["incidents"]] == [("IMAGE_BRIGHTNESS_DEGRADED", "RESOLVED")]


def test_paced_watchdog_thread_detects_stall_in_real_time(tmp_path):
    p = make_video(tmp_path / "v.mp4", 8)
    src = VideoFileSource(p, paced=True)
    pipe = MonitoringPipeline(15.0, simulated=True, sampler=FlatSampler())
    t = time.monotonic()
    s = run_source(src, pipe, paced=True, faults=[FaultSpec("stop", 3)])
    elapsed = time.monotonic() - t
    assert 7.0 < elapsed < 12.0               # really ran in real time
    assert [(c, st) for _, c, st in s["incidents"]] == [("STREAM_UNAVAILABLE", "INVESTIGATING")]
    stall = next(o for o in pipe.observations if o.kind == "STREAM_STALLED")
    assert 4.5 < stall.ts < 6.5               # about 2 s after the last frame at t=3


def test_parse_fault_valid_and_invalid():
    f = parse_fault("darken:10:15:0.2")
    assert (f.kind, f.start, f.end, f.param) == ("darken", 10.0, 15.0, 0.2)
    assert parse_fault("stop:5:inf").end == float("inf")
    for bad in ["darken", "darken:1", "explode:1:2", "darken:a:2", "darken:5:5",
                "inference_fail:1:2"]:
        with pytest.raises(ValueError):
            parse_fault(bad)


def test_cli_end_to_end_and_error_codes(tmp_path, capsys):
    p = make_video(tmp_path / "v.mp4", 40)
    db = str(tmp_path / "sub" / "i.db")
    assert main(["--source", p, "--db", db, "--inject", "darken:10:15:0.2"]) == 0
    out = capsys.readouterr().out
    assert "SIMULATED" in out and "IMAGE_BRIGHTNESS_DEGRADED RESOLVED" in out
    (inc,) = IncidentStore(db).list_incidents()
    assert inc.simulated and inc.category == "IMAGE_BRIGHTNESS_DEGRADED"

    assert main(["--source", str(tmp_path / "missing.mp4"), "--db", db]) == 2
    assert main(["--source", p, "--db", db, "--inject", "bogus:1:2"]) == 2
    assert main(["--source", p, "--db", db, "--detect-every", "0"]) == 2
    assert main(["--source", p, "--db", str(tmp_path), "--inject", "darken:10:15:0.2"]) == 2


@pytest.mark.parametrize("bad", ["blur:1:5", "blur:1:5:1", "darken:1:5", "delay:1:5"])
def test_parse_fault_rejects_silent_noop_faults(bad):
    with pytest.raises(ValueError):
        parse_fault(bad)
