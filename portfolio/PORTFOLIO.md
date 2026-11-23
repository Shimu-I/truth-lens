# When the Camera Lies
`Computer Vision / Web App` `In Progress (working prototype)`

![Preview](../assets/screenshot_overview.png)

**Summary:** Camera AI fails quietly, so people lose hours guessing whether the camera, the image, the detector or the machine broke. This system watches all four, groups problems into incidents, explains each with evidence and stated uncertainty, and checks the recovery before closing it.

**Key Features**
- Four monitors: stream, image quality, inference service, machine resources
- Rule-based incident reports with alternatives and a next test
- Built-in fault injection to test the monitor (always labelled simulated)
- Read-only web dashboard for video files and live streams

**Tech Stack:** Python · OpenCV · NumPy · YOLO11n · SQLite · FastAPI · HTML/CSS/JS · pytest

**Results:** 9 of 9 simulated fault types found in 10 of 10 trials with 0 false alarms in 800 simulated seconds (synthetic video); 184 automated tests (179 run on a base install).

**Links:** [GitHub: add your repository URL] | [Live Demo: none yet] | [View Details](#view-details)

---

## View Details

### Overview
Computer-vision systems often depend on a long chain: camera, network, decoder, detector, machine. When one link degrades, the final output is wrong or empty and nobody knows why. This project adds a reliability layer around that chain. It keeps three questions separate: is the infrastructure working, is the input suitable, and are the predictions correct. It measures the first two and says "not evaluated" for the third instead of guessing. It is a working prototype, tested on synthetic video and one public clip, not yet on a real camera.

### Problem Statement
Camera AI fails quietly. Video freezes, images go dark or blurry, the detector crashes or slows down, and dashboards still look healthy. Teams then spend hours finding which part failed.

### Proposed Solution
Monitors turn measurements into time-stamped facts. A separate incident engine applies fixed rules (confirm, track, verify recovery) and a report generator explains each incident with facts, a likely cause, alternatives, missing evidence and the next test. Rules instead of a language model keep every claim traceable.

### Architecture
![Architecture](../assets/architecture.png)
*Monitors produce facts; only the incident engine decides what is an incident.*

### Screenshots
![Home](../assets/screenshot_home.png)
*Home page with an example timeline.*

![Incident](../assets/screenshot_incident.png)
*Incident page: timeline, report and evidence.*

![Performance](../assets/screenshot_performance.png)
*Benchmark and detector results, each with its warning.*

### My Contribution
*(Edit this to be true for you. Suggested wording below.)*
I defined the problem and the requirements, set the honesty rules (label simulated, synthetic and leaky results), reviewed each milestone, and ran the tests and demo on my own computer. The code, tests and documentation were written with Claude (Anthropic) under my direction. **[Add what you personally ran, changed or decided.]**

### Challenges & Learnings
- **Silent failures:** a "zero detections" result is not a failure, and a healthy camera can feed a wrong model, so the dashboard separates infrastructure, input and prediction.
- **Honest evaluation:** the detector test set turned out to be part of the model's training data, so I labelled it leaky and used it only to compare conditions.
- **Caught my own mistakes:** a fault injected without its value silently did nothing and looked like a missed detection; the command line now rejects it.

### Detailed Results
All from simulated faults on synthetic video unless stated.

| Check | Result |
|-------|--------|
| Fault detection (9 types, 10 trials) | all found; delay 0.13 s to 4.4 s |
| False alarms, fault-free | 0 in 800 simulated seconds |
| Public real video, 4 injected faults | 4 of 4 found; clean clip had 0 incidents (one clip) |
| Monitoring cost | about +5% of one core, +11 MB (5 minutes, no detector) |
| Detector F1 on leaky data | 0.59 clean, 0.53 dark, 0.46 blur, 0.25 heavy blur |

### Future Improvements
Test and tune on real cameras, add a held-out detector evaluation, save image samples as evidence, and integrate with Frigate and MQTT.
