"""Detection matching and metrics. Pure functions, no model or image I/O.

Boxes are (x1, y1, x2, y2) in pixels. Ground truth: (class_name, box).
Detections: (class_name, confidence, box).
"""
import hashlib
import random
from dataclasses import dataclass, field
from typing import Optional, Sequence

Box = tuple[float, float, float, float]


def iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


@dataclass
class MatchResult:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    fp_examples: list = field(default_factory=list)   # (class, conf)
    fn_examples: list = field(default_factory=list)   # (class,)


def match_image(gt: Sequence[tuple[str, Box]], dets: Sequence[tuple[str, float, Box]],
                iou_thr: float = 0.5) -> MatchResult:
    """Class-aware greedy matching by descending confidence; each GT matched at most once."""
    used: set[int] = set()
    res = MatchResult()
    for cls, conf, box in sorted(dets, key=lambda d: -d[1]):
        best, best_iou = None, 0.0
        for gi, (gcls, gbox) in enumerate(gt):
            if gi in used or gcls != cls:
                continue
            v = iou(box, gbox)
            if v > best_iou:
                best, best_iou = gi, v
        if best is not None and best_iou >= iou_thr:
            used.add(best)
            res.tp += 1
        else:
            res.fp += 1
            res.fp_examples.append((cls, round(conf, 3)))
    for gi, (gcls, _) in enumerate(gt):
        if gi not in used:
            res.fn += 1
            res.fn_examples.append((gcls,))
    return res


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def micro_f1(counts: Sequence[tuple[int, int, int]]) -> Optional[float]:
    tp, fp, fn = (sum(c[i] for c in counts) for i in range(3))
    return prf(tp, fp, fn)["f1"]


def bootstrap_f1_ci(counts: Sequence[tuple[int, int, int]], n: int = 1000, seed: int = 0,
                    alpha: float = 0.05) -> Optional[tuple[float, float]]:
    """Percentile CI for micro-F1, resampling IMAGES (per-image (tp, fp, fn))."""
    if not counts:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sample = [counts[rng.randrange(len(counts))] for _ in counts]
        f = micro_f1(sample)
        vals.append(0.0 if f is None else f)
    vals.sort()
    lo = vals[int(alpha / 2 * n)]
    hi = vals[min(n - 1, int((1 - alpha / 2) * n))]
    return lo, hi


def split_name(filename: str) -> str:
    """Deterministic dev/eval split: sha1(name)[0] % 4 == 0 -> dev (about 25%)."""
    return "dev" if hashlib.sha1(filename.encode()).digest()[0] % 4 == 0 else "eval"


def parse_yolo_label(text: str, width: int, height: int, names: dict[int, str]
                     ) -> list[tuple[str, Box]]:
    """YOLO txt (class cx cy w h, normalised) -> [(class_name, xyxy pixels)]. Skips malformed lines."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        try:
            c = int(parts[0])
            cx, cy, w, h = (float(x) for x in parts[1:])
        except ValueError:
            continue
        if c not in names:
            continue
        out.append((names[c], ((cx - w / 2) * width, (cy - h / 2) * height,
                               (cx + w / 2) * width, (cy + h / 2) * height)))
    return out
