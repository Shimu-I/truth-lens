"""Smoke test for the detection-evaluation plumbing on REAL data.

Prerequisites (otherwise skipped): models/yolo11n.pt, ultralytics, and coco128 at
data/coco128_dl/coco128 (download steps in docs/detection_eval_protocol.md).
"""
import os

import numpy as np
import pytest

pytest.importorskip("ultralytics")
MODEL, DATA = "models/yolo11n.pt", "data/coco128_dl/coco128"

from evaluation.detection_eval import degrade  # noqa: E402


def test_degrade_operations():
    img = np.full((40, 40, 3), 200, dtype=np.uint8)
    assert degrade(img, None, 0) is img
    assert degrade(img, "darken", 0.5).mean() == pytest.approx(100.0, abs=1.0)
    noisy = np.random.default_rng(0).integers(0, 256, (40, 40, 3), dtype=np.uint8)
    assert degrade(noisy, "blur", 15).std() < noisy.std() * 0.3


@pytest.mark.skipif(not (os.path.exists(MODEL) and os.path.exists(DATA)),
                    reason="needs models/yolo11n.pt and coco128 under data/")
def test_real_dataset_loads_with_disjoint_split_and_scores_a_few_images():
    from app.monitoring.detector import YoloDetector
    from evaluation.detection_eval import detect_all, load_items, score
    det = YoloDetector(MODEL, conf=0.05)
    items = load_items(DATA, det.names)
    assert len(items) == 128
    dev = {i["name"] for i in items if i["split"] == "dev"}
    ev = {i["name"] for i in items if i["split"] == "eval"}
    assert dev and ev and not dev & ev and len(dev | ev) == 128
    subset = [i for i in items if i["split"] == "eval"][:4]
    dets = detect_all(det, subset, None, 0)
    stats, per_image, _, _ = score(subset, dets, 0.25)
    assert len(per_image) == 4 and stats["tp"] + stats["fn"] == sum(len(i["gt"]) for i in subset)
