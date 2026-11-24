# 08. User guide

## 1. Try the demo
```bash
python -m scripts.demo
```
Open http://127.0.0.1:8000. Expect three resolved **Simulated** incidents: image brightness degraded, possible frozen stream, stream unavailable.

## 2. Monitor a video file
```bash
python -m app.run --source video.mp4 --db data/incidents.db
```
Output example (real run on a public video, no faults):
```
frames=795 observations=0 store_errors=0 wall=2.8s (video 79.5s)
  no incidents
```
Options: `--no-samples` (do not save images), `--paced` real-time playback, `--detector yolo --detect-every 3`, `--name cam0`.

## 3. Monitor a live camera
```bash
python -m app.run --source rtsp://user:pass@IP/stream --live --fps 15 --max-seconds 600
```
Ctrl-C stops cleanly. Not yet tested on a real camera.

## 4. Inject simulated faults
Format `KIND:START:END[:VALUE]` in seconds.
```bash
python -m app.run --source video.mp4 --inject darken:10:15:0.2 --inject blur:18:23:9 \
    --inject freeze:30:35 --inject interruption:45:50
```
| Kind | Value |
|---|---|
| interruption, freeze, stop | none (`stop` can use `inf` as end) |
| delay | seconds, e.g. 1.0 |
| darken | factor, e.g. 0.2 |
| blur | odd size, e.g. 9 |

## 5. Open the dashboard
```bash
python -m app.web --db data/incidents.db          # http://127.0.0.1:8000
```
Options: `--port`, `--host` (use `0.0.0.0` only on a trusted network, there is no login), `--results`.

| Page | Use it to |
|---|---|
| Home | About the project, features, how it works, get started |
| User guide | Read instructions inside the app |
| About | Method, data, evaluation results and limitations |
| Overview | See each layer now: active incident, no active incident, not monitored, unknown; predictions "not evaluated" |
| Incidents | See a timeline per layer; filter by type, severity, state, time |
| Incident detail | Read the report, timeline, baseline comparison, recovery evidence, log lines; export Markdown |
| Performance | See benchmark and detector results with their warnings |
| Configuration | See thresholds (read-only) |

## 6. API (read-only)
| Endpoint | Returns |
|---|---|
| `GET /api/health` | status and run count |
| `GET /api/runs` | all runs |
| `GET /api/overview?run_id=` | layer states and recent incidents |
| `GET /api/incidents?category=&severity=&state=&simulated=&start_after=&start_before=` | filtered list |
| `GET /api/incidents/{run}/{id}` | one incident with report |
| `GET /api/incidents/{run}/{id}/report.md` | Markdown report |
| `GET /api/results`, `GET /api/config` | evaluation results, thresholds |

## 7. Clean up old runs
```bash
python -m scripts.prune_runs --db data/incidents.db --keep 20
```

## 8. Measure overhead and run the benchmark
```bash
python -m scripts.measure_overhead any_long_video.mp4      # runs in real time, twice the video length
python -m evaluation.benchmark         # about 3 minutes
python -m evaluation.detection_eval    # needs coco128 and the YOLO model
```
