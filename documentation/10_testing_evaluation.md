# 10. Testing and evaluation

All numbers below were produced in my cloud workspace (2 vCPU). **None have been run on your computer yet.**

## Automated tests: 191 passing
| Group | Tests | What they check |
|---|---|---|
| Unit | 123 | One part at a time: quality metrics, stream, quality, inference and resource monitors, incident engine, reports, storage (including cleanup), logging, faults, runner, benchmark maths, detection metrics |
| Fault injection | 24 | Stream, inference and end-to-end incident scenarios with simulated faults |
| Integration | 44 | API (20), live source (6), runner on real video files (9, incl. command line), crash recovery (1), persistence pipeline (3), real YOLO model (3), detection-eval smoke (2) |

Notable tests: a **storage failure does not stop monitoring**; a **killed process leaves a readable database**; the **watchdog thread finds a stall in real time**; **passwords never appear in output or storage**.

## Fault benchmark (synthetic frames, simulated faults, virtual clock)
10 trials per fault, 15 fps, 40 s runs, thresholds set before running.

| Fault | Detected | Detection delay (median) | Recovery check (median) |
|---|---|---|---|
| 5 s interruption | 10/10 | 2.05 s | 6.0 s |
| Stream stops | 10/10 | 2.05 s | never ends |
| 5 s freeze | 10/10 | 0.53 s | 6.0 s |
| 1 s delay for 5 s | 10/10 | 1.0 s | 6.0 s |
| Darken to 0.2 | 10/10 | 0.60 s | 6.6 s |
| Blur kernel 15 | 10/10 | 0.60 s | 6.6 s |
| Inference failure | 10/10 | 0.13 s | 6.0 s |
| Inference slow | 10/10 | 0.13 s | 6.1 s |
| CPU 98% for 10 s | 10/10 | 4.4 s | 10.4 s |

False alarms: 0 in 20 fault-free runs (800 simulated seconds).
Brightness sensitivity: not detected at 0.8, 0.7, 0.6 of normal; detected at 0.5 and below (threshold is 0.5; values between 0.5 and 0.6 untested).

**How to read this:** recovery time follows the configured rules by design, so it shows the engine obeys them, not an independent measurement. Zero false alarms on synthetic noise says little about a real camera.

## Real footage (one public video, faults simulated)
OpenCV `vtest.avi`, 80 s. Clean run: 0 incidents. Clean run with real YOLO: 0 incidents, 159 detector calls, 0 failed. With four injected faults: all four found and resolved with default thresholds. One clip is not a false-alarm rate.

## Overhead
- Per frame (synthetic, after warm-up): both monitors about 1.7 ms at 640x360 and 7.0 ms at 1280x720. YOLO11n on CPU: about 82 ms per call.
- 5-minute real-time run, no detector: about +5% of one core and +11 MB over decoding alone; memory flat (76 to 88 MB).
- 5-minute real-time run with YOLO11n every 3rd frame: 37.6% of one core against 1.7% for plain decoding (about +36%); memory 809 MB against 776 MB (about +33 MB) and flat over the run (809.0 to 809.2 MB). Detector calls averaged 94 ms (p95 113 ms) in an 80-second repeat. One "delivery delay" incident opened on the clean footage in the 5-minute run and was not reproduced (see Limitations). Five minutes cannot rule out a slow leak.

## Detector reliability under degradation (coco128, LEAKY)
The detector was trained on these images, so scores are optimistic. Compare rows with each other only. 96 evaluation images, 729 boxes.

| Condition | Precision | Recall | F1 |
|---|---|---|---|
| Clean | 0.74 | 0.50 | 0.59 |
| Darken x0.3 | 0.77 | 0.48 | 0.59 |
| Darken x0.15 | 0.76 | 0.41 | 0.53 |
| Blur k15 | 0.73 | 0.34 | 0.46 |
| Blur k31 | 0.64 | 0.16 | 0.25 |

Meaning: blur hurts detection sooner than darkening, which supports watching sharpness. Confidence intervals are in `evaluation/results/detection.md`. Degradations are synthetic, not real low light.

## Validation method
- Protocols (`docs/benchmark_protocol.md`, `docs/detection_eval_protocol.md`) were written before running.
- Thresholds were not tuned on the evaluation data.
- Every result file says what is simulated, synthetic or leaked.
