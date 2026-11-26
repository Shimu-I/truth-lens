"""One-command demo on SYNTHETIC video with SIMULATED faults, then start the UI.

Usage: python -m scripts.demo [--no-ui]
Writes data/demo.mp4 and data/demo.db, runs the monitor with injected faults, and serves the UI
at http://127.0.0.1:8000. Everything it shows is simulated and labelled as such.
"""
import os
import subprocess
import sys


def run(*args):
    subprocess.run([sys.executable, *args], check=True)


def main() -> int:
    os.makedirs("data", exist_ok=True)
    run("-m", "scripts.make_sample_video", "data/demo.mp4", "40", "15")
    run("-m", "app.run", "--source", "data/demo.mp4", "--db", "data/demo.db", "--name", "demo_cam",
        "--inject", "darken:10:15:0.2", "--inject", "freeze:19:23", "--inject", "interruption:26:30")
    if "--no-ui" in sys.argv:
        return 0
    print("\nUI at http://127.0.0.1:8000 (Ctrl-C to stop)")
    run("-m", "app.web", "--db", "data/demo.db")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
