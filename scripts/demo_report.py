"""Print the diagnostic report for a simulated darkness fault.

Usage: python -m scripts.demo_report
"""
from app.diagnostics.incidents import EngineConfig, IncidentEngine
from app.diagnostics.reports import generate_report
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig


def main() -> None:
    r = run_scenario("demo", [FaultSpec("darken", 10, 15, 0.2)],
                     SyntheticSource(fps=15.0, duration_s=40.0),
                     StreamHealthConfig(expected_fps=15.0))
    engine = IncidentEngine(EngineConfig(), simulated=True)
    engine.process(r.observations, end_ts=50.0)
    for inc in engine.incidents:
        print(generate_report(inc, engine.incidents).to_markdown())
        print("transitions:", inc.transitions)


if __name__ == "__main__":
    main()
