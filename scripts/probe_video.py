"""Read a video and print per-frame timing + quality. Prototype only."""
import sys
import time

import cv2

from app.monitoring.quality import compute_quality


def main(path: str) -> int:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        print(f"ERROR: cannot open {path}", file=sys.stderr)
        return 1
    nominal_fps = cap.get(cv2.CAP_PROP_FPS)
    print(f"nominal_fps={nominal_fps:.2f} "
          f"size={int(cap.get(3))}x{int(cap.get(4))} "
          f"frames={int(cap.get(cv2.CAP_PROP_FRAME_COUNT))}")

    last = time.monotonic()
    n = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        now = time.monotonic()
        q = compute_quality(frame)
        if n % 30 == 0:
            print(f"#{n:5d} dt={(now - last)*1000:7.2f}ms "
                  f"bright={q.mean_brightness:6.1f} "
                  f"contrast={q.contrast:5.1f} lapvar={q.laplacian_var:8.1f}")
        last = now
        n += 1
    cap.release()
    print(f"processed {n} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/sample.mp4"))
