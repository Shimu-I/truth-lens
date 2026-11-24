# 04. System architecture

## Diagram
```
 Frame source                      Monitors (make observations)
 +-----------------+      +-----------------------------------------+
 | Video file      |      | Stream health   gaps, stall, freeze,    |
 | Live stream     +----> |                 delay, resolution       |
 | (RTSP/HTTP)     | Frame| Image quality   dark, blur (vs baseline)|
 +--------+--------+      | Inference health failures, slow calls   |
          |               | Resources       CPU, memory (psutil)    |
   optional fault         +--------------------+--------------------+
   injection                                   | observations (facts)
          |                                    v
          |               +-----------------------------------------+
          |               | Incident engine                         |
          |               | confirm -> investigate -> recover ->    |
          |               | resolve; one incident per problem type  |
          |               +--------------------+--------------------+
          |                                    | incidents
          |                                    v
          |               +-----------------------------------------+
          |               | Report generator (rules)                |
          |               | facts, hypothesis, alternatives,        |
          |               | missing evidence, next test             |
          |               +--------------------+--------------------+
          |                                    v
          |               +-----------------------------------------+
          +-------------> | SQLite store: runs, incidents, reports, |
   (detector, optional)   | log excerpts                            |
                          +--------------------+--------------------+
                                               | read-only
                                               v
                          +-----------------------------------------+
                          | FastAPI  ->  Web dashboard (browser)    |
                          +-----------------------------------------+
```

## Modules
| Folder / file | Role |
|---|---|
| `app/monitoring/source.py` | Frame sources: `VideoFileSource`, `LiveSource`, `SyntheticSource` |
| `app/monitoring/stream_health.py` | Stream monitor |
| `app/monitoring/quality.py`, `quality_monitor.py` | Image measurements and brightness/blur monitor |
| `app/monitoring/detector.py`, `inference_health.py` | Detector wrapper and its health monitor |
| `app/monitoring/resources.py` | CPU and memory monitor |
| `app/monitoring/faults.py` | Simulated fault injection |
| `app/diagnostics/incidents.py` | Incident engine |
| `app/diagnostics/reports.py` | Rule-based reports |
| `app/runner.py`, `app/run.py` | Live pipeline and command-line tool |
| `app/storage.py` | SQLite persistence and cleanup |
| `app/evidence.py` | Shrinks and encodes image samples |
| `app/logging_setup.py` | JSON logging, password hiding, log ring buffer |
| `app/api.py`, `app/web.py`, `app/web/` | API and dashboard |
| `evaluation/` | Benchmark and detector evaluation |
| `tests/` | Unit, integration and fault-injection tests |

## Key relationships
- Monitors only produce **observations** (facts with a time). They never decide incidents.
- The engine alone decides incidents, so rules live in one place.
- The dashboard only **reads** the database. It cannot change monitor settings or data.

## Data flow in one line
frame -> monitors -> observations -> incident engine -> report -> SQLite -> API -> dashboard.

## Two clocks
`frame_ts` is the source's time. `recv_ts` is when the frame arrived. Recorded files in fast replay use a virtual clock (reproducible). Paced and live runs use real time. Live sources cannot measure delivery delay because camera clocks are not trusted.
