# When the Camera Lies: Progress Log

Last updated: 2026-10-27 (through Milestone 6)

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

## Not run / not verified

- ⬜ Anything on **your** laptop (see "You ran" columns).
- ⬜ `VideoFileSource` (real file reader, paced mode): used only by the probe script, no unit tests.
- ⬜ Behaviour on real camera footage: everything above used synthetic frames.

## Pending (not built)

1. ✅ (done in M5) SQLite persistence, run-scoped unique IDs, structured logging, log excerpts
2. ⏳ Logging of monitor-level events (stream/quality observations) and handling of malformed input; file/console log setup for a long-running app
3. ⏳ Real-footage run through `VideoFileSource` + threshold selection and evaluation method
4. ✅ (done in M6) YOLO wrapper, inference health, resource monitoring. Still pending: wiring the detector into a live loop over a real video, and per-process resource data
5. ⏳ Detection evaluation with an independently labelled set (precision, recall, F1)
6. ⏳ Benchmark protocol and measurements (repeated trials, false-alarm rate over a defined duration, overhead)
7. ⏳ Image samples saved as evidence; retention policy
8. ⏳ FastAPI backend and the 5-section UI (UI/UX spec first)
9. ⏳ Remaining fault types: duplicate/delayed events, a real inference-process restart, real (not synthetic) CPU/memory pressure
10. ⏳ Docker Compose, then Frigate / go2rtc / MQTT / RTSP (version-pinned docs check first)
11. ⏳ Troubleshooting guide, README, screenshots, demo video

## Your action items

1. Run the environment check on your laptop and paste the output.
2. Run `pytest -q`, `python -m scripts.run_fault_scenarios`, `python -m scripts.demo_report` and `python -m scripts.demo_persist` there. The YOLO tests skip themselves until you add `models/yolo11n.pt` and `data/bus.jpg`.
3. Replace ⬜ with 🧑 only for what you actually ran.
