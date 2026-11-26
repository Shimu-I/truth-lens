"""LiveSource: reconnect behaviour and end-to-end detection of an outage.

Real-time tests (about 10 s each). Two stand-ins for a camera: a fake capture object, and a real
local HTTP MJPEG server read through OpenCV's network stack. Neither is an RTSP camera.
"""
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler

import cv2
import numpy as np
import pytest

from app.monitoring.source import LiveSource, SourceError
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore
from tests.helpers import FlatSampler


class FakeCap:
    def __init__(self, up_until, now, fps=20.0):
        self._up_until, self._now, self._fps, self.released = up_until, now, fps, False

    def isOpened(self):
        return True

    def get(self, prop):
        return 20.0 if prop == cv2.CAP_PROP_FPS else 0.0

    def read(self):
        time.sleep(1 / self._fps)
        if self._now() > self._up_until:
            return False, None
        rng = np.random.default_rng(int(self._now() * 1000) % 1000)
        return True, rng.integers(90, 110, (48, 64, 3), dtype=np.uint8)

    def release(self):
        self.released = True


def test_unopenable_stream_is_a_clear_error():
    class Dead:
        def __init__(self, *_): pass
        def isOpened(self): return False
        def release(self): pass
    src = LiveSource("rtsp://nope", fps=10, opener=Dead)
    with pytest.raises(SourceError, match="cannot open stream"):
        src.info()
    with pytest.raises(SourceError):
        next(src.frames())


def test_fps_must_be_known():
    class NoFps(FakeCap):
        def get(self, prop): return 0.0
    with pytest.raises(SourceError, match="--fps"):
        LiveSource("x", opener=lambda u: NoFps(99, time.monotonic)).info()
    assert LiveSource("x", fps=15, opener=lambda u: NoFps(99, time.monotonic)).info() == (15, 0.0)


def test_outage_is_reconnected_and_reported_end_to_end():
    t0 = time.monotonic()
    now = lambda: time.monotonic() - t0   # noqa: E731
    opens = []

    def opener(url):
        opens.append(now())
        if 3.0 < now() < 3.0 + 6.0 and len(opens) > 1:   # stays down for about 6 s once it drops
            class Down:
                def isOpened(self): return False
                def release(self): pass
            return Down()
        return FakeCap(up_until=3.0 if len(opens) == 2 else 1e9, now=now)

    src = LiveSource("rtsp://u:pw@cam/stream", fps=20, max_seconds=18, reconnect_s=1.0, opener=opener)
    store = IncidentStore()
    pipe = MonitoringPipeline(20.0, store=store, source_name="live", sampler=FlatSampler(),
                              run_meta={"source": "x", "fps": 20.0, "duration_s": 0.0,
                                        "mode": "paced", "detector": "none"})
    summary = run_source(src, pipe, paced=True)
    cats = {c: s for _, c, s in summary["incidents"]}
    assert src.reconnects >= 1
    assert cats.get("STREAM_UNAVAILABLE") == "RESOLVED", summary["incidents"]
    assert summary["store_errors"] == 0


class _Mjpeg(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        rng = np.random.default_rng(1)
        try:
            while not self.server.stop.is_set():
                img = rng.integers(80, 120, (48, 64, 3), dtype=np.uint8)
                ok, jpg = cv2.imencode(".jpg", img)
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(jpg)).encode() + b"\r\n\r\n" + jpg.tobytes() + b"\r\n")
                time.sleep(0.05)
        except (BrokenPipeError, ConnectionResetError):
            pass


class _Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def test_real_http_stream_through_opencv():
    srv = _Server(("127.0.0.1", 0), _Mjpeg)
    srv.stop = threading.Event()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        src = LiveSource(f"http://127.0.0.1:{srv.server_address[1]}/", fps=20, max_seconds=3)
        assert src.info()[0] == 20
        frames = list(src.frames())
        assert len(frames) > 20 and frames[0].image.shape == (48, 64, 3)
        assert all(b.recv_ts >= a.recv_ts for a, b in zip(frames, frames[1:]))
    finally:
        srv.stop.set()
        srv.shutdown()


def test_cli_live_end_to_end_and_hides_credentials(tmp_path, capsys):
    from app.run import main
    srv = _Server(("127.0.0.1", 0), _Mjpeg)
    srv.stop = threading.Event()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://user:secretpw@127.0.0.1:{srv.server_address[1]}/"
        db = str(tmp_path / "l.db")
        assert main(["--source", url, "--live", "--fps", "20", "--max-seconds", "3", "--db", db]) == 0
        out = capsys.readouterr().out
        assert "secretpw" not in out and "frames=" in out
        store = IncidentStore(db)
        run = store.list_runs()[0]
        assert run["status"] == "finished" and "secretpw" not in run["source"] and run["mode"] == "paced"
        store.close()
    finally:
        srv.stop.set()
        srv.shutdown()


def test_cli_live_rejects_inject_and_dead_url(tmp_path):
    from app.run import main
    assert main(["--source", "http://127.0.0.1:9/", "--live", "--fps", "10", "--inject", "stop:1:2",
                 "--db", str(tmp_path / "x.db")]) == 2
    assert main(["--source", "http://127.0.0.1:9/", "--live", "--fps", "10", "--max-seconds", "1",
                 "--db", str(tmp_path / "x.db")]) == 2
