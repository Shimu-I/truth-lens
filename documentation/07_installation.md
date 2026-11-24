# 07. Installation and setup

## Prerequisites
- Python 3.10 or newer
- pip
- About 1 GB of disk space (more with YOLO, which pulls in PyTorch)
- Optional: Docker (the Docker files are untested)

## Install
```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[web,test]"
```
Add `yolo` for the real detector: `pip install -e ".[web,test,yolo]"`.

| Extra | Adds |
|---|---|
| (core) | opencv-python-headless, numpy, psutil |
| `web` | fastapi, uvicorn |
| `yolo` | ultralytics |
| `test` | pytest, httpx |

On a computer without a GPU, install the CPU build of PyTorch first to save space (see the PyTorch website). I could not use that index from my workspace, so I installed the default build.

## Check the install
```bash
pytest -q
```
Expected on a clean install: 186 passed, 2 skipped. The real-YOLO and detector-evaluation tests skip themselves until you add the `yolo` extra, `models/yolo11n.pt` and `data/bus.jpg`; with those, all 191 run. A warning about `httpx` and `starlette` is harmless. Tests that need the YOLO model or sample image skip themselves if `models/yolo11n.pt` or `data/bus.jpg` are missing.

## Optional files (not in the archive)
- `models/yolo11n.pt` (download from Ultralytics) for real-detector tests and runs.
- `data/real/vtest.avi` (OpenCV sample video, in the OpenCV repository under `samples/data`) for a real-footage run.
- `coco128` dataset for the detector evaluation (steps in `docs/detection_eval_protocol.md`).

## Configuration
There is no config file. Thresholds are defaults in code (see the Configuration page and `app/monitoring/*.py`). Command-line options cover the rest. Nothing needs environment variables.

## Docker (untested)
```bash
docker compose up --build
```
Put `video.mp4` in `./data` first. The dashboard exits until the monitor creates the database, so compose restarts it on failure. Dashboard port is bound to `127.0.0.1` only.
