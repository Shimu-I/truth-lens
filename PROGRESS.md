# When the Camera Lies: Progress Log

Last updated: 2026-11-04 (through Milestone 9)

**How to read this log**

| Mark | Meaning |
|---|---|
| ✅ Claude ran | Executed by Claude in its cloud workspace, output observed |
| 🧑 You ran | You executed it on your laptop and confirmed the result (update this column yourself) |
| ⬜ Not run | Written but never executed by anyone |
| ⏳ Pending | Not built yet |

Important: "Claude ran" was on a different machine from yours (2 CPU cores, 7.8 GB RAM,
Python 3.13.17, opencv-python-headless 5.0.0.93, numpy 2.5.4, pytest 9.1.1).
Nothing below counts as verified on **your** laptop until you tick the "You ran" column.
Run scripts from the project root with `python -m scripts.<name>` (not `python scripts/<name>.py`).

## Status at a glance

| Milestone | Built | Tested by Claude (cloud) | Run by you (laptop) |
|---|---|---|---|
| M1 quality metrics, video probe | ✅ | ✅ | ⬜ |
| M2 stream health, fault injection | ✅ | ✅ | ⬜ |
| M3 brightness/blur monitor | ✅ | ✅ | ⬜ |
| M4 incident engine, diagnostic reports | ✅ | ✅ | ⬜ |
| M5 logging, SQLite | ✅ | ✅ | ⬜ |
| M6 detector, inference + resource monitors | ✅ | ✅ | ⬜ |
| M7 benchmark protocol + run (synthetic) | ✅ | ✅ | ⬜ |
| M8 detection evaluation (leaky dataset) | ✅ | ✅ | ⬜ |
| M9 live pipeline + CLI runner (video files, paced real-time) | ✅ | ✅ | ⬜ |
| M10 read-only API + web UI (overview, incidents, investigation, performance, config) | ✅ | ✅ | ⬜ |
| M11 first run on REAL footage (OpenCV `vtest.avi`, no tuning) | ✅ | ✅ | ⬜ |
| M12 README, packaging fix, Dockerfile + compose | ✅ | ⚠️ README and `pip install -e` tested; **Docker files NOT tested** | ⬜ |
| M13 live/RTSP source, overhead measurement, crash test, retention, demo script | ✅ | ✅ (not against a real RTSP camera) | ⬜ |
| M14 UI redesign: Home, Features, Manual, no sidebar, larger text, your colour palette | ✅ | ✅ screenshots checked (desktop 1280, phone 390) | ⬜ |
| M15 documentation folder (15 files, simple English) | ✅ | n/a | ⬜ |
| M17 image samples + retention, YOLO overhead, CI workflow, demo video | ✅ | ✅ (CI workflow not run) | ⬜ |
| Frigate/MQTT, tuning on your own footage, Docker run | ⏳ | ❌ | ⬜ |

Automated tests: **191 passing in my workspace**. Passing on your laptop: **unknown, nobody has run them there.**

---

## Milestone 1: quality metrics and video probe

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Environment check (Python, git, cores, RAM) | ✅ | ⬜ | Workspace only; **run it on your laptop and record it** |
| venv + `pip install` | ✅ | ⬜ | OK |
| `tests/unit/test_quality.py` | ✅ | ⬜ | 3 passed |
| `python -m scripts.make_sample_video` | ✅ | ⬜ | 150 frames, 15 fps, synthetic |
| `python -m scripts.probe_video data/sample.mp4` | ✅ | ⬜ | 150 frames, brightness about 101.6 |

## Milestone 2: stream health, fault injection, scenario harness

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `tests/unit/test_stream_health.py` | ✅ | ⬜ | gap, latency, frozen, stall, resolution, config validation |
| `tests/unit/test_faults.py` | ✅ | ⬜ | interruption, stop, freeze, delay, darken, invalid specs |
| `tests/fault_injection/test_stream_scenarios.py` | ✅ | ⬜ | 5 stream faults detected, 0 false alarms |

## Milestone 3: quality monitor (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `tests/unit/test_quality_monitor.py` | ✅ | ⬜ | warm-up, persistence, hysteresis, onset time, darkness not read as blur |
| darken / blur faults through the harness | ✅ | ⬜ | both detected, no cross-triggering, 0 false alarms |

## Milestone 4: incident engine and diagnostic reports (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `tests/unit/test_incident_engine.py` | ✅ | ⬜ | lifecycle, dedup, blip, re-trigger, absorption, unique IDs |
| `tests/unit/test_reports.py` | ✅ | ⬜ | 5 sections for every category, category-specific content |
| `tests/fault_injection/test_end_to_end_incidents.py` | ✅ | ⬜ | each fault gives exactly 1 resolved incident |
| Full suite `pytest -q` | ✅ | ⬜ | 66 passed at the end of M4 (83 now, see M5) |
| `python -m scripts.run_fault_scenarios` | ✅ | ⬜ | table below |
| `python -m scripts.demo_report` | ✅ | ⬜ | prints a darkness report |

### Scenario results (SIMULATED faults, synthetic source, virtual clock, 15 fps, 40 s, one run each)

| Scenario | Detected | Delay (s) | First observation | False alarms | Incident (final state) |
|---|---|---|---|---|---|
| baseline_no_fault | n/a | n/a | none | 0 | none |
| short_interruption_1s | yes | 1.0 | FRAME_GAP | 0 | FRAME_DELIVERY_DELAY (RESOLVED) |
| long_interruption_5s | yes | 2.0 | STREAM_STALLED | 0 | STREAM_UNAVAILABLE (RESOLVED) |
| frozen_5s | yes | 0.533 | FROZEN_FRAMES | 0 | POSSIBLE_FROZEN_STREAM (RESOLVED) |
| delay_1s_for_5s | yes | 1.0 | FRAME_GAP | 0 | FRAME_DELIVERY_DELAY (RESOLVED) |
| stream_stops | yes | 2.0 | STREAM_STALLED | 0 | STREAM_UNAVAILABLE (INVESTIGATING, correctly unresolved) |
| darken_x0.2_5s | yes | 0.6 | BRIGHTNESS_LOW | 0 | IMAGE_BRIGHTNESS_DEGRADED (RESOLVED) |
| darken_x0.6_5s | **no** | none | none | 0 | none |
| blur_k15_5s | yes | 0.6 | BLUR_SUSPECTED | 0 | IMAGE_BLUR_SUSPECTED (RESOLVED) |
| inference_fail_5s (M6) | yes | 0.133 | INFERENCE_SERVICE_DOWN | 0 | INFERENCE_SERVICE_UNAVAILABLE (RESOLVED) |
| inference_slow_1s (M6) | yes | 0.133 | INFERENCE_LATENCY_HIGH | 0 | INFERENCE_LATENCY_ELEVATED (RESOLVED) |
| resource_cpu98_10s (M6) | yes | 4.0 | RESOURCE_HIGH | 0 | RESOURCE_PRESSURE (RESOLVED) |

## Milestone 5: structured logging and SQLite persistence (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `tests/unit/test_logging.py` | ✅ | ⬜ | JSON fields, URL-credential and secret-key redaction, ring buffer, transition logs tagged with incident id |
| `tests/unit/test_storage.py` | ✅ | ⬜ | round-trip, re-save updates (no duplicates), run-scoped IDs, filters, report export, file persistence, error handling |
| `tests/integration/test_persistence_pipeline.py` | ✅ | ⬜ | fault -> engine -> logs -> reports -> SQLite -> query |
| Full suite `pytest -q` | ✅ | ⬜ | **83 passed** |
| `python -m scripts.demo_persist` | ✅ | ⬜ | wrote `data/incidents.db` and a markdown report, printed log excerpts |

Notes on M5:
- Log `ts` is real wall-clock time of the replay; the `at_ts` field inside the context is the simulated video timeline. They differ for simulated runs.
- Redaction is pattern-based (URL credentials and key names like password/token/api_key). It will not catch a secret pasted into free text with no recognisable pattern.
- Loaded incidents are read-only snapshots (transient engine state is not stored).
- Found while writing tests: one of my own assertions ended in `or True` and could never fail. Replaced with a real check.

## Milestone 6: detector interface, inference health, resource monitoring (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Install ultralytics + torch, download `yolo11n.pt` (5.6 MB) | ✅ | ⬜ | OK in my workspace. The PyTorch CPU index was blocked (403) by my network; the plain PyPI build (CUDA wheel, ~GBs) installed and runs on CPU. **On your laptop prefer the CPU wheel: `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`** |
| `tests/unit/test_inference_health.py` | ✅ | ⬜ | quiet scene is not a fault, down/recovered, isolated failures ignored, error text redacted, latency persistence + hysteresis |
| `tests/unit/test_resources.py` | ✅ | ⬜ | persistence, hysteresis, memory vs CPU, real psutil sampler |
| `tests/fault_injection/test_inference_scenarios.py` | ✅ | ⬜ | 3 new faults: 1 resolved incident each, 0 false alarms, no confusion with stream/image incidents |
| `tests/integration/test_yolo_real.py` (REAL model) | ✅ | ⬜ | finds `person` in `data/bus.jpg`; missing model raises `DetectorError`; black frame gives 0 detections and is not a failure |
| Full suite `pytest -q` | ✅ | ⬜ | **116 passed** |

Measured on my workspace, real YOLO11n, CPU, 1080x810 image, `imgsz=640`, 25 calls (a measurement, **not a benchmark**): p95 94.9 ms, mean 119.2 ms.
The mean is inflated by the first call (1315 ms model warm-up). Hardware: 2 vCPU cloud container, x86_64, torch 2.14.1, ultralytics 8.4.190. Your Ryzen 5 will differ; run it yourself.

Notes on M6:
- The inference and resource faults are **simulated**: the fake detector uses virtual-time latency, and the CPU-pressure scenario feeds synthetic samples. Nothing actually burned CPU or killed a process. A real restart/crash test is still pending.
- Resource monitoring is system-wide psutil data (noisy over short windows), not per-process.
- Zero detections is deliberately **not** treated as a failure; the health monitor judges the service only.
- Reports for image incidents now state whether inference stayed healthy, and always say detection **accuracy was not evaluated**.
- The harness previously counted a late "cleared" observation as a false alarm; it now counts only unmatched triggers.
- Frigate's own stats/events are NOT used yet. Latency here is measured by this app around the call.

## Milestone 7: benchmark protocol and harness (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `docs/benchmark_protocol.md` (written before running) | ✅ | n/a | metrics, definitions, trial design, limits |
| `tests/unit/test_benchmark_stats.py` | ✅ | ⬜ | percentile, summaries, trial aggregation |
| Full suite `pytest -q` | ✅ | ⬜ | **121 passed** |
| `python -m evaluation.benchmark` | ✅ | ⬜ | took about 3 min on my 2-vCPU workspace; writes `evaluation/results/results.json` and `results.md` |

Headline results (full table in `evaluation/results/results.md`; SIMULATED faults, SYNTHETIC frames, virtual clock, N=10 per scenario):
- All 9 fault scenarios detected 10/10, each giving exactly one incident of the expected category; the 8 faults that end were resolved 10/10; 0 alarms inside fault runs.
- Detection delay medians: inference faults 0.13 s, frozen 0.53 s, quality faults 0.60 s, delivery delay 1.0 s, stall 2.05 s, CPU pressure 4.4 s.
- Fault-free: 20 runs, 800 simulated seconds, **0 false alarms**.
- Brightness sweep: factors 0.8, 0.7, 0.6 not detected; 0.5, 0.4, 0.3, 0.2 detected (10/10).
- Overhead (real timing): stream+quality monitoring 1.7 ms/frame at 640x360, 7.0 ms at 1280x720. YOLO11n on CPU: mean 81.7 ms, p95 94.6 ms (30 calls, one 1080x810 image). Monitoring is about 2% of YOLO latency at 640x360 on my machine.

What these numbers do NOT show:
- Spread between trials is tiny because time is virtual; it is not real-world jitter.
- Recovery latency (about 6 s) is `quiet_s + recovery_s` by construction, not an independent measurement.
- 0 false alarms on synthetic noise says nothing about a real camera.
- The 0.5 sweep row is detected only because 8-bit rounding makes the ratio 0.498 (I checked this); it marks the threshold boundary, not a margin. 0.5 to 0.6 was not tested.
- N=10, so p95 is about the max. No confidence intervals.
- Thresholds were chosen before the run and were not tuned or evaluated on real footage.
- Whole-process CPU/memory over a long run was not measured.

## Milestone 8: detection reliability evaluation (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `docs/detection_eval_protocol.md` (written before running) | ✅ | n/a | data, split, matching, metrics, conditions, limits |
| Download `coco128` (128 images, COCO labels) | ✅ | ⬜ | OK. COCO val2017 was **unreachable** from my network |
| `tests/unit/test_detection_metrics.py` | ✅ | ⬜ | 14 passed: IoU, matching, duplicates, wrong class, P/R/F1, bootstrap, split, label parsing |
| `tests/integration/test_detection_eval_smoke.py` (real model + data) | ✅ | ⬜ | 2 passed; skips itself if weights or dataset are absent |
| Full suite `pytest -q` | ✅ | ⬜ | **137 passed** |
| `python -m evaluation.detection_eval` | ✅ | ⬜ | about 2.5 min on my 2 vCPU workspace; writes `evaluation/results/detection.json` and `detection.md` |

Results (96 eval images, 729 ground-truth boxes, YOLO11n, conf 0.25 chosen on the 32 dev images, IoU 0.5; full table in `evaluation/results/detection.md`):

| Condition | Precision | Recall | F1 (95% CI) |
|---|---|---|---|
| clean | 0.737 | 0.497 | 0.593 (0.531-0.653) |
| darken x0.3 | 0.771 | 0.481 | 0.593 (0.531-0.656) |
| darken x0.15 | 0.764 | 0.409 | 0.533 (0.466-0.596) |
| blur k15 | 0.726 | 0.339 | 0.462 (0.399-0.523) |
| blur k31 | 0.638 | 0.155 | 0.249 (0.192-0.303) |

What this does and does not show:
- **Leakage: `coco128` is a subset of COCO train2017, which YOLO11n trained on.** Absolute numbers are optimistic and are NOT real-world accuracy. Only compare conditions with each other, and even that trend may be understated.
- Moderate darkening (x0.5, x0.3) left F1 unchanged. The x0.15 drop (0.593 to 0.533) has overlapping confidence intervals with clean, so it is suggestive, **not established**; a paired test on the same images is not built.
- Blur at k15 and k31 gave clear drops (intervals do not overlap clean's). Blur kernel size depends on image resolution; these images are about 640 px, unlike the 160x120 synthetic frames in the monitor tests, so "k15" does not mean the same thing in both places.
- Link to the project's thesis: a brightness incident (the monitor fires below 0.5 of baseline) did not coincide with worse detection until darkening was severe. This supports the report wording that darkness is a *plausible* but unproven cause. It rests on synthetic, noise-free darkening and on leaked images, so it is a hint only.
- Low overall recall is mostly small objects. In an ad-hoc check (rough, **not in the repo**) 376 of the 729 eval boxes covered under 1% of the image, with about 27% recall on them versus about 86% on large objects. I also checked that class names map correctly (person dominates both ground truth and detections).
- Synthetic degradations are not real low light (no sensor noise, different tone curves).
- Zone-entry events, video behaviour and tracking are not evaluated.

## Milestone 9: live pipeline and CLI runner (new)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `app/runner.py` MonitoringPipeline: all monitors + engine + live SQLite flush, watchdog thread | ✅ | ⬜ | built |
| `tests/unit/test_runner.py` | ✅ | ⬜ | 10 passed: clean run, darkness stored with report, stop found by watchdog, `detect_every`, failing detector, resource pressure, **storage failure does not stop monitoring** |
| `tests/integration/test_runner_e2e.py` | ✅ | ⬜ | 5 passed on real mp4 files, incl. a **real-time (about 8 s) test of the watchdog thread** and CLI error codes |
| Full suite `pytest -q` | ✅ | ⬜ | **152 passed** (170 after M10) |
| `python -m scripts.make_sample_video data/demo_40s.mp4 40 15` | ✅ | ⬜ | 600-frame synthetic video |
| `python -m app.run --source data/demo_40s.mp4 --inject darken:10:15:0.2 --inject freeze:22:27` (unpaced) | ✅ | ⬜ | both faults found and RESOLVED, 0 store errors |
| `python -m app.run --source data/demo_40s.mp4 --paced --detector yolo --detect-every 3 --inject darken:10:15:0.2 --inject interruption:22:27` | ✅ | ⬜ | see below |

Real-time run with real YOLO (one run, **synthetic video, SIMULATED faults**, my 2-vCPU workspace):
- Wall time 39.9 s for a 40 s video, so the pipeline kept up. 525 frames (75 dropped by the interruption), 175 inference calls (every 3rd frame), mean 87.0 ms, p95 104.7 ms, 0 failed.
- Incidents: IMAGE_BRIGHTNESS_DEGRADED (RESOLVED) and STREAM_UNAVAILABLE (RESOLVED, found by the watchdog **thread** during real elapsed time).

What went wrong first, and what it taught:
- My first real-time run took 99 s for a 40 s video. The first YOLO call took about 14.6 s, so the pipeline fell 14.6 s behind. The monitor correctly raised a FRAME_DELIVERY_DELAY incident, and because the pipeline was catching up (decoding without sleeping) the injected interruption produced no real-time gap and was correctly NOT reported as a stall.
- I could not reproduce the 14.6 s: measured separately, the first call took about 1.4 s. **I do not know why that run was slow**; it may be environment-specific.
- Fix: the CLI now warms the detector up before streaming (warm-up excluded from monitoring). Even 1.4 s would otherwise trip the latency monitor on the first frame.

Limits and caveats of M9:
- Incident times are on the **receive clock**. If the pipeline falls behind, they diverge from the video's own timeline (that is why the first run reported the brightness fault at about 19.7 s, not 10 s).
- In unpaced mode time is virtual; it is a fast replay, not a real-time test. Resource samples there are real machine readings taken at virtual-time intervals.
- Sources: video files only. RTSP/live cameras are not implemented. One camera per run.
- The `--inject` faults are frame-level only (`interruption, stop, freeze, delay, darken, blur`). Inference and CPU faults remain simulated in the benchmark harness, not available in the CLI.
- 15 fps, 160x120 to 640x360 synthetic video only. No real footage yet.
- The paced test takes about 8 s of real time and may be sensitive to a very busy machine (it checks 4.5 s < stall time < 6.5 s).

## Milestone 10: read-only API and web UI

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `app/api.py` FastAPI: health, runs, overview, incidents (filters), incident detail, report.md, results, config | ✅ | ⬜ | built |
| `app/web.py` + `app/web/` (HTML, CSS, JS, SVG lane timeline) | ✅ | ⬜ | built |
| `tests/integration/test_api.py` | ✅ | ⬜ | 18 passed: layer states (incident/clear/not_monitored/unknown), 404, filters and 422 validation, detail with report and baseline comparison, report export, malformed result files, legacy DB, garbage DB gives 503, missing DB refused |
| Full suite `pytest -q` | ✅ | ⬜ | **170 passed** |
| Screenshots (desktop 1280, phone 390) of a real run database, checked visually | ✅ | ⬜ | no console errors, no horizontal overflow |
| `python -m app.web --db data/incidents.db` | ✅ | ⬜ | `pip install fastapi uvicorn` first |

Limits and caveats of M10:
- Read-only: the Configuration page shows thresholds but cannot change them.
- Prediction correctness is shown as "not evaluated"; the UI never claims predictions are right.
- No image samples (the incident page says so), no authentication, polling refresh, one database.
- The data I viewed is **synthetic video with SIMULATED faults**. I have not seen it on real cameras.
- Screenshots were taken by me in the cloud workspace; the UI has not been opened in your browser.

## Milestone 11: first run on real footage

Footage: OpenCV's public `vtest.avi` (pedestrians, 768x576, 10 fps, 79.5 s), downloaded from GitHub. Not your camera. Faults are still **SIMULATED** (injected into real frames).

| Run | Claude ran | You ran | Result |
|---|---|---|---|
| Clean, no detector | ✅ | ⬜ | 795 frames, **0 observations, no incidents** (no false alarms) |
| Clean, real YOLO every 5th frame | ✅ | ⬜ | **no incidents**; 159 inferences, 0 failed, mean 64 ms, p95 81 ms |
| darken:8:13:0.2, blur:18:23:9, freeze:30:35, interruption:45:50 | ✅ | ⬜ | all 4 found and RESOLVED with **default thresholds, no tuning** |
| CLI now rejects no-op faults (blur without kernel, darken/delay without PARAM) | ✅ | ⬜ | 4 new test cases, e2e file 9 passed |

What went wrong: my first fault run used `blur:18:23` with no kernel size. That is a no-op, so blur was not injected and not reported. It was my mistake, not a detector miss, but the CLI accepted it silently. It now refuses.

Limits: one clip, one camera view, one run each. A single clean clip shows no false alarms on this clip only; it is not a false-alarm rate. Threshold tuning and a held-out evaluation still need more footage (ideally yours, including night, rain and a dirty lens). Run on the receive clock in virtual time. Full suite: 174 passed.

## Milestone 12: README, packaging, Docker files

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `README.md` (install, run, layout, troubleshooting, what is proven) | ✅ | ⬜ | written; commands match the CLI |
| `pip install -e ".[web,test]"` | ✅ | ⬜ | **was broken** (flat layout, several top-level folders); fixed in `pyproject.toml`; now installs, 174 tests pass |
| `psutil` moved into core dependencies | ✅ | ⬜ | it is imported at module level, so a base install would have failed |
| `Dockerfile`, `docker-compose.yml` | ❌ not run | ⬜ | **UNTESTED**: no Docker daemon in my workspace. Known risk: the UI exits until the monitor creates the DB (compose retries on failure). |

## Milestone 13: live source, overhead, crash recovery, retention, demo

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| `LiveSource` (`--live`, `--fps`, `--max-seconds`), reconnect loop, Ctrl-C ends cleanly | ✅ | ⬜ | built |
| `tests/integration/test_live_source.py` | ✅ | ⬜ | 6 passed: unopenable stream, unknown fps, **outage found and recovered through reconnect (real time, 3/3 repeats)**, real local HTTP MJPEG stream through OpenCV, CLI end to end, credentials not printed or stored |
| Real RTSP camera | ❌ | ⬜ | **never run.** Your camera may differ (auth, codec, fps reporting, buffering) |
| `scripts/measure_overhead.py` on a 318 s real-footage video, paced, no detector | ✅ | ⬜ | decode only: 1.5% CPU, 76 MB. Monitored: 6.7% CPU (p95 8.0%), 87 to 88 MB. So about **+5% of one core and +11 MB**, flat over 5 min; 3180 frames, 0 incidents. One run, 2 vCPU. The video is the 80 s clip looped 4 times. **No detector measured** and 5 min cannot rule out a slow leak |
| `tests/integration/test_crash_recovery.py` (real SIGKILL mid-run) | ✅ | ⬜ | DB stays readable, the already-flushed incident and report survive, the killed run stays `running` (not `finished`), the next run works |
| `delete_run`, `prune_runs`, `scripts/prune_runs.py` | ✅ | ⬜ | tests pass; never deletes a run updated in the last 5 min |
| `scripts/demo.py` | ✅ | ⬜ | 3 simulated faults found; UI part not re-screenshotted |
| Full suite | ✅ | ⬜ | **183 passed** |

Honest notes:
- Live sources: frame time is our own clock, so latency is unmeasurable there; only gaps, freezes and image faults.
- In the first live test run (14 s) an extra FRAME_DELIVERY_DELAY incident appeared once and I did not explain it; the run was also too short to finish recovery. After lengthening the run it was clean 3 of 3 times. Treat it as a possible rare race I did not find.
- Crash recovery means the data survives. A killed monitor is not restarted automatically, and no "monitor died" alert exists except the UI's stale flag.

## Milestone 14: UI redesign (home page, manual, readable type, palette)

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Home page (no sidebar): what it is, what it does not do, what it watches, what you get, how it works, honest status | ✅ | ⬜ | `#/` is now the landing page; dashboard is `#/overview` |
| Features section | ✅ | ⬜ | on Home (`#/features` jumps to it) |
| Manual page with contents, quick start, live camera, fault injection, dashboard, states, reports, commands, troubleshooting, limits | ✅ | ⬜ | `#/manual`; static, works with an empty database |
| Sidebar removed everywhere: top bar, plus tabs and run picker on dashboard pages | ✅ | ⬜ | done |
| Type size: body 15 to 18 px, tables 17, small text 16, buttons 46 px high, timeline text 15 | ✅ | ⬜ | smallest text on any page is 15 px (the Simulated tag) |
| Your palette (#596070, #757F99, #94A9BE, #B2CDDF, #C9D9E6, #EAF1F1) | ✅ | ⬜ | used for page, panels, lines, layer colours. **Two additions:** a darker shade `#262C3A` for body text (the palette's darkest colour is too light for long reading) and red `#A3262A` for an active incident |
| Screenshots, desktop and phone, no console errors, no horizontal overflow | ✅ | ⬜ | Home, Manual, Overview, Incidents, Incident checked |
| `tests/integration/test_api.py` | ✅ | ⬜ | 19 passed (new: no sidebar, site.js served) |

Notes: the timeline chart scrolls sideways on a phone so its text stays readable. I did not use the script font from your palette image because it is hard to read at small sizes; headings use the system font. Performance and Configuration pages were restyled but I only looked at them in code, not in a screenshot.

### M14 follow-up: redesign brief applied (home page, top navigation)

Applied your UI/UX redesign brief to the existing dashboard: top bar with Home, Features, How it works, User guide, About and an "Open dashboard" button; hero with a labelled example timeline; About the project; Features as a plain two-column list (not boxed cards); How it works; Get started with commands; a separate About page with method, data, preprocessing, evaluation results and limitations; a four-column footer. Body text 17 px, hero 46 px, section headings 30 px, smallest text 15 px. Checked at desktop 1280, tablet 820, phone 390: no overflow, no console errors, nav links work. Not done from the brief: forms with input validation and upload (the dashboard only shows results; running a monitor is a command-line action), and a GitHub link (no repository exists). The hero picture is an example, labelled as such, not live data.

### M16: README and portfolio per your documentation guide

`README.md` rewritten in the guide's 16-section order (banner, badges, overview to license) with a real architecture diagram and four screenshots in `assets/`. `portfolio/PORTFOLIO.md` has the overview card and View Details page, trimmed from the README. Checked: the quoted clean-run output was reproduced. **Needs you:** your repository URL, your name and GitHub link, a licence, and the "My Contribution" paragraph (I cannot say what you personally did). The "tests passing" badge is a fixed label I wrote, not a live check.

### Clean-install check (done by me)

Unpacked the delivered archive into an empty folder, new virtualenv, `pip install -e ".[web,test]"` (this pulled newer libraries than I built with: OpenCV 5.1.0.95, NumPy 2.5.5, FastAPI 0.165.0). `pytest -q`: **179 passed, 2 skipped, 90 s**. `python -m scripts.demo --no-ui`: 3 simulated incidents, all resolved. Dashboard served; API health, overview, results and home page all answered. The 2 skips are the YOLO and detector-evaluation test files, which need the optional model. **Still not done on your computer.**

## Milestone 17: image samples, YOLO overhead, CI file, demo video

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Image samples: each incident saves a reference frame (30th frame) and the last frame received, shrunk to at most 640 px JPEG; shown on the incident page; `--no-samples` turns it off; deleted with the run | ✅ | ⬜ | 7 new tests (encoding, storage, retention, pipeline capture, API, jpeg served). A test checks the saved image of a darkening incident is really darker than the reference |
| Privacy | n/a | n/a | frames from a real camera can show people; they stay in the database until the run is deleted or pruned |
| Full suite | ✅ | ⬜ | **191 passed** (186 on a base install without YOLO) |
| 5-minute real-time run with YOLO11n every 3rd frame | ✅ | ⬜ | CPU 37.6% of one core vs 1.7% decode only (+36%); RSS 809 MB vs 776 MB (+33 MB), flat 809.0 to 809.2 MB; 3180 frames. Files: `evaluation/results/overhead_yolo.json`, `overhead_no_detector.json` |
| **Unexplained:** that run opened one FRAME_DELIVERY_DELAY incident on clean footage | ✅ | ⬜ | an 80 s repeat (265 detector calls, mean 94 ms, p95 113 ms) had no incident. Cause not found; the script now records incident details for next time. Counts as a possible false alarm under load |
| `.github/workflows/tests.yml` (Python 3.10 and 3.12) | ❌ not run | ⬜ | written, YAML parses, **never executed on GitHub**; the tests badge is still a fixed label |
| Demo video (scripted walkthrough of the real UI, 54 s, 1280x760) | ✅ | ⬜ | `demo.mp4`; shows the simulated demo run, not a real camera |

## Honest reading of these results

- One run per scenario on a synthetic source: a smoke result, **not a benchmark**. No repeated trials, no confidence intervals, no CPU/memory numbers.
- `darken_x0.6` is **not detected by design**: brightness stays at 60% of baseline, above the 50% enter threshold. Thresholds were picked by me, not tuned against data. Choosing and evaluating them properly is still pending.
- The 1 s interruption is detected only when frames resume (delay equals outage length) because it is shorter than the 2 s stall timeout. It is labelled FRAME_DELIVERY_DELAY, not STREAM_UNAVAILABLE.
- Detection delay for quality faults includes the 10-frame persistence window (about 0.6 s at 15 fps). Incident `end_ts` is when the clear was confirmed, so it runs about 0.6 s after the real fault end.
- Blur uses brightness-normalised Laplacian variance so darkness is not read as blur; this was a design fix found by reasoning, and it depends on scene texture.
- The baseline is the first 30 frames and assumes they are healthy. It does not adapt to day/night.
- The watchdog runs on a virtual clock; a real deployment needs a timer thread (not built).
- Frozen detection relies on byte-identical frames (limits documented in `stream_health.py`).
- Reports say nothing about detection accuracy; they only state whether the inference service looked healthy (when run with inference monitoring).
- A bug found while running: the incident start time was the confirmation time, not the onset. Fixed (66 tests pass after the fix).

## Milestone 3D: interactive 3D pipeline view

- Built: Three.js 0.187 (latest on npm at the time) + esbuild 0.28 bundle at `app/web/vendor/pipeline3d.js` (offline, no CDN). Home hero and Overview "Pipeline view": drag to rotate, hover/focus for a caption, click to open the matching page, labels are real HTML text, incident layers glow red from live status.
- Honest notes: the moving dots show direction of flow, not data volume. The hero is an example, not live data. Needs WebGL; otherwise a static picture is shown. Respects reduced-motion. Replaced deprecated `THREE.Clock`.
- Verified by me: Playwright in headless Chromium with software WebGL (canvas, 8 labels, hover, click, refresh, cleanup on leaving, no console errors, no horizontal scroll on a phone width). New API test serves the bundle. Full suite: 192 passed.
- Not verified: real GPU, real phones, other browsers. 🧑 ⬜ Please open Home and Overview on your PC and tell me if it feels right.

## Not run / not verified

- ⬜ Anything on **your** laptop (see "You ran" columns).
- ⬜ `VideoFileSource` (real file reader, paced mode): used only by the probe script, no unit tests.
- ⬜ Behaviour on real camera footage: everything above used synthetic frames.

## Pending (not built or not proven)

Done since the earlier list: SQLite and logging (M5), YOLO wrapper and monitors (M6), benchmark on synthetic data (M7), leaky detector evaluation (M8), live pipeline and CLI (M9), API and UI (M10), a real-footage run (M11), README, packaging and untested Docker files (M12), live/RTSP source code, overhead, crash test, retention and demo (M13), UI redesign (M14), documentation folder (M15).

Still open:
1. ⏳ Real RTSP camera test, and threshold tuning on your own footage (day, night, dirty lens). Needs you.
2. ⏳ Held-out detector evaluation (COCO val2017 or your labelled frames) and a paired bootstrap.
3. ⏳ Docker files: written, never run.
4. ⏳ Frigate / go2rtc / MQTT integration (read pinned docs first).
5. ⏳ Image samples as evidence; editable settings; dashboard login; alerts.
6. ⏳ Fault types: duplicate/delayed events, real inference-process restart, real CPU pressure.
7. ⏳ Longer overhead test (hours, with detector) for leaks.
8. ⏳ Demo video; screenshots of Performance and Configuration pages.
9. ⏳ A licence (none chosen) and contributor names.

## Your action items

1. Run the environment check on your laptop and paste the output.
2. Run `pytest -q`, `python -m scripts.run_fault_scenarios`, `python -m scripts.demo_report` and `python -m scripts.demo_persist` there. The YOLO tests skip themselves until you add `models/yolo11n.pt` and `data/bus.jpg`.
3. Try the runner on your laptop: `python -m scripts.make_sample_video data/demo_40s.mp4 40 15`, then `python -m app.run --source data/demo_40s.mp4 --inject darken:10:15:0.2`. If you have any real video, run it with no `--inject` and tell me what incidents appear.
3b. Run `python -m evaluation.benchmark` on your laptop (about 3 minutes) and compare with mine. The overhead table will differ.
4. Replace ⬜ with 🧑 only for what you actually ran.
5. For a non-leaky evaluation, either download COCO val2017 yourself (I could not from my network) or give me footage and I will set up an annotation protocol. I used `coco128` meanwhile.
6. Run `python -m evaluation.detection_eval` on your laptop after downloading `coco128` (steps in `docs/detection_eval_protocol.md` and the smoke test header).
