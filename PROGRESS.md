# When the Camera Lies: Progress Log

Last updated: 2026-10-27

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

---

## Milestone 1: quality metrics and video probe

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Environment check (Python, git, cores, RAM) | ✅ | ⬜ | Workspace only; **please run it on your laptop and record it** |
| venv + `pip install` | ✅ | ⬜ | OK |
| `pytest` on `tests/unit/test_quality.py` | ✅ | ⬜ | 3 passed |
| `python -m scripts.make_sample_video` | ✅ | ⬜ | 150 frames, 15 fps, synthetic |
| `python -m scripts.probe_video data/sample.mp4` | ✅ | ⬜ | 150 frames, brightness ≈ 101.6 |

Note: run the scripts with `python -m scripts.xxx` from the project root.
`python scripts/xxx.py` fails with `ModuleNotFoundError: No module named 'app'`
(found and fixed during this run; the earlier instructions I gave you had the wrong command).

## Milestone 2: stream health, fault injection, scenario harness

| Item | Claude ran | You ran | Result |
|---|---|---|---|
| Full suite `pytest -q` | ✅ | ⬜ | 30 passed |
| `tests/unit/test_stream_health.py` | ✅ | ⬜ | gap, latency, frozen, stall, resolution, config validation |
| `tests/unit/test_faults.py` | ✅ | ⬜ | interruption, stop, freeze, delay, darken, invalid specs |
| `tests/fault_injection/test_stream_scenarios.py` | ✅ | ⬜ | all 5 fault scenarios detected, 0 false alarms |
| `python -m scripts.run_fault_scenarios` | ✅ | ⬜ | see table below |

### Scenario results (SIMULATED faults, synthetic source, virtual clock, 15 fps, 40 s)

| Scenario | Detected | Delay (s) | Observation | False alarms |
|---|---|---|---|---|
| baseline_no_fault | n/a | n/a | none | 0 |
| short_interruption_1s | yes | 1.0 | FRAME_GAP | 0 |
| long_interruption_5s | yes | 2.0 | STREAM_STALLED | 0 |
| frozen_5s | yes | 0.533 | FROZEN_FRAMES | 0 |
| delay_1s_for_5s | yes | 1.0 | FRAME_GAP | 0 |
| stream_stops | yes | 2.0 | STREAM_STALLED | 0 |

Honest reading of these numbers:

- Each fault was run **once**; this is a smoke result, not a benchmark. No repeated trials, no confidence intervals.
- The 1 s interruption is detected only when frames resume (delay equals the outage length),
  because it is shorter than the 2 s stall timeout. That is a design trade-off, not a bug.
- The watchdog runs on a virtual clock in the harness. A real deployment needs a timer thread (not built).
- The synthetic source has simulated sensor noise; real cameras may behave differently.
- Frozen detection relies on byte-identical frames. See the limits in `stream_health.py`.

## Not run / not verified

- ⬜ Anything on **your** laptop (see "You ran" columns).
- ⬜ `VideoFileSource` (real file reader, paced mode) is written but only exercised through the probe script, not by unit tests.
- ⬜ `darken` and `blur` faults exist in the injector, but nothing detects them yet (needs the quality monitor wired to the incident engine).

## Pending (not built)

1. ⏳ Quality-degradation observations with threshold, persistence window and hysteresis (brightness, blur)
2. ⏳ Incident engine and lifecycle (DETECTED, INVESTIGATING, RECOVERING, RESOLVED), dedup
3. ⏳ Recovery verification criteria
4. ⏳ SQLite persistence
5. ⏳ Evidence-based diagnostic reports (facts, hypothesis, alternatives, missing evidence, next test)
6. ⏳ Structured logging
7. ⏳ YOLO detector wrapper plus inference health (latency, availability) and resource monitoring
8. ⏳ Detection evaluation with an independently labelled set (precision, recall, F1)
9. ⏳ Benchmark protocol and measurements (repeated trials, CPU, memory, overhead)
10. ⏳ FastAPI backend and the 5-section UI (UI/UX spec comes first)
11. ⏳ Docker Compose, then Frigate / go2rtc / MQTT / RTSP (needs version-pinned docs check first)
12. ⏳ Troubleshooting guide, README, screenshots, demo video

## Your action items

1. Run the environment check on your laptop and paste the output.
2. Run `pytest -q` and `python -m scripts.run_fault_scenarios` there.
3. Tick the "You ran" column (replace ⬜ with 🧑) only for what you actually ran.
