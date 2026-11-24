<p align="center">
  <img src="assets/banner.png" alt="When the Camera Lies" width="100%">
</p>

<h1 align="center">When the Camera Lies</h1>
<p align="center">Finds, explains and verifies failures in camera-based AI systems.</p>
<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img src="https://img.shields.io/badge/tests-191-brightgreen">
  <img src="https://img.shields.io/badge/status-working%20prototype-orange">
  <img src="https://img.shields.io/badge/license-not%20chosen%20yet-lightgrey">
</p>

## 1. Overview
A reliability and diagnostic layer that sits around a camera-based AI pipeline. It watches the stream, the image, the detector service and the machine, groups problems into incidents, and writes an evidence-based report for each. It checks that a problem is really gone before closing it.

## 2. Problem Statement
Camera AI fails quietly: video freezes, images go dark or blurry, the detector crashes or slows down. Dashboards can look green while the AI sees nothing useful, so teams lose hours guessing which part broke.

## 3. Proposed Solution
Keep three questions apart: is the infrastructure working, is the input suitable, are the predictions correct. Measure the first two, turn symptoms into incidents with fixed rules, and say plainly what is unknown. Predictions are shown as "not evaluated".

## 4. Key Features
- Four monitors: stream health, image quality, inference service, machine resources
- One incident per problem, with a checked recovery before it is marked resolved
- Rule-based reports: facts, likely cause, alternatives, missing evidence, next test
- Simulated fault injection to test the monitor itself (always labelled)
- Two image samples saved per incident as evidence (can be turned off)
- Video files and live streams (RTSP/HTTP) with reconnect; read-only web dashboard

## 5. System Architecture
![Architecture](assets/architecture.png)
*Monitors produce facts; only the incident engine decides what is an incident. The dashboard only reads the database.*

## 6. Technology Stack
| Area | Tools |
|------|-------|
| Language | Python 3.10+ (built on 3.13) |
| Vision and system | OpenCV, NumPy, psutil |
| Detector (optional) | Ultralytics YOLO11n, CPU |
| Storage and API | SQLite (WAL), FastAPI, Uvicorn |
| Dashboard | Plain HTML, CSS, JavaScript, inline SVG |
| Tests | pytest, Playwright (screenshots) |
| Data | Synthetic video, OpenCV sample video, COCO `coco128` |

## 7. How It Works
1. Read each frame from a video file or live stream.
2. Measure stream timing, image brightness and sharpness, detector calls, CPU and memory.
3. Turn measurements into time-stamped observations.
4. The incident engine confirms problems, tracks them, and verifies recovery.
5. Write a report and save everything to SQLite.
6. Show it in the read-only dashboard.

## 8. Screenshots / Demo
![Home](assets/screenshot_home.png)
*Home page.*

![Overview](assets/screenshot_overview.png)
*Overview: one box per layer. "Not monitored" is not the same as healthy.*

![Incident](assets/screenshot_incident.png)
*Incident page: timeline, report and evidence. Simulated incidents carry a tag.*

![Performance](assets/screenshot_performance.png)
*Performance: benchmark and detector results, with their warnings.*

## 9. Installation & Setup
```bash
tar xzf when-the-camera-lies.tar.gz && cd when-the-camera-lies   # or: git clone <your repo URL>
python -m venv .venv && source .venv/bin/activate                # Windows: .venv\Scripts\activate
pip install -e ".[web,test]"                                      # add ,yolo for the real detector
pytest -q                                                         # expect 186 passed, 2 skipped (191 with the yolo extra)
```

## 10. Usage
```bash
python -m scripts.demo                                            # demo + dashboard at http://127.0.0.1:8000
python -m app.run --source video.mp4 --db data/incidents.db --inject darken:10:15:0.2
python -m app.run --source rtsp://user:pass@IP/stream --live --fps 15 --max-seconds 600
python -m app.web --db data/incidents.db
```
Expected output of a clean run: `frames=795 observations=0 ... no incidents`. More commands: [User guide](documentation/08_user_guide.md).

## 11. Results & Evaluation
All results come from **simulated faults on synthetic video** unless stated. Not real-camera accuracy.

| Check | Result |
|-------|--------|
| 9 fault types, 10 trials each | 9/9 found in 10/10 trials |
| False alarms, fault-free | 0 in 800 simulated seconds |
| Detection delay | 0.13 s (inference faults) to 4.4 s (CPU pressure) |
| Real public video, 4 injected faults | 4/4 found, 0 incidents on the clean clip (one clip) |
| Cost, 5 min real time | no detector: +5% of one core, +11 MB. YOLO every 3rd frame: +36% of one core, +33 MB, memory flat |
| Detector F1, clean vs heavy blur | 0.59 vs 0.25 (**leaky** `coco128`, compare only) |

## 12. Project Structure
```
app/            the product: monitoring/, diagnostics/, runner, storage, api, web/
evaluation/     benchmark, detector evaluation, results/
scripts/        demo, overhead measurement, run cleanup, sample video
tests/          unit/, integration/, fault_injection/
docs/           design papers written before building
documentation/  15-part documentation
assets/         images used in this README
PROGRESS.md     what was run, by whom, what is pending
```

## 13. Limitations
- Not tested on a real RTSP camera; thresholds are not tuned on real footage.
- Only one public real video was used; all faults are simulated.
- The detector evaluation uses data the model was trained on.
- The dashboard is read-only and has no login. Image samples may show people (turn off with `--no-samples`).
- Docker files are written but have never been run.

## 14. Future Improvements
- Test and tune on real cameras (day, night, dirty lens)
- Held-out detector evaluation
- Alerts; editable settings; dashboard login
- Frigate, go2rtc and MQTT integration

## 15. Contributors
- Project owner (add your name and GitHub link): requirements, direction, review
- Claude (Anthropic): implementation, tests and documentation, working under the owner's direction

## 16. License
No license has been chosen yet. Choose one (for example MIT) and add a `LICENSE` file before sharing. Note that Ultralytics YOLO, an optional dependency, is AGPL-3.0.

---
Full documentation: [`documentation/`](documentation/README.md). Honest run log: [`PROGRESS.md`](PROGRESS.md).
