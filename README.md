# When the Camera Lies

A reliability and diagnostic layer around a camera-based AI pipeline. It watches the stream, the image, the
inference step and the machine; groups symptoms into incidents; writes an evidence-based report for each
(facts, leading hypothesis, alternatives, missing evidence, next test); and checks that recovery is real.

It answers three separate questions: is the infrastructure working, is the input suitable, are the
predictions correct. **It only monitors the first two.** Prediction correctness is shown as "not evaluated".

## What is and is not proven

- Tested: 174 automated tests (unit, integration, fault injection) in a cloud workspace.
- Real footage: one public clip (OpenCV `vtest.avi`), faults **simulated** by injection into real frames.
- Live source: tested against a fake capture and a local HTTP MJPEG server, **not a real RTSP camera**.
  Credentials in URLs are hidden in output and storage. Latency cannot be measured on live sources.
- Overhead (one 5-minute run, 2 vCPU workspace, no detector): about +5% of one core and +11 MB over decoding alone.
- Not done: your own cameras, Frigate/MQTT, Docker (files exist but are untested), threshold tuning on
  varied footage.
- `PROGRESS.md` is the source of truth for what was run, by whom, and what is pending.

Full documentation (15 short files) is in `documentation/`.

## Project map

```
when-the-camera-lies/
  README.md            quick start (this file)
  PROGRESS.md          what was run, by whom, what is pending (the honest log)
  pyproject.toml       install and dependencies (extras: web, yolo, test)
  Dockerfile, docker-compose.yml   container files (written, never run)
  app/                 the product
    monitoring/          sources, stream/quality/inference/resource monitors, faults, detector
    diagnostics/         incident engine and rule-based reports
    runner.py, run.py    live pipeline and command line (python -m app.run)
    storage.py           SQLite: runs, incidents, reports, cleanup
    logging_setup.py     JSON logs, password hiding
    api.py, web.py       read-only API and server (python -m app.web)
    web/                 dashboard: index.html, app.css, app.js (app pages), site.js (home, manual)
  evaluation/          benchmark and detector evaluation, plus results/ (generated)
  scripts/             demo, overhead measurement, run cleanup, sample video, probes
  tests/               unit/, integration/, fault_injection/ (184 tests)
  docs/                working specs: benchmark and detection protocols, UI spec, project discussion
  documentation/       the 15-part user and developer documentation (start at its README)
  data/, models/       local only, not in git: videos, databases, YOLO weights
```

`docs/` holds the design papers written *before* building. `documentation/` explains the finished system.

## Install

    python -m venv .venv && . .venv/bin/activate
    pip install -e ".[web,test]"        # add ,yolo for the real detector
    pytest -q

## Run

    # monitor a video file, injecting simulated faults (unpaced = fast virtual-time replay)
    python -m app.run --source data/real/vtest.avi --db data/incidents.db \
        --inject darken:8:13:0.2 --inject blur:18:23:9 --inject freeze:30:35 --inject interruption:45:50

    # real-time playback with the watchdog thread and a real detector
    python -m app.run --source V.mp4 --paced --detector yolo --detect-every 3

    # live stream (RTSP/HTTP URL or camera index): real time, reconnects, Ctrl-C to stop
    python -m app.run --source rtsp://user:pass@192.168.1.10/stream --live --fps 15 --max-seconds 600

    # one-command demo (synthetic video, simulated faults), opens the UI
    python -m scripts.demo

    # keep the newest 20 runs, delete the rest
    python -m scripts.prune_runs --db data/incidents.db --keep 20

    # read-only UI and API
    python -m app.web --db data/incidents.db        # http://127.0.0.1:8000

Fault format: `KIND:START:END[:PARAM]`; kinds `interruption, stop, freeze, delay, darken, blur`.
`darken` needs a factor (0.2), `delay` seconds, `blur` an odd kernel size (9). Use `inf` as END.

## Layout

- `app/monitoring/`: stream, quality, inference and resource monitors, detector wrapper, fault injection
- `app/diagnostics/`: incident engine (DETECTED, INVESTIGATING, RECOVERING, RESOLVED) and reports
- `app/runner.py`, `app/run.py`: live pipeline and CLI; `app/api.py`, `app/web.py`, `app/web/`: UI
- `evaluation/`: fault-injection benchmark and detector evaluation, with protocols in `docs/`

## Troubleshooting

- **`python -m scripts.x` fails with a module error:** run from the project root, with `-m`.
- **UI says it cannot find the database:** run the monitor first; the UI refuses to start without one.
- **UI shows "stale":** the run is marked running but has written nothing for 30 s; the monitor may have died.
- **`--inject` rejected:** blur/darken/delay need a PARAM (a fault without one would silently do nothing).
- **First YOLO call is slow:** the CLI warms the detector up first and excludes it from monitoring.
- **Incident times look off in a paced run:** times are on the receive clock; if the pipeline falls behind
  the video, they drift from the video's own timeline.
- **No login on the UI:** keep it on `127.0.0.1` or a trusted network.
