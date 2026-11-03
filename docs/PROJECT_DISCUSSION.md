# When the Camera Lies: Project Discussion

Status of this document: written 2026-11-03, after Milestone 8. Facts about what is built come from
`PROGRESS.md`. Nothing here has been validated on a real camera or on your laptop yet; that is stated
where it matters.

---

## 1. The business question

> **At any moment, can we trust what our camera-based AI is telling us, and if we can't, how quickly
> can we find out why and prove it is fixed?**

A camera-based AI system (people counting, intrusion alerts, safety-zone detection, stock monitoring)
fails in a particularly expensive way: **it fails silently.** The dashboard is green, the process is
running, and no alerts fire, yet:

- the stream froze ten minutes ago and the "empty scene" is a stale picture;
- the lens is dirty or the lights went out, so the model is looking at mush;
- the detector is running 10 times slower and events arrive too late to act on;
- the detector crashed and nothing is being analysed.

The absence of an alert is then mistaken for the absence of an event. That is the real business risk:
**false assurance.**

### Who has this problem, and what decision does the tool support

| Person | Decision the tool helps with |
|---|---|
| Operations / facility owner | "Can I rely on the system tonight, or do I need a human on watch?" |
| Maintenance / IT | "Which camera needs a visit, and is it a cable, a lens, or a software problem?" |
| CV / ML engineer | "Did the model get worse, or is the input the problem? What do I test next?" |
| Compliance / management | "Show me evidence the system was working during that incident window." |

### What it is not claiming

- It does **not** prove that detections are correct. Operational health and prediction correctness are
  kept separate on purpose (see the three questions below).
- It does **not** find the root cause with certainty. Each report gives a leading hypothesis,
  alternatives, what evidence is missing, and the next test to run.
- A quiet scene (no detections) is **not** treated as a failure.

### The three questions the system keeps apart

1. **Is the infrastructure working?** Frames arriving, detector responding.
2. **Is the input suitable?** Not frozen, not dark, not blurred.
3. **Are the predictions correct?** Only answerable against independent ground truth.

A healthy stream does not guarantee good images, good images do not guarantee correct predictions,
and no detections does not mean failure. Most monitoring tools answer only the first question.

### How value would be measured (you fill in the inputs)

I have no cost data for any business and will not invent any. The framework is:

- **Detection delay:** how long a failure goes unnoticed today vs with the monitor (measured).
- **Silent-failure exposure:** hours per month a camera is "up" but unusable (measure in a pilot).
- **Troubleshooting time:** minutes from "something's wrong" to "know which layer failed" (measure with and without reports).
- **False-alarm cost:** alerts per week that waste someone's time (measured on real footage, not yet).

Value only exists if the first three go down without the fourth going up. That is a pilot question,
not something this repository can claim today.

---

## 2. Is this new?

Parts of it exist already. Frigate has camera and detector statistics and an FFmpeg watchdog.
Prometheus/Grafana handle metrics, Uptime Kuma handles availability, and commercial video-quality
tools exist. I have **not** done a formal product or literature review, so no novelty claim is made.

The defensible contribution is the **combination**, engineered and measured:

- evidence-structured diagnosis (facts / hypothesis / alternatives / missing evidence / next test);
- recovery **verified against criteria**, not "service restarted";
- a **fault-injection harness** that measures detection delay and false alarms, since most monitors
  never test themselves;
- separation of health, input suitability, and prediction correctness.

---

## 3. Where the project is now

### Built and tested in my cloud workspace (137 tests passing; not yet run by you)

| Area | What exists |
|---|---|
| Stream health | Frame gaps, stalls, latency, frozen-frame heuristic, resolution change, watchdog |
| Image quality | Brightness and blur monitors with warm-up baseline, persistence, hysteresis |
| Inference health | Detector interface, YOLO11n adapter, failure and latency monitoring |
| Resources | CPU/memory sampling and pressure detection (system-wide) |
| Incident engine | Dedup, lifecycle (detected / investigating / recovering / resolved), recovery verification |
| Reports | Rule-based, five sections, different content per incident type, simulated faults labelled |
| Storage and logs | SQLite with filters and report export, structured JSON logs with secret redaction |
| Fault injection | Interruption, stop, freeze, delay, darken, blur, inference fail/slow, CPU pressure |
| Benchmark | Written protocol, 10 trials per fault, false-alarm run, threshold sweep, overhead timing |
| Detector evaluation | Written protocol, IoU matching, P/R/F1, bootstrap intervals, dark/blur conditions |

### What the evidence says so far (with its limits)

- All 9 simulated fault types were detected 10/10, each as one incident, with 0 false alarms on 800
  simulated seconds. **This is synthetic video with a virtual clock.** It shows the logic works as
  designed, not that it works on a real camera.
- Monitoring costs about 1.7 ms per frame at 640x360 against about 82 ms for YOLO11n on my 2-vCPU
  workspace (about 2%). Your laptop will differ.
- On a leaky dataset (the model trained on those images), heavy blur reduced F1 from 0.59 to 0.25,
  while moderate darkening changed nothing. That is a hint that **a brightness alert does not
  automatically mean worse detection**, which is exactly why reports hedge. It is not yet a finding.

### Not built

Web interface and API, live video loop, real-footage tuning, RTSP, Frigate/MQTT integration, Docker
Compose, held-out detector evaluation, zone-entry events, README, troubleshooting guide, demo.

---

## 4. How far can we go

| Stage | Description | Realistic here? | What it needs |
|---|---|---|---|
| **A. Portfolio project** | Everything in your brief, finished and honest | **Yes, the target** | UI, live loop, real footage, README, demo |
| **B. Single-site pilot** | One real camera (or a few) on a real network, run for weeks | **Yes, if you have a camera or footage source** | RTSP input, real thresholds, held-out evaluation, a place to run it |
| **C. Small deployable product** | Several cameras, alert routing, config UI, packaging | Partly | Notifications, auth, robustness, upgrade path, support story |
| **D. Beyond** | Adaptive baselines (day/night), drift detection, learned anomaly detection, fleet view | Research-grade | Real data in volume. Only worth it if simple rules are shown to fail |

Recommendation: finish **A**, then do a short **B** on any real camera you can get (even a phone
streaming over RTSP). A real-footage run is the single biggest credibility upgrade, because every number
today is synthetic.

### Hard limits (so nobody over-promises)

- Cannot guarantee detection correctness; needs labelled data to measure.
- Cannot identify root cause with certainty; reports are hypotheses.
- Brightness/blur thresholds are untuned and the baseline assumes the first 30 frames are healthy; real
  scenes with day/night or auto-exposure need adaptive baselines.
- Frozen detection relies on sensor noise being present in normal video; a camera that re-encodes a stuck
  frame with fresh noise would evade it.
- One CPU laptop is the target. Multiple high-resolution streams are not assumed.
- No facial recognition or identity tracking; out of scope by design.

---

## 5. Feature list and status

| # | Feature (from the brief) | Status |
|---|---|---|
| 1 | Camera stream health monitor | Built; file/synthetic only, no RTSP |
| 2 | Image quality analysis | Built; synthetic only, thresholds untuned |
| 3 | AI inference health monitor | Built; Frigate metrics not used yet |
| 4 | Incident detection engine | Built |
| 5 | Evidence-based diagnostic reports | Built (rule-based) |
| 6 | Incident history and investigation | Storage and filters built; no UI, no image samples yet |
| 7 | Fault injection | 9 of the brief's 10 scenarios built; duplicate events not built; some are simulated, not real crashes |
| 8 | Detection reliability evaluation | Built on a leaky dataset; held-out run pending |
| 9 | Performance benchmarking | Built and run on synthetic data; not on your laptop |
| 10 | Logging and troubleshooting | Logging built; troubleshooting guide pending |
| 11 | Docker and deployment | Not started |
| UI | 5-section interface | Not started; spec not written |

---

## 6. Proposed direction (next steps)

1. **UI/UX spec, then API and interface** (overview, incident timeline, investigation, performance, config).
   Gives you something visual to check and demo.
2. **Live loop**: one process that reads a video, runs detector and monitors together, writes incidents to SQLite.
3. **Real footage run**: record or source a clip, tune thresholds on a dev part, evaluate on a held-out part,
   report real false-alarm behaviour.
4. **Held-out detector evaluation** (COCO val2017 or your own labelled clips) to remove the leakage caveat.
5. **RTSP input**, then **Docker Compose**, then **Frigate/MQTT** (only after checking the pinned versions' real
   interfaces; I will not assume an arbitrary detector service can replace Frigate's detector).
6. **README, troubleshooting guide, screenshots, short demo video.**

---

## 7. Risks

| Risk | Why it matters | Mitigation |
|---|---|---|
| Everything validated on synthetic data | Real cameras behave differently | Real-footage run is the top priority |
| Nothing run on your laptop yet | "Works in the cloud" is not "works for you" | You run the tests and benchmark; log tracks it |
| Dataset leakage in detector evaluation | Optimistic numbers | Held-out set; leakage warnings already in the report |
| Over-claiming | Hurts credibility in an interview | Every report and README section states limits |
| Scope creep | Eleven features can become eleven shallow ones | Scope sentence below; defer integrations |

**Scope sentence:** *A Python tool that watches a video-analytics pipeline, detects a defined set of
injected and natural failures, explains them with structured evidence, and verifies recovery, with
measured detection delay and false-alarm rate.*

---

## 8. Decisions needed from you

1. Do you have access to a real camera, or should I treat a phone stream or recorded clips as the "real" source?
2. For a held-out detector evaluation: download COCO val2017 yourself, or provide your own footage?
3. UI first, or live loop and real footage first?
4. Is Frigate integration important for your goal (portfolio claim), or is the standalone tool enough?

---

## 9. How to talk about it in an interview

- Lead with the business question: **silent failure and false assurance**, not "I built a dashboard".
- Show the three-question separation and why zero detections is not a fault.
- Show the benchmark protocol written **before** the results, and the leakage caveat you caught yourself.
- Be specific about limits: synthetic data, untuned thresholds, hypotheses not diagnoses.
- Have one concrete story: the brightness sweep where 0.5 looked "detected" only because 8-bit rounding put the
  ratio at 0.498, which is a boundary and not a margin.
