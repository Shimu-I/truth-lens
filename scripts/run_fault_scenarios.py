"""Run the fault scenarios and print a results table.

Usage: python -m scripts.run_fault_scenarios
All faults are SIMULATED on a synthetic source (virtual clock).
"""
from app.diagnostics.incidents import EngineConfig, IncidentEngine
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig

DURATION = 40.0
SCENARIOS = {
    "baseline_no_fault": [],
    "short_interruption_1s": [FaultSpec("interruption", 10, 11)],
    "long_interruption_5s": [FaultSpec("interruption", 10, 15)],
    "frozen_5s": [FaultSpec("freeze", 10, 15)],
    "delay_1s_for_5s": [FaultSpec("delay", 10, 15, 1.0)],
    "stream_stops": [FaultSpec("stop", 10)],
    "darken_x0.2_5s": [FaultSpec("darken", 10, 15, 0.2)],
    "darken_x0.6_5s": [FaultSpec("darken", 10, 15, 0.6)],
    "blur_k15_5s": [FaultSpec("blur", 10, 15, 15)],
    "inference_fail_5s": [FaultSpec("inference_fail", 10, 15)],
    "inference_slow_1s": [FaultSpec("inference_slow", 10, 15, 1.0)],
    "resource_cpu98_10s": [FaultSpec("resource_pressure", 10, 20, 98.0)],
}


def main() -> None:
    cfg = StreamHealthConfig(expected_fps=15.0)
    print(f"{'scenario':24} {'detected':9} {'delay_s':8} {'kind':20} "
          f"{'false_alarms':13} incidents (final state)")
    for name, faults in SCENARIOS.items():
        r = run_scenario(name, faults, SyntheticSource(fps=15.0, duration_s=DURATION), cfg,
                         inference=True)
        engine = IncidentEngine(EngineConfig(), simulated=True)
        engine.process(r.observations, end_ts=DURATION + 10)
        inc = ", ".join(f"{i.category}({i.state.value})" for i in engine.incidents) or "none"
        rows = r.fault_results or [None]
        for fr in rows:
            det = "-" if fr is None else str(fr.detected)
            delay = "-" if fr is None else str(fr.detection_delay_s)
            kind = "-" if fr is None else str(fr.matched_kind)
            print(f"{name:24} {det:9} {delay:8} {kind:20} {len(r.false_alarms):<13} {inc}")


if __name__ == "__main__":
    main()
