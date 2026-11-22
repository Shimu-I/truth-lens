# 06. Implementation details

## Image quality
- **Brightness:** mean pixel value of the grey image.
- **Sharpness:** variance of the Laplacian (edges). Divided by brightness squared, so a plain darkening is not mistaken for blur.
- **Baseline:** the median of the first 30 frames. This assumes the camera is healthy at the start. If it is not, the baseline is wrong.
- **Persistence and hysteresis:** a degradation must last 10 frames to count. Entering uses one threshold (brightness below 0.5 of baseline, sharpness below 0.3) and leaving uses a looser one (0.75 and 0.6) so the state does not flicker.

## Stream health
- **Gap:** time between frames above `3 / fps`.
- **Stall:** no frame for 2 s (checked by the watchdog).
- **Frozen:** 10 byte-identical consecutive frames. A real camera has sensor noise, so identical bytes are strong evidence. Some cameras or encoders may repeat frames legitimately.
- **Delay:** arrival time minus source time above 0.5 s.

## Inference health
- Service is "down" after 3 failed calls in a row; "slow" after 3 calls above 0.5 s; recovered when below 0.7 of the threshold.
- A call that returns zero objects is a success.

## Resources
CPU or memory above 90% for 5 samples; recovered below 75% (CPU) or 80% (memory). CPU is system-wide and noisy over short windows.

## Incident engine
- Observations are facts; incidents are decisions. Keeping them separate makes the rules testable.
- Incident start time is the **onset** of the problem, not the confirmation time.
- Default timings: confirm 2 s, quiet 1 s, recovery 5 s.
- A late "cleared" for an old problem is not counted as a new problem.

## Reports
Rules per incident type produce: facts, a leading hypothesis, alternatives, missing evidence and a next test. Wording is cautious ("most likely", "cannot rule out"). If the inference layer was not monitored, the report says so instead of blaming it or clearing it.

## Fault injection
A generator wraps the frame source and changes frames or timestamps. Inference faults wrap the detector. A **virtual clock** makes the benchmark repeatable.

## Storage
- Keys are `(run_id, incident_id)` because incident numbers restart every run.
- WAL mode lets the dashboard read while the monitor writes.
- One lock serialises writes from the main and watchdog threads.
- Every SQLite error becomes one `StoreError` type.

## Logging
JSON lines with timestamp, level, event and fields. Passwords in URLs and keys named like secrets are replaced by `***`. A ring buffer keeps recent lines so each incident stores the lines around it.

## Design decisions
| Decision | Reason |
|---|---|
| Rules, not a language model | Every claim must trace to evidence |
| Separate three questions | A healthy camera can still feed a wrong model |
| Write the benchmark protocol before running it | Avoid tuning to the result |
| Read-only dashboard | Safer; no login needed on a trusted network |
| Label simulated and synthetic everywhere | Avoid false confidence |
| Large readable text and a calm palette | Easy to read for long periods |

## Detector evaluation method
`coco128` split into 32 development and 96 evaluation images (by hash of file name). The confidence threshold is chosen on the development images only. Matching is class-aware with IoU 0.5. Confidence intervals use a bootstrap over images.
