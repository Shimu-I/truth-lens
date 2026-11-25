# 09. Reproducibility guide

How to rebuild and re-check everything from a clean machine. Times and CPU numbers will differ on your computer. Detection results on synthetic input should match.

## 1. Get the code and install
```bash
tar xzf when-the-camera-lies.tar.gz && cd when-the-camera-lies
python -m venv .venv && source .venv/bin/activate
pip install -e ".[web,test]"
```

## 2. Run the tests
```bash
pytest -q
```
Expect 187 passed and 2 skipped on a clean install (all 192 with the YOLO extra, model and sample image). Several tests run in real time (up to about 18 s each) and one kills a process on purpose (about 14 s). A very busy machine can make the real-time tests fail on timing. Tests that need the YOLO model or `data/bus.jpg` skip themselves if those files are missing.

## 3. Reproduce the fault benchmark (synthetic, simulated)
```bash
python -m evaluation.benchmark
```
Writes `evaluation/results/results.md` and `results.json` (about 3 minutes). Expected: every fault found in 10 of 10 trials, 0 false alarms in 20 fault-free runs. Delay numbers are repeatable because time is virtual. The "monitoring overhead" table is real timing and **will differ**.

## 4. Reproduce the real-footage check
```bash
mkdir -p data/real
curl -L -o data/real/vtest.avi https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/vtest.avi
python -m app.run --source data/real/vtest.avi --db data/real/clean.db
python -m app.run --source data/real/vtest.avi --db data/real/faults.db \
    --inject darken:8:13:0.2 --inject blur:18:23:9 --inject freeze:30:35 --inject interruption:45:50
```
Expected: no incidents on the clean run; four resolved incidents on the second (brightness, blur, frozen stream, stream unavailable).

## 5. Reproduce the overhead measurement
Make a longer video by repeating the clip 4 times, then measure:
```bash
python - <<'PY'
import cv2
cap = cv2.VideoCapture("data/real/vtest.avi"); fr = []
while True:
    ok, f = cap.read()
    if not ok: break
    fr.append(f)
w = cv2.VideoWriter("data/real/vtest_x4.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (768, 576))
for _ in range(4):
    for f in fr: w.write(f)
w.release()
PY
python -m scripts.measure_overhead data/real/vtest_x4.mp4
```
Takes about 11 minutes (two real-time passes of 318 s). My result: about +5% of one core and +11 MB over plain decoding, on a 2-vCPU machine.

## 6. Reproduce the detector evaluation
Download `coco128` and `models/yolo11n.pt` (steps in `docs/detection_eval_protocol.md`), then:
```bash
python -m evaluation.detection_eval
```
This dataset is **leaky** (the model was trained on it). Use it to compare conditions, not as accuracy.

## 7. See the results
```bash
python -m scripts.demo
```

## Fixed inputs and randomness
- Synthetic video uses a fixed random seed (7).
- The development/evaluation split uses a hash of file names, not random choice.
- Benchmark trials use virtual time.
- Real-time tests depend on machine speed.

## Versions I used
Python 3.13.17, OpenCV 5.0.0, NumPy 2.5.4, PyTorch 2.14.1, Ultralytics 8.4.190, FastAPI 0.162.0, pytest 9.1.1.
