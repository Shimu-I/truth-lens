"""Measure the monitor's own CPU and memory over a long real-time run.

Usage: python -m scripts.measure_overhead VIDEO [--detector yolo] [--out data/overhead.json]
Samples this process (psutil) once per second while the pipeline runs paced. Compares against a
decode-only baseline that reads the same video at the same pace without monitoring, so the cost
of the monitoring itself is the difference. One run on one machine: indicative, not a benchmark.
"""
import argparse
import json
import statistics
import threading
import time

import psutil

from app.monitoring.source import VideoFileSource
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore


def sampled(fn):
    proc = psutil.Process()
    proc.cpu_percent(None)
    cpu, rss, stop = [], [], threading.Event()

    def loop():
        while not stop.wait(1.0):
            cpu.append(proc.cpu_percent(None))
            rss.append(proc.memory_info().rss / 1e6)

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    t0 = time.perf_counter()
    out = fn()
    wall = time.perf_counter() - t0
    stop.set()
    t.join()
    third = max(1, len(rss) // 3)
    return {"wall_s": round(wall, 1), "samples": len(cpu),
            "cpu_mean_pct": round(statistics.mean(cpu), 1), "cpu_p95_pct": round(sorted(cpu)[int(len(cpu) * 0.95) - 1], 1),
            "rss_mb_start": round(statistics.mean(rss[:third]), 1), "rss_mb_end": round(statistics.mean(rss[-third:]), 1),
            "rss_mb_max": round(max(rss), 1)}, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--detector", choices=["none", "yolo"], default="none")
    ap.add_argument("--detect-every", type=int, default=3)
    ap.add_argument("--out", default="data/overhead.json")
    a = ap.parse_args()
    src = VideoFileSource(a.video, paced=True)
    fps, dur = src.info()

    def decode_only():
        n = 0
        for _ in VideoFileSource(a.video, paced=True).frames():
            n += 1
        return n

    detector = None
    if a.detector == "yolo":
        import numpy as np
        from app.monitoring.detector import YoloDetector
        detector = YoloDetector("models/yolo11n.pt")
        detector.detect(np.zeros((360, 640, 3), dtype=np.uint8))   # warm-up

    def monitored():
        store = IncidentStore(":memory:")
        pipe = MonitoringPipeline(fps, store=store, source_name="m", detector=detector,
                                  detect_every=a.detect_every,
                                  run_meta={"source": a.video, "fps": fps, "duration_s": dur,
                                            "mode": "paced", "detector": a.detector})
        out = run_source(VideoFileSource(a.video, paced=True), pipe, paced=True)
        out["incident_details"] = [
            {"id": i.id, "category": i.category, "start_s": round(i.start_ts, 2),
             "end_s": None if i.end_ts is None else round(i.end_ts, 2),
             "first_observation": (i.symptoms[0].kind, i.symptoms[0].detail) if i.symptoms else None}
            for i in pipe.engine.incidents]
        return out

    base, frames = sampled(decode_only)
    mon, summary = sampled(monitored)
    result = {"video": a.video, "video_s": round(dur, 1), "fps": fps, "detector": a.detector,
              "cpus": psutil.cpu_count(), "decode_only": base, "monitored": mon,
              "frames": summary["frames"], "incidents": summary["incidents"], "incident_details": summary.get("incident_details", []),
              "note": "single run, one machine; cpu% is of one core, summed over threads"}
    with open(a.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
