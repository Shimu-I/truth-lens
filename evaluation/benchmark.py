"""Benchmark harness. Follows docs/benchmark_protocol.md.

Usage: python -m evaluation.benchmark [--skip-yolo] [--out evaluation/results]
Writes results.json and results.md. Fault/synthetic parts are SIMULATED; the
overhead section is real wall-clock timing on this machine.
"""
import argparse
import json
import os
import platform
import sys
import time
from dataclasses import dataclass

from app.diagnostics.incidents import EngineConfig, IncidentEngine, State
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.quality_monitor import QualityMonitor
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig, StreamHealthMonitor
from evaluation.stats import rate, summarize

FPS, DURATION, SIZE = 15.0, 40.0, (160, 120)
N_TRIALS = 10
CFG = StreamHealthConfig(expected_fps=FPS)


@dataclass(frozen=True)
class Scenario:
    name: str
    kind: str
    length: float | None   # None = never ends
    param: float = 0.0
    category: str = ""


SCENARIOS = [
    Scenario("interruption_5s", "interruption", 5, 0, "STREAM_UNAVAILABLE"),
    Scenario("stream_stops", "stop", None, 0, "STREAM_UNAVAILABLE"),
    Scenario("frozen_5s", "freeze", 5, 0, "POSSIBLE_FROZEN_STREAM"),
    Scenario("delay_1s_5s", "delay", 5, 1.0, "FRAME_DELIVERY_DELAY"),
    Scenario("darken_x0.2_5s", "darken", 5, 0.2, "IMAGE_BRIGHTNESS_DEGRADED"),
    Scenario("blur_k15_5s", "blur", 5, 15, "IMAGE_BLUR_SUSPECTED"),
    Scenario("inference_fail_5s", "inference_fail", 5, 0, "INFERENCE_SERVICE_UNAVAILABLE"),
    Scenario("inference_slow_5s", "inference_slow", 5, 1.0, "INFERENCE_LATENCY_ELEVATED"),
    Scenario("cpu98_10s", "resource_pressure", 10, 98.0, "RESOURCE_PRESSURE"),
]
SWEEP_FACTORS = [0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2]


def trial(sc: Scenario, i: int, param: float | None = None) -> dict:
    start = 8 + 0.7 * i
    end = float("inf") if sc.length is None else start + sc.length
    fault = FaultSpec(sc.kind, start, end, sc.param if param is None else param)
    src = SyntheticSource(fps=FPS, duration_s=DURATION, size=SIZE, seed=100 + i)
    r = run_scenario(sc.name, [fault], src, CFG, inference=True)
    eng = IncidentEngine(EngineConfig(), simulated=True)
    eng.process(r.observations, end_ts=DURATION + 10)
    fr = r.fault_results[0]
    recovery = None
    if sc.length is not None and eng.incidents and eng.incidents[0].resolved_ts is not None:
        recovery = eng.incidents[0].resolved_ts - end
    return {
        "detected": fr.detected, "delay_s": fr.detection_delay_s,
        "false_alarms": len(r.false_alarms),
        "correct_incident": [x.category for x in eng.incidents] == [sc.category],
        "resolved": bool(eng.incidents) and eng.incidents[0].state is State.RESOLVED,
        "recovery_s": None if recovery is None else round(recovery, 3),
    }


def summarize_trials(rows: list[dict], has_end: bool) -> dict:
    n = len(rows)
    delays = [r["delay_s"] for r in rows if r["detected"]]
    rec = [r["recovery_s"] for r in rows if r["recovery_s"] is not None]
    return {
        "trials": n,
        "detected": sum(r["detected"] for r in rows),
        "recall": rate(sum(r["detected"] for r in rows), n),
        "correct_single_incident": sum(r["correct_incident"] for r in rows),
        "resolved": sum(r["resolved"] for r in rows) if has_end else None,
        "false_alarms_in_fault_runs": sum(r["false_alarms"] for r in rows),
        "detection_delay_s": summarize(delays),
        "recovery_latency_s": summarize(rec) if has_end else None,
    }


def run_fault_trials() -> dict:
    return {sc.name: summarize_trials([trial(sc, i) for i in range(N_TRIALS)],
                                      sc.length is not None) for sc in SCENARIOS}


def run_sweep() -> dict:
    base = next(s for s in SCENARIOS if s.kind == "darken")
    out = {}
    for f in SWEEP_FACTORS:
        rows = [trial(base, i, param=f) for i in range(N_TRIALS)]
        out[str(f)] = {"detected": sum(r["detected"] for r in rows), "trials": N_TRIALS}
    return out


def run_fault_free(n_runs: int = 20) -> dict:
    alarms, kinds = 0, {}
    for i in range(n_runs):
        src = SyntheticSource(fps=FPS, duration_s=DURATION, size=SIZE, seed=500 + i)
        r = run_scenario("clean", [], src, CFG, inference=True)
        alarms += len(r.false_alarms)
        for o in r.false_alarms:
            kinds[o.kind] = kinds.get(o.kind, 0) + 1
    hours = n_runs * DURATION / 3600
    return {"runs": n_runs, "simulated_seconds": n_runs * DURATION, "false_alarms": alarms,
            "false_alarms_per_simulated_hour": alarms / hours, "by_kind": kinds}


def time_calls(fn, frames, warmup: int = 20) -> list[float]:
    out = []
    for i, f in enumerate(frames):
        t = time.perf_counter()
        fn(f)
        dt = time.perf_counter() - t
        if i >= warmup:
            out.append(dt * 1000)
    return out


def run_overhead(skip_yolo: bool) -> dict:
    res = {}
    for w, h in [(640, 360), (1280, 720)]:
        frames = list(SyntheticSource(fps=FPS, duration_s=20, size=(w, h), seed=1).frames())[:300]
        sm = StreamHealthMonitor(CFG)
        qm = QualityMonitor()
        both_s, both_q = StreamHealthMonitor(CFG), QualityMonitor()
        res[f"{w}x{h}"] = {
            "stream_health_ms": summarize(time_calls(sm.update, frames)),
            "quality_ms": summarize(time_calls(qm.update, frames)),
            "both_ms": summarize(time_calls(lambda f: (both_s.update(f), both_q.update(f)), frames)),
        }
    if skip_yolo or not (os.path.exists("models/yolo11n.pt") and os.path.exists("data/bus.jpg")):
        res["yolo"] = None
        return res
    import cv2
    from app.monitoring.detector import YoloDetector
    det = YoloDetector("models/yolo11n.pt")
    img = cv2.imread("data/bus.jpg")
    for _ in range(3):
        det.detect(img)
    lat = []
    for _ in range(30):
        t = time.perf_counter()
        det.detect(img)
        lat.append((time.perf_counter() - t) * 1000)
    res["yolo"] = {"image": list(img.shape), "imgsz": 640, **summarize(lat)}
    return res


def environment() -> dict:
    import cv2
    import numpy
    import psutil
    env = {"python": platform.python_version(), "machine": platform.machine(),
           "cpu_count": psutil.cpu_count(), "opencv": cv2.__version__, "numpy": numpy.__version__}
    try:
        import torch
        import ultralytics
        env.update(torch=torch.__version__, ultralytics=ultralytics.__version__)
    except ImportError:
        pass
    return env


def fmt(v, nd=3):
    return "n/a" if v is None else f"{v:.{nd}f}"


def to_markdown(r: dict) -> str:
    L = ["# Benchmark results", "",
         "Generated by `python -m evaluation.benchmark`. Protocol: `docs/benchmark_protocol.md`.",
         "**Fault trials, false alarms and the sweep use SIMULATED faults on SYNTHETIC frames "
         "with a virtual clock. Overhead timing is real wall-clock on this machine.**", "",
         f"Environment: `{json.dumps(r['environment'])}`", "",
         f"Setup: {FPS:g} fps, {SIZE[0]}x{SIZE[1]}, {DURATION:g} s per run, "
         f"{N_TRIALS} trials per scenario, default monitor configs.", "",
         "## Fault detection (N=10 per scenario)", "",
         "| Scenario | Detected | Correct single incident | Resolved | Delay median / p95* / max (s) "
         "| Recovery latency median / max (s) | Alarms in fault runs |",
         "|---|---|---|---|---|---|---|"]
    for name, s in r["faults"].items():
        d, rc = s["detection_delay_s"], s["recovery_latency_s"]
        res = "n/a (never ends)" if s["resolved"] is None else f"{s['resolved']}/{s['trials']}"
        rec = "n/a" if rc is None else f"{fmt(rc['median'])} / {fmt(rc['max'])}"
        L.append(f"| {name} | {s['detected']}/{s['trials']} | {s['correct_single_incident']}/{s['trials']} "
                 f"| {res} | {fmt(d['median'])} / {fmt(d['p95'])} / {fmt(d['max'])} | {rec} "
                 f"| {s['false_alarms_in_fault_runs']} |")
    L += ["", "\\* With 10 trials the p95 equals the max or second-largest value; treat it as a rough bound.", "",
          "How to read these numbers:", "",
          "- Delays barely vary between trials because time is virtual. The small spread is frame "
          "and watchdog-tick granularity, **not** real network or scheduling jitter.",
          "- Recovery latency is about `quiet_s + recovery_s` (1 s + 5 s) plus any confirmation "
          "window **by construction**. It shows the engine follows its configured rules, not an "
          "independently measured recovery time.",
          "- Delay includes persistence windows (e.g. 10 frames for quality, 2 s stall timeout), "
          "so it is end-to-end detection latency, not compute time.",
          "- Thresholds were set before this run and not tuned on this data.", ""]
    ff = r["fault_free"]
    L += ["## False alarms on fault-free input", "",
          f"{ff['runs']} runs, {ff['simulated_seconds']:g} simulated seconds: "
          f"**{ff['false_alarms']} false alarms** "
          f"({fmt(ff['false_alarms_per_simulated_hour'], 2)} per simulated hour). "
          f"By kind: `{json.dumps(ff['by_kind'])}`.", "",
          "Zero observed alarms on synthetic noise is **not** evidence of zero alarms on a real camera "
          "(real scenes have auto-exposure, compression, lighting drift, motion).", "",
          "## Brightness threshold sensitivity", "",
          "| Brightness factor (fraction of baseline) | Detected |", "|---|---|"]
    for f, s in r["sweep"].items():
        L.append(f"| {f} | {s['detected']}/{s['trials']} |")
    L += ["", "Enter threshold is 0.5 of baseline; detection is expected only below it. The 0.5 row "
          "is detected only because 8-bit truncation makes the measured ratio about 0.498; it "
          "marks the boundary, not a safety margin. Factors between 0.5 and 0.6 were not tested.", "",
          "## Monitoring overhead (real timing, per frame, after warm-up)", "",
          "| Frame size | Stream health mean / p95 (ms) | Quality mean / p95 (ms) | Both mean / p95 (ms) |",
          "|---|---|---|---|"]
    for size in ("640x360", "1280x720"):
        o = r["overhead"][size]
        L.append(f"| {size} | {fmt(o['stream_health_ms']['mean'])} / {fmt(o['stream_health_ms']['p95'])} "
                 f"| {fmt(o['quality_ms']['mean'])} / {fmt(o['quality_ms']['p95'])} "
                 f"| {fmt(o['both_ms']['mean'])} / {fmt(o['both_ms']['p95'])} |")
    y = r["overhead"]["yolo"]
    if y is None:
        L += ["", "YOLO timing skipped (weights or image missing, or `--skip-yolo`)."]
    else:
        both = r["overhead"]["640x360"]["both_ms"]["mean"]
        L += ["", f"YOLO11n CPU, imgsz=640, {y['image']} image, {y['n']} calls after 3 warm-up: "
              f"mean {fmt(y['mean'], 1)} ms, p95 {fmt(y['p95'], 1)} ms.",
              f"Monitoring (stream + quality, 640x360) is about {fmt(100 * both / y['mean'], 1)}% of mean "
              "YOLO latency on this machine."]
    L += ["", "Overhead was timed on synthetic frames in a 2-vCPU cloud container; image-quality "
          "analysis dominates the monitoring cost. Re-run on your laptop for your own numbers.",
          "", "Not measured: whole-process CPU and memory over a long run, thread contention, SQLite I/O.", ""]
    return "\n".join(L)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-yolo", action="store_true")
    ap.add_argument("--out", default="evaluation/results")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    result = {"environment": environment(), "faults": run_fault_trials(), "sweep": run_sweep(),
              "fault_free": run_fault_free(), "overhead": run_overhead(a.skip_yolo)}
    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(result, fh, indent=2)
    with open(os.path.join(a.out, "results.md"), "w") as fh:
        fh.write(to_markdown(result))
    print(f"wrote {a.out}/results.json and results.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
