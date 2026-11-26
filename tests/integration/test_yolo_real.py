"""Integration test against the REAL YOLO model.

Prerequisites (otherwise skipped): `pip install ultralytics`, weights at
models/yolo11n.pt, and a street image at data/bus.jpg (contains people and a bus).
"""
import os

import cv2
import pytest

pytest.importorskip("ultralytics")
MODEL, IMAGE = "models/yolo11n.pt", "data/bus.jpg"
pytestmark = pytest.mark.skipif(not (os.path.exists(MODEL) and os.path.exists(IMAGE)),
                                reason="needs models/yolo11n.pt and data/bus.jpg")

from app.monitoring.detector import DetectorError, YoloDetector  # noqa: E402
from app.monitoring.inference_health import InferenceMonitor  # noqa: E402
from app.monitoring.source import Frame  # noqa: E402


def test_yolo_finds_people_in_known_image_and_monitor_records_latency():
    det = YoloDetector(MODEL)
    img = cv2.imread(IMAGE)
    mon = InferenceMonitor()
    out = [mon.run(det, Frame(i, i / 5, i / 5, img)) for i in range(3)]
    labels = {d.label for d in out[-1]}
    assert "person" in labels
    s = mon.stats()
    assert s["calls_ok"] == 3 and s["mean_latency_s"] > 0 and mon.observations == []


def test_missing_model_raises_detector_error():
    with pytest.raises(DetectorError):
        YoloDetector("models/does_not_exist.pt")


def test_black_frame_gives_no_detections_and_is_not_a_failure():
    import numpy as np
    det = YoloDetector(MODEL)
    mon = InferenceMonitor()
    assert mon.run(det, Frame(0, 0, 0, np.zeros((360, 640, 3), dtype=np.uint8))) == []
    assert mon.n_fail == 0
