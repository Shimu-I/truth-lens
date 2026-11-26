# 14. References and acknowledgements

## Datasets and sample data
- **COCO** (Common Objects in Context): Lin et al., "Microsoft COCO: Common Objects in Context", 2014. The `coco128` subset (128 training images) is distributed with Ultralytics. It is part of the data YOLO11n was trained on, so it is **not** a fair test set.
- **`vtest.avi`**: pedestrian sample video from the OpenCV repository (`samples/data`). Used only to check the monitor on real footage.

## Methods
- **Variance of the Laplacian for sharpness:** Pech-Pacheco et al., "Diatom autofocusing in brightfield microscopy: a comparative study", 2000. A common blur measure, used here with a brightness correction.
- **Bootstrap confidence intervals:** Efron, "Bootstrap methods: another look at the jackknife", 1979. Used by resampling images.
- **Detection matching:** greedy matching at IoU 0.5, as in the common COCO/PASCAL style evaluation.

## Third-party tools
- OpenCV, NumPy, psutil
- Ultralytics YOLO11
- FastAPI, Uvicorn
- SQLite (Python `sqlite3`)
- pytest, Playwright (development only)

## Mentioned but not integrated
Frigate, go2rtc, MQTT, RTSP. They appear in the plan only. Nothing here claims they work with this project.

## Acknowledgements
This project was designed and written with help from Claude (Anthropic). The project brief and direction came from the project owner.

I did not look up or verify these references online while writing this file; check titles and years before citing them in a report.
