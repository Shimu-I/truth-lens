"""Run the stream-health fault scenarios and print a results table.

Usage: python -m scripts.run_fault_scenarios
All faults are SIMULATED on a synthetic source (virtual clock).
"""
from app.harness import run_scenario
from app.monitoring.faults import FaultSpec
from app.monitoring.source import SyntheticSource
from app.monitoring.stream_health import StreamHealthConfig

SCENARIOS = {
    "baseline_no_fault": [],
    "short_interruption_1s": [FaultSpec("interruption", 10, 11)],
    "long_interruption_5s": [FaultSpec("interruption", 10, 15)],
    "frozen_5s": [FaultSpec("freeze", 10, 15)],
    "delay_1s_for_5s": [FaultSpec("delay", 10, 15, 1.0)],
    "stream_stops": [FaultSpec("stop", 10)],
}


def main() -> None:
    cfg = StreamHealthConfig(expected_fps=15.0)
    print(f"{'scenario':24} {'detected':9} {'delay_s':8} {'kind':20} false_alarms")
    for name, faults in SCENARIOS.items():
        r = run_scenario(name, faults, SyntheticSource(fps=15.0, duration_s=40.0), cfg)
        if not r.fault_results:
            print(f"{name:24} {'-':9} {'-':8} {'-':20} {len(r.false_alarms)}")
        for fr in r.fault_results:
            print(f"{name:24} {str(fr.detected):9} {str(fr.detection_delay_s):8} "
                  f"{str(fr.matched_kind):20} {len(r.false_alarms)}")


if __name__ == "__main__":
    main()
