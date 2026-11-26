"""Image samples saved as evidence for an incident.

Privacy: frames from a real camera can show people. Samples are stored inside the incident
database, are removed with their run (``IncidentStore.delete_run`` / ``prune_runs``), and can be
turned off with ``--no-samples``. Each sample is shrunk to at most 640 px wide.
"""
import cv2
import numpy as np

MAX_WIDTH = 640
JPEG_QUALITY = 70


def encode_jpeg(image: np.ndarray, max_width: int = MAX_WIDTH, quality: int = JPEG_QUALITY) -> bytes:
    """Shrink (never enlarge) and encode as JPEG. Raises ValueError if the image cannot be encoded."""
    if image is None or image.ndim < 2 or image.size == 0:
        raise ValueError("empty image")
    h, w = image.shape[:2]
    if w > max_width:
        image = cv2.resize(image, (max_width, max(1, round(h * max_width / w))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return buf.tobytes()
