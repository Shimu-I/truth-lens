# 02. Features and functions

## Monitors (what it watches)
| Layer | Problems detected |
|---|---|
| Stream | Missing or late frames (gap), stalled stream, frozen video (identical frames), high delivery delay, resolution change |
| Image | Too dark, blurry (compared with the start of the run) |
| Inference | Detector call failures (service down), slow detector calls |
| Resources | High CPU, high memory |

Zero detections is **not** treated as a failure. Prediction correctness is **not measured**.

## Incident engine
- One incident per (source, problem type), with 4 states: Detected, Investigating, Recovering, Resolved.
- Waits before confirming a problem (avoids flicker) and before closing it (checks real recovery).
- A frame gap right after an outage is counted as part of the outage.
- Eight incident types: stream unavailable, possible frozen stream, frame delivery delay, image brightness degraded, image blur suspected, inference service unavailable, inference latency elevated, resource pressure.

## Reports
Every incident gets a report with five parts: facts, leading hypothesis, alternatives, missing evidence, next test. Export as Markdown.

## Fault injection (testing the monitor)
Simulated faults: interruption, stop, freeze, delay, darken, blur, inference failure, inference slowness, CPU pressure. Anything simulated is tagged **Simulated** everywhere.

## Inputs
| Input | Supported |
|---|---|
| Video files (via OpenCV: mp4, avi and other common formats) | Yes, fast replay or real-time |
| Live stream (RTSP/HTTP URL or camera index) | Yes, with reconnect. **Not tested on a real RTSP camera** |
| Detector | YOLO11n through Ultralytics (optional); a fake detector for tests |
| Frigate / MQTT / go2rtc | Not built |

## Interfaces
- **Command line:** `python -m app.run` (monitor), `python -m app.web` (dashboard), helper scripts.
- **Web dashboard (read-only):** a home page (about, features, how it works, get started), a User guide, an About page with technical details, and the dashboard pages: Overview, Incidents (timeline + filters), Incident detail, Performance, Configuration. Top navigation, no sidebar.
- **HTTP API (read-only, JSON):** health, runs, overview, incidents, incident detail, report export, results, config.

## Other capabilities
- Structured JSON logs with passwords hidden; log lines saved with each incident.
- SQLite storage that survives a crash (tested with a real kill).
- Image samples: each incident saves a reference image and the last frame received (shrunk JPEGs, shown on the incident page).
- Run cleanup: keep the newest N runs (also deletes their images).
- Benchmark and detector-evaluation tools with written protocols.
