"""Detection reliability evaluation. Follows docs/detection_eval_protocol.md.

Usage: python -m evaluation.detection_eval [--data data/coco128_dl/coco128] [--out evaluation/results]
Real model, real images, SYNTHETIC degradations. coco128 overlaps the model's training
data, so absolute numbers are optimistic: read the relative change between conditions.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

from app.monitoring.detector import YoloDetector
from evaluation.detection_metrics import (bootstrap_f1_ci, match_image, micro_f1,
                                          parse_yolo_label, prf, split_name)

CONF_CANDIDATES = [0.1, 0.25, 0.5]
RUN_CONF = 0.05
CONDITIONS = [("clean", None, 0), ("darken_x0.5", "darken", 0.5), ("darken_x0.3", "darken", 0.3),
              ("darken_x0.15", "darken", 0.15), ("blur_k5", "blur", 5), ("blur_k15", "blur", 15),
              ("blur_k31", "blur", 31)]


def degrade(img: np.ndarray, kind, param) -> np.ndarray:
    if kind == "darken":
        return (img.astype(np.float64) * param).astype(np.uint8)
    if kind == "blur":
        k = int(param) | 1
        return cv2.GaussianBlur(img, (k, k), 0)
    return img


def load_items(root: str, names: dict[int, str]) -> list[dict]:
    img_dir, lbl_dir = os.path.join(root, "images", "train2017"), os.path.join(root, "labels", "train2017")
    items = []
    for fn in sorted(os.listdir(img_dir)):
        if not fn.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        img = cv2.imread(os.path.join(img_dir, fn))
        if img is None:
            print(f"WARNING: unreadable image skipped: {fn}", file=sys.stderr)
            continue
        h, w = img.shape[:2]
        lp = os.path.join(lbl_dir, os.path.splitext(fn)[0] + ".txt")
        text = open(lp).read() if os.path.exists(lp) else ""
        items.append({"name": fn, "img": img, "gt": parse_yolo_label(text, w, h, names),
                      "split": split_name(fn)})
    return items


def detect_all(det: YoloDetector, items: list[dict], kind, param) -> dict[str, list]:
    out = {}
    for it in items:
        dets = det.detect(degrade(it["img"], kind, param))
        out[it["name"]] = [(d.label, d.confidence, d.box) for d in dets]
    return out


def score(items, dets_by_name, conf: float, only: str | None = None):
    per_image, fp_ex, fn_ex = [], [], []
    for it in items:
        gt = [g for g in it["gt"] if only is None or g[0] == only]
        dets = [d for d in dets_by_name[it["name"]] if d[1] >= conf and (only is None or d[0] == only)]
        m = match_image(gt, dets)
        per_image.append((m.tp, m.fp, m.fn))
        fp_ex += [(it["name"],) + e for e in m.fp_examples]
        fn_ex += [(it["name"],) + e for e in m.fn_examples]
    tp, fp, fn = (sum(c[i] for c in per_image) for i in range(3))
    return prf(tp, fp, fn), per_image, fp_ex, fn_ex


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/coco128_dl/coco128")
    ap.add_argument("--model", default="models/yolo11n.pt")
    ap.add_argument("--out", default="evaluation/results")
    a = ap.parse_args(argv)
    det = YoloDetector(a.model, conf=RUN_CONF)
    items = load_items(a.data, det.names)
    dev = [i for i in items if i["split"] == "dev"]
    ev = [i for i in items if i["split"] == "eval"]
    assert not {i["name"] for i in dev} & {i["name"] for i in ev}
    print(f"{len(items)} images: {len(dev)} dev, {len(ev)} eval; "
          f"{sum(len(i['gt']) for i in ev)} eval ground-truth boxes")

    clean_dev = detect_all(det, dev, None, 0)
    dev_f1 = {c: score(dev, clean_dev, c)[0]["f1"] or 0.0 for c in CONF_CANDIDATES}
    conf = max(CONF_CANDIDATES, key=lambda c: dev_f1[c])
    print(f"dev F1 by conf {dev_f1} -> chosen conf {conf}")

    results = {}
    for name, kind, param in CONDITIONS:
        dets = detect_all(det, ev, kind, param)
        overall, per_image, fp_ex, fn_ex = score(ev, dets, conf)
        person = score(ev, dets, conf, only="person")[0]
        ci = bootstrap_f1_ci(per_image)
        results[name] = {"overall": overall, "f1_ci95": ci, "person": person,
                         "fp_examples": fp_ex[:5], "fn_examples": fn_ex[:5]}
        print(f"{name:14} P={overall['precision']:.3f} R={overall['recall']:.3f} "
              f"F1={overall['f1']:.3f} CI=({ci[0]:.3f},{ci[1]:.3f})")

    payload = {"images_total": len(items), "dev": len(dev), "eval": len(ev),
               "eval_gt_boxes": sum(len(i["gt"]) for i in ev), "dev_f1_by_conf": dev_f1,
               "chosen_conf": conf, "iou_threshold": 0.5, "model": a.model, "results": results}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "detection.json"), "w") as fh:
        json.dump(payload, fh, indent=2)
    with open(os.path.join(a.out, "detection.md"), "w") as fh:
        fh.write(to_markdown(payload))
    print(f"wrote {a.out}/detection.json and detection.md")
    return 0


def f(v):
    return "n/a" if v is None else f"{v:.3f}"


def to_markdown(p: dict) -> str:
    L = ["# Detection reliability evaluation", "",
         "Generated by `python -m evaluation.detection_eval`. Protocol: `docs/detection_eval_protocol.md`.", "",
         "> **Leakage warning.** `coco128` is a subset of COCO train2017, which YOLO11n was pretrained on. "
         "Absolute numbers below are **optimistic and not real-world accuracy**. Compare conditions with each "
         "other; a model that has memorised these images may also degrade less than it would on unseen ones.",
         "> **Degradations are synthetic** (multiply pixels / Gaussian blur), not real low light.", "",
         f"Model `{p['model']}`, IoU >= {p['iou_threshold']}, class-aware greedy matching. "
         f"{p['images_total']} images split deterministically: {p['dev']} dev, {p['eval']} eval "
         f"({p['eval_gt_boxes']} eval ground-truth boxes). Confidence threshold chosen on dev only: "
         f"**{p['chosen_conf']}** (dev F1 by candidate: `{json.dumps({str(k): round(v, 3) for k, v in p['dev_f1_by_conf'].items()})}`). "
         "All numbers below are eval-only.", "",
         "| Condition | Precision | Recall | F1 | F1 95% CI (bootstrap over images) | TP / FP / FN | Person P / R / F1 |",
         "|---|---|---|---|---|---|---|"]
    for name, r in p["results"].items():
        o, ci, pe = r["overall"], r["f1_ci95"], r["person"]
        L.append(f"| {name} | {f(o['precision'])} | {f(o['recall'])} | {f(o['f1'])} | "
                 f"{f(ci[0])} to {f(ci[1])} | {o['tp']} / {o['fp']} / {o['fn']} | "
                 f"{f(pe['precision'])} / {f(pe['recall'])} / {f(pe['f1'])} |")
    L += ["", "## Example errors (first 5 per condition; image, class[, confidence])", ""]
    for name, r in p["results"].items():
        L.append(f"- **{name}** FP: `{r['fp_examples']}`; FN: `{r['fn_examples']}`")
    L += ["", "Not covered: zone-entry events, video/temporal behaviour, tracking, real low-light footage, "
          "other model sizes. Held-out evaluation on unseen images is pending.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
