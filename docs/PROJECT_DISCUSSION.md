# When the Camera Lies: project discussion

Status as of 2026-11-04 (through Milestone 8). Companion to `PROGRESS.md`, which is the
detailed log of what has and has not been run.

---

## 1. The business question

> **At any moment, can we trust what our camera-based AI is telling us, and when we can't,
> how quickly do we find out, why, and whether it is fixed?**

A deployed vision system fails quietly. A camera can stay "online" while its image is dark,
blurred or frozen. A detector can be running but slow, or crashed. And "no detections"
looks identical whether the scene is empty or the system is blind. Ordinary monitoring
answers *"is the service up?"*. The business needs the answer to *"is the system actually seeing
and judging reliably?"*

### Decisions this should support

| Who | Decision | What they need from the system |
|---|---|---|
| Operator / on-call engineer | Is this alarm real? Where do I look first? | An incident with evidence, ranked hypotheses, and a next test |
| Team lead | Can this camera's output be trusted for automation right now, or do we fall back to manual checks? | A health verdict split into infrastructure, input quality and prediction correctness |
| Maintainer | Did the fix work? | Recovery verified against explicit criteria, not "the service restarted" |
| Reviewer / auditor | What happened last Tuesday? | A stored, reproducible incident history |

### The three sub-questions the design keeps separate

1. **Is the infrastructure working?** Frames arriving, detector responding.
2. **Is the input suitable?** Not too dark, blurred or frozen.
3. **Are the predictions correct?** Needs independent ground truth; a healthy system can still be wrong.

Treating these as one number ("health score") is the mistake the project is built to avoid.

### What we claim and don't claim

- **Value hypotheses (not yet tested on a real deployment):** shorter time to notice silent failures,
  shorter time to diagnose them, fewer cases of false confidence from "no detections", an audit trail.
- **Evidence so far:** only simulated. No real-camera pilot, no user study, no cost data.
  We do not claim savings, uptime improvements or fewer incidents.
- It does not eliminate failures or find every root cause. Diagnoses are hypotheses with
  stated alternatives and missing evidence.

---

## 2. What the project is

A Python diagnostic layer around a camera-plus-detector pipeline. It:

1. Watches stream, image-quality, inference and resource signals and emits timestamped **observations**.
2. Groups observations into **incidents** with a lifecycle (detected, investigating, recovering, resolved)
   and de-duplicates a continuing failure.
3. Produces a rule-based **diagnostic report**: observed facts, leading hypothesis, alternatives,
   missing evidence, next recommended test.
4. **Verifies recovery** (condition cleared and stayed clear for a window).
5. Stores everything in SQLite with structured logs and supports filtering.
6. Tests itself with a **fault-injection harness** and reports detection delay and false-alarm rate.

It is **not** a new object detector, an NVR, a replacement for Frigate, or a general dashboard.
No face recognition, no identity tracking, no LLM-written diagnoses, no Kubernetes.

---

## 3. Where the project stands

| Area | State |
|---|---|
| Stream health (gaps, stalls, frozen, latency, resolution) | Built, tested on synthetic frames |
| Image quality (brightness, blur, hysteresis, persistence) | Built, tested on synthetic frames |
| Inference health (latency, availability) + resource monitor | Built; real YOLO11n tested on CPU; faults simulated |
| Incident engine + lifecycle + recovery verification | Built, unit and fault-injection tested |
| Evidence-based reports (5 sections) | Built for 8 incident categories |
| SQLite + structured logging with redaction | Built, tested |
| Fault injection + benchmark | Built; run once, **synthetic only** |
| Detection evaluation | Built; run on a **leaky** dataset (see below) |
| Web UI, API | **Not started** |
| Frigate / go2rtc / MQTT / RTSP / Docker | **Not started** |
| Real-footage validation, threshold tuning | **Not done** |
| README, screenshots, demo video | **Not done** |

137 automated tests pass in my cloud workspace. **None of it has been run on your laptop yet.**

### What has been measured (all with caveats)

- Simulated faults were detected 10/10 per scenario, one correct incident each; delays from 0.13 s
  (inference faults) to about 4.4 s (CPU pressure). Time is virtual, so spread is not real jitter.
- 0 false alarms in 800 simulated seconds on synthetic noise. This says nothing about a real camera.
- Monitoring cost about 1.7 ms/frame at 640x360 versus about 82 ms for YOLO11n on CPU, on my 2-vCPU
  workspace. Your laptop will differ.
- Detector F1 was unchanged under moderate darkening but fell clearly under strong blur. The dataset
  overlaps the model's training data, so absolute numbers are optimistic.

Full numbers and caveats: `evaluation/results/results.md`, `evaluation/results/detection.md`.

---

## 4. Direction

The honest order of work is **make the claims true on real data first, then add surface area.**

| Phase | Goal | Main work | Done when |
|---|---|---|---|
| A. Make the core real | Move from synthetic to real evidence | Live loop running detector and all monitors over a real video; your own footage; held-out evaluation; tune thresholds on dev footage, report on separate footage; drift-tolerant baseline | Monitors run end to end on real video; false-alarm rate measured on at least several hours of real footage; thresholds justified |
| B. Make it usable | Investigation workflow | UI/UX spec first, then FastAPI plus a small UI: overview, incident timeline, investigation page, performance page, config | A fault triggered live appears in the UI with evidence and recovery state |
| C. Make it deployable | Reproducible setup and integrations | Docker Compose; RTSP source; Frigate/MQTT adapter after reading the pinned version's real schemas | `docker compose up` works on a clean machine; integration tests with their prerequisites documented |
| D. Make it presentable | Portfolio package | README, architecture diagram, screenshots, short demo, troubleshooting guide, limitations | A stranger can reproduce a failure and read the report |

Phases B and C are independent once A is stable; B gives the most visible progress per hour.

### Open decisions for you

1. **Footage:** can you record or obtain a few hours of real video (a phone on a desk or window is
   enough)? This unlocks Phase A and is the single biggest credibility upgrade.
2. **Held-out evaluation:** download COCO val2017 yourself, or label your own frames?
3. **Next step:** UI first (visible) or live video loop first (more rigorous)?
4. **Frigate:** is it a requirement or optional? It adds real complexity (version-pinned schemas, a
   supported-detector constraint) and the project is complete without it.

---

## 5. How far can this go?

| Level | What it means | Realistic here? |
|---|---|---|
| **Portfolio-grade** | Working end to end on real footage, measured honestly, documented limits, clean repo, demo | **Yes.** This is the target. Phases A to D |
| **Pilot-grade** | Runs against one real camera for weeks, with real false-alarm and miss data, alerting, retention, auth | Possible as an extension; needs a real camera, time, and alert delivery. Not started |
| **Production-grade** | Multi-camera, high availability, security review, support, SLAs | **Not claimed.** Out of scope for one student on one laptop |

Hardware reality: the target is one prerecorded video, then one live stream, on a CPU laptop (Ryzen 5,
16 GB, no GPU). Multiple high-resolution streams are not assumed; the limit will be measured, not guessed.

### Natural extensions (only after the core is evaluated)

- Drift-aware baselines (day/night) and simple statistical anomaly detection, **if** the fixed-threshold
  baseline shows concrete limits.
- Alert delivery (email, webhook, MQTT) with deduplication.
- Per-process resource data; real crash/restart tests.
- Obstruction detection beyond brightness and blur (honestly labelled as partial).
- Zone-entry event evaluation with an explicit annotation protocol.
- Raspberry Pi guide, documented as expectations unless actually tested.

---

## 6. How this differs from existing tools

I have **not done a formal product or literature review**, so there is no novelty claim.

Existing tools already cover parts of the space: Frigate has detector and camera stats and a stream
watchdog; Prometheus and Grafana cover metrics and alerting; Uptime Kuma covers availability;
commercial video-quality and VMS products exist.

The defensible contribution is the **combination** and the engineering discipline:

- Evidence-structured diagnosis (facts, hypothesis, alternatives, missing evidence, next test).
- Explicit separation of infrastructure, input suitability and prediction correctness.
- Recovery verified by criteria.
- A fault-injection harness that measures the monitor itself (detection delay, false alarms) instead of assuming it works.

A real novelty claim would need a literature and product comparison first.

---

## 7. How we will know it works

| Question | Measure | Status |
|---|---|---|
| Does it detect real failures? | Recall and detection delay per fault, repeated trials, on real footage | Synthetic only |
| Does it cry wolf? | False alarms per hour of real fault-free footage | Synthetic only (0 in 800 s) |
| Does it explain correctly? | Reports match known injected causes; reviewer check | Rule coverage tested, no human review |
| Is recovery really verified? | Resolved only after a clean window; re-trigger returns to investigating | Unit tested |
| What does it cost? | ms/frame, CPU, memory, versus detector | Partial; long-run CPU/memory not measured |
| Does the detector degrade under bad input? | Precision/recall/F1 by condition on labelled data | Done on leaky data |

---

## 8. Risks and known weaknesses

- **Synthetic-to-real gap.** Most results come from synthetic frames and virtual time. This is the biggest risk.
- **Baseline assumption.** Quality baselines come from the first 30 frames and assume a healthy start; no day/night adaptation.
- **Untuned thresholds.** Chosen by reasoning, not evaluated on real data (the brightness sweep only confirms the threshold is applied).
- **Frozen-stream heuristic** relies on sensor noise; heavy denoising or re-encoding can defeat it.
- **Clock limits.** Latency uses receive time against the frame's own time; on real cameras those clocks may be unsynchronised.
- **Evaluation leakage.** The detector was pretrained on the images used for evaluation.
- **Integration risk.** Frigate's detector interface and event schemas are version-specific and must be read from the pinned version's docs before any code is written.
- **Not verified on your hardware.**

---

## 9. How to explain it in an interview

- *Problem:* silent failures in vision pipelines; "online" is not "seeing".
- *Idea:* split health into infrastructure, input quality and prediction correctness; never merge them.
- *Engineering:* observations versus incidents; persistence plus hysteresis to avoid flapping; one incident per
  continuing failure; recovery verified by a clean window; reports that state what is not known.
- *Evidence:* a fault-injection harness with a written protocol, repeated trials, and honest caveats.
- *Limits you can state unprompted:* synthetic data, leaked evaluation set, untuned thresholds, virtual time.
  Naming these yourself is the strongest signal of rigour.
