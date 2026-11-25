# 03. Technology stack

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.10+ (built on 3.13) | Standard for computer vision; fast to write and test |
| Video and images | OpenCV (`opencv-python-headless`) | Reads files and network streams; image maths; no GUI dependency |
| Numbers | NumPy | Fast array maths for frames |
| System stats | psutil | Cross-platform CPU and memory readings |
| Detector (optional) | Ultralytics YOLO11n (CPU) | Small, popular, runs without a GPU |
| Storage | SQLite (WAL mode) | No server to install; one file; readable while another process writes |
| API | FastAPI + Uvicorn | Small, typed, easy to test |
| Interactive 3D view | Three.js 0.187 (MIT), bundled with esbuild 0.28 into one local file | Latest Three.js; no CDN, works offline. Falls back to a flat picture if WebGL is missing. Rebuild with `scripts/build_3d.sh` (Node needed only for that) |
| Web UI | Plain HTML, CSS and JavaScript, inline SVG chart | No build step; works offline; easy to read and change |
| Tests | pytest, FastAPI TestClient | Simple and standard |
| Screenshots (dev only) | Playwright | Checks the UI visually, headless |
| Packaging | `pyproject.toml` (setuptools), optional extras `web`, `yolo`, `test` | Standard install with `pip` |
| Containers | Dockerfile + docker-compose | **Written but never run** |
| Logs | Python `logging` with a custom JSON formatter | No extra dependency |

## Why not heavier tools?
- No database server, message broker or JavaScript framework: the project's goal is trustworthy diagnosis, not infrastructure. Fewer parts means fewer things to break.
- Reports use **rules, not a language model**, so each statement can be traced to measured evidence.

## Environment used for the recorded results
Python 3.13.17, OpenCV 5.0.0, NumPy 2.5.4, PyTorch 2.14.1, Ultralytics 8.4.190, FastAPI 0.162.0, Uvicorn 0.54.0, a 2-vCPU cloud machine.
