# 11. Limitations and known issues

## What is not proven
- **No real camera test.** The live source was tested only against a fake camera and a local HTTP video server, not a real RTSP camera. Real cameras may differ in login, codec, frame rate reporting and buffering.
- **Little real footage.** One public video (80 s, one view). No night, rain, dirty lens, auto-exposure changes or compression artefacts.
- **All faults are simulated.** They are injected into frames. Real faults may look different.
- **Thresholds are not tuned** on real footage. Expect some false alarms or misses until they are.
- **Zero false alarms** was seen on synthetic noise and one clean clip. That is not a false-alarm rate for real use.
- **Detector evaluation is leaky.** The `coco128` images were in the model's training data. Degradations are synthetic. No held-out test yet.
- **Not run on your computer.** Every "run by you" box in `PROGRESS.md` is still empty.
- **Docker files were never run.**

## What it does not do
- It does not measure whether predictions are correct.
- No Frigate, MQTT or go2rtc connection.
- Image samples (2 per incident) may show people; they stay in the database until the run is deleted. Turn off with `--no-samples`.
- The dashboard is read-only, has no login and polls (Overview refreshes every 5 s).
- Settings cannot be edited in the dashboard.
- Live sources cannot measure delivery delay (camera clocks are not trusted).
- One camera per run.

## Technical constraints
- The brightness and blur baseline comes from the first 30 frames. If the camera is already bad at the start, the baseline is bad.
- Frozen-frame detection needs byte-identical frames. A camera that repeats frames with slightly different bytes would not be caught.
- CPU percent is system-wide and noisy over short windows. No per-process resource data.
- Incident times use the arrival clock. If processing falls behind real time, they drift from the video's own timeline.
- A run that ends during recovery leaves the incident "Recovering", never "Resolved".
- A killed monitor is not restarted automatically. Only the dashboard's "No update for 30 seconds" warning shows it.
- Overhead was measured once, for 5 minutes, without a detector. A slow memory leak is not ruled out.
- The 14.6 s slow first YOLO call seen once was never explained (it was not reproducible; a warm-up now hides it).
- Once, in a 5-minute real-time run with YOLO on clean footage, a "delivery delay" incident opened and resolved. A repeat 80-second run had none, and the cause was not found (the pipeline may simply have fallen behind real time on a 2-vCPU machine). The measurement script now records incident details so a repeat can be explained.
- Once, in a live-source test, an extra "delivery delay" incident appeared and was not explained. It did not return in 3 later runs.
- Fault types not built: duplicate or delayed events, a real inference-process restart, real (non-simulated) CPU pressure.
- Timeline text is readable on phones only by scrolling the chart sideways.
- The Performance and Configuration pages were restyled but not checked in a screenshot.
