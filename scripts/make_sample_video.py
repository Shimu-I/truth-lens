"""Generate a deterministic synthetic video (moving shapes on a textured background).

Used as a reproducible stand-in when you have no real footage. NOT real camera data.
"""
import sys

import cv2
import numpy as np


def main(out: str = "data/sample.mp4", seconds: int = 10, fps: int = 15) -> int:
    w, h = 640, 360
    rng = np.random.default_rng(42)
    background = rng.integers(60, 140, size=(h, w, 3), dtype=np.uint8)
    background = cv2.GaussianBlur(background, (7, 7), 0)
    writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    if not writer.isOpened():
        print(f"ERROR: cannot write {out}", file=sys.stderr)
        return 1
    for i in range(seconds * fps):
        frame = background.copy()
        x = int((i * 8) % (w - 80))
        cv2.rectangle(frame, (x, 120), (x + 80, 240), (40, 200, 240), -1)
        cv2.circle(frame, (w - x - 40, 280), 30, (230, 80, 80), -1)
        writer.write(frame)
    writer.release()
    print(f"wrote {out}: {seconds * fps} frames at {fps} fps")
    return 0


if __name__ == "__main__":
    # usage: python -m scripts.make_sample_video [out.mp4] [seconds] [fps]
    a = sys.argv[1:]
    sys.exit(main(*(a[0:1] + [int(x) for x in a[1:3]])))
