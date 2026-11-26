"""Start the web UI: python -m app.web --db data/incidents.db [--port 8000]"""
import argparse
import sys


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.web")
    ap.add_argument("--db", default="data/incidents.db")
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 only on a trusted network: there is no login")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--results", default="evaluation/results")
    a = ap.parse_args(argv)
    try:
        import uvicorn

        from app.api import create_app
        app = create_app(a.db, a.results)
    except ImportError as e:
        print(f"ERROR: web dependencies missing ({e}). Install with: pip install fastapi uvicorn", file=sys.stderr)
        return 2
    except FileNotFoundError as e:
        print(f"ERROR: {e}. Create one first with: python -m app.run --source <video>", file=sys.stderr)
        return 2
    print(f"Serving {a.db} at http://{a.host}:{a.port}")
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
