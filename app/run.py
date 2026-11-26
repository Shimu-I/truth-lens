"""Command-line runner.

Usage:
  python -m app.run --source data/demo.mp4 [--paced] [--detector yolo] [--detect-every 3]
                    [--db data/incidents.db] [--inject darken:10:15:0.2 ...]

--inject KIND:START:END[:PARAM] adds a SIMULATED frame-level fault (kinds: interruption, stop,
freeze, delay, darken, blur; END may be 'inf'). Any injected fault marks the whole run as
simulated in the database and in reports.
"""
import argparse
import sys
import time

import numpy as np

from app.monitoring.detector import DetectorError, YoloDetector
from app.monitoring.faults import FaultSpec
from app.monitoring.source import LiveSource, SourceError, VideoFileSource
from app.logging_setup import redact
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore, StoreError

FRAME_FAULTS = {"interruption", "stop", "freeze", "delay", "darken", "blur"}


def parse_fault(spec: str) -> FaultSpec:
    parts = spec.split(":")
    if len(parts) not in (3, 4):
        raise ValueError(f"bad --inject {spec!r}: expected KIND:START:END[:PARAM]")
    kind = parts[0]
    if kind not in FRAME_FAULTS:
        raise ValueError(f"bad --inject {spec!r}: kind must be one of {sorted(FRAME_FAULTS)}")
    try:
        start = float(parts[1])
        end = float("inf") if parts[2] == "inf" else float(parts[2])
        param = float(parts[3]) if len(parts) == 4 else 0.0
    except ValueError as e:
        raise ValueError(f"bad --inject {spec!r}: numbers expected ({e})") from e
    # These kinds do nothing without a parameter; a silent no-op fault looks like a missed detection.
    if kind in ("darken", "delay") and len(parts) != 4:
        raise ValueError(f"bad --inject {spec!r}: {kind} needs a PARAM")
    if kind == "blur" and (len(parts) != 4 or int(param) < 3):
        raise ValueError(f"bad --inject {spec!r}: blur needs an odd kernel size >= 3 as PARAM, e.g. blur:18:23:9")
    return FaultSpec(kind, start, end, param)   # FaultSpec validates start < end


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.run", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="video file, or a stream URL (rtsp://, http://) / camera index with --live")
    ap.add_argument("--live", action="store_true", help="treat --source as a live stream: real time, reconnects, runs until Ctrl-C or --max-seconds")
    ap.add_argument("--fps", type=float, default=0.0, help="expected fps for --live when the stream does not report one")
    ap.add_argument("--max-seconds", type=float, default=None, help="stop a --live run after this many seconds")
    ap.add_argument("--paced", action="store_true", help="real-time playback with a watchdog thread")
    ap.add_argument("--detector", choices=["none", "yolo"], default="none")
    ap.add_argument("--model", default="models/yolo11n.pt")
    ap.add_argument("--detect-every", type=int, default=1, metavar="N",
                    help="run the detector on every Nth frame")
    ap.add_argument("--db", default="data/incidents.db")
    ap.add_argument("--name", default="cam0", help="source/camera identifier stored with incidents")
    ap.add_argument("--no-samples", action="store_true", help="do not save image samples as incident evidence (privacy)")
    ap.add_argument("--inject", action="append", default=[], metavar="SPEC")
    a = ap.parse_args(argv)

    try:
        faults = [parse_fault(s) for s in a.inject]
        if a.detect_every < 1:
            raise ValueError("--detect-every must be >= 1")
        if a.live:
            if a.inject:
                raise ValueError("--inject is for recorded files, not --live")
            target = int(a.source) if a.source.isdigit() else a.source
            source = LiveSource(target, fps=a.fps, max_seconds=a.max_seconds)
            a.paced = True
        else:
            source = VideoFileSource(a.source, paced=a.paced)
        fps, duration = source.info()
        detector = YoloDetector(a.model) if a.detector == "yolo" else None
        if detector is not None:
            # Cold start (lazy init on the first call) would otherwise look like a stream delay.
            warm = time.perf_counter()
            detector.detect(np.zeros((360, 640, 3), dtype=np.uint8))
            print(f"detector warm-up took {time.perf_counter() - warm:.1f} s (excluded from monitoring)")
        import os
        os.makedirs(os.path.dirname(a.db) or ".", exist_ok=True)
        store = IncidentStore(a.db)
    except (ValueError, SourceError, DetectorError, StoreError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    pipe = MonitoringPipeline(
        fps, store=store, source_name=a.name, simulated=bool(faults), detector=detector,
        detect_every=a.detect_every, save_samples=not a.no_samples,
        run_meta={"source": redact(a.source), "fps": fps, "duration_s": duration,
                  "mode": "paced" if a.paced else "unpaced", "detector": a.detector})
    print(f"run {pipe.run_id}: {redact(a.source)} ({fps:.1f} fps, {duration:.1f} s), "
          f"{'paced real-time' if a.paced else 'unpaced virtual time'}, "
          f"detector={a.detector}" + (f", SIMULATED faults: {a.inject}" if faults else ""))
    t_run = time.perf_counter()
    try:
        summary = run_source(source, pipe, a.paced, faults)
    except SourceError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    finally:
        store.close()

    print(f"frames={summary['frames']} observations={summary['observations']} "
          f"store_errors={summary['store_errors']} wall={time.perf_counter() - t_run:.1f}s "
          f"(video {duration:.1f}s)")
    for iid, cat, state in summary["incidents"]:
        print(f"  {iid} {cat} {state}")
    if not summary["incidents"]:
        print("  no incidents")
    if summary["inference"]:
        s = summary["inference"]
        print(f"inference: ok={s['calls_ok']} failed={s['calls_failed']} "
              f"mean={s['mean_latency_s'] * 1000:.1f}ms p95={s['p95_latency_s'] * 1000:.1f}ms")
    print(f"stored in {a.db} (run {summary['run_id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
