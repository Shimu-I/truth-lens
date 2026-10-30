# Benchmark protocol

Written **before** running the benchmark. If the protocol changes after results
exist, the change is recorded in the "Amendments" section at the bottom.

## Questions

1. Does the monitoring detect each injected fault, how quickly, and does it verify recovery?
2. How often does it raise a false alarm on fault-free input?
3. What does monitoring cost per frame, compared with the detector?
4. Where does a threshold stop detecting (sensitivity)?

## What is real and what is simulated

| Part | Real or simulated |
|---|---|
| Frames | **Synthetic** (generated textured scene + sensor noise), not camera footage |
| Faults | **Injected** by `app/monitoring/faults.py` |
| Time | Virtual clock (frame time), except overhead timing |
| Inference-fault latency | Virtual time via a fake detector |
| CPU-pressure fault | Synthetic samples fed to the resource monitor |
| Overhead timing (Q3) | **Real** wall-clock (`time.perf_counter`) on this machine |
| YOLO latency (Q3) | **Real** model on CPU |

Consequence: Q1/Q2/Q4 results describe the monitoring *logic* on synthetic input.
They do not predict performance on real cameras. Real false-alarm behaviour needs
real footage (pending).

## Definitions

- **Fault window**: `[start, end)` on the source timeline.
- **Detected**: at least one expected observation kind (table in `app/harness.py`)
  with `start <= ts <= end + 2 s`.
- **Detection delay**: first expected observation's `ts` minus fault `start`.
  Includes persistence windows, so it is *end-to-end detection latency*, not CPU time.
- **False alarm**: a trigger observation outside every fault window (+2 s grace) and not
  matched to a fault. Clear observations are not alarms.
- **Recovery latency**: incident `resolved_ts` minus fault `end`. Only defined when the
  fault ends and the incident reaches RESOLVED. `stop` never ends, so it is excluded.
- **Correct incident**: exactly one incident, of the expected category, in the run
  (checks deduplication and classification, not only detection).
- **Recall** = detected faults / injected faults, per scenario.
- **False-alarm rate** = false alarms / simulated hours of fault-free video.

## Trial design

- Each fault scenario: **N = 10 trials**. Trial *i* uses source seed `100 + i` and fault
  start `8 + 0.7 * i` s (so the fault lands at different positions relative to frame and
  sampling boundaries). Fault duration fixed per scenario. Run length 40 s at 15 fps, 160x120.
- Fault-free: **20 runs x 40 s = 800 s** of synthetic video, seeds `500..519`.
- Threshold sweep: brightness factor in {0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2}, 10 trials each.
  The enter threshold is 0.5 of baseline, so detection is expected to switch on
  somewhere around a factor of 0.5; the sweep checks that.
- Statistics: report counts and median / p95 / max of delays. With N = 10 a p95 is
  nearly the max, so it is labelled as such. No confidence-interval claims beyond
  the reported counts.
- Fixed settings: default configs of every monitor (no tuning on the benchmark data).

## Overhead measurement (Q3)

- Frame sizes 640x360 and 1280x720, 300 frames each (synthetic scenes).
- Time `StreamHealthMonitor.update`, `QualityMonitor.update` and both, per frame, with
  `time.perf_counter`. Report mean and p95 in milliseconds after 20 warm-up frames.
- YOLO11n, CPU, `imgsz=640`, on `data/bus.jpg`: 30 calls after 3 warm-up calls; mean and
  p95. Skipped if weights are absent.
- Overhead ratio = (stream + quality mean) / YOLO mean.
- Report hardware, Python, library versions. Only one process on one machine, so
  results are a measurement of this environment, not a general claim.
- Not measured: whole-process CPU% and memory over a long run, thread contention,
  disk I/O from SQLite.

## Out of scope / known gaps

- No ground-truth comparison of detector output (needs a labelled set).
- No RTSP/network effects. No multi-camera load.
- Frozen-stream detection assumes sensor noise exists in normal video.

## Amendments

(none yet)
