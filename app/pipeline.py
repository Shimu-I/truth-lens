"""Glue: observations -> incident engine (with logging) -> reports -> SQLite."""
from typing import Optional

from app.diagnostics.incidents import EngineConfig, Incident, IncidentEngine
from app.diagnostics.reports import generate_report
from app.logging_setup import RingBufferHandler, get_logger
from app.monitoring.stream_health import Observation
from app.storage import IncidentStore, new_run_id


def process_and_store(observations: list[Observation], end_ts: float, store: IncidentStore,
                      simulated: bool, source: str = "cam0",
                      config: EngineConfig = EngineConfig(),
                      run_id: Optional[str] = None,
                      inference_monitored: bool = False) -> tuple[str, list[Incident]]:
    run_id = run_id or new_run_id()
    ring = RingBufferHandler()
    logger = get_logger("engine", ring)
    try:
        engine = IncidentEngine(config, simulated=simulated, logger=logger)
        engine.process(observations, end_ts, source)
        for inc in engine.incidents:
            store.save_incident(run_id, inc, ring.excerpts_for(inc.id))
            store.save_report(run_id, generate_report(inc, engine.incidents,
                                                      inference_monitored))
    finally:
        logger.removeHandler(ring)
    return run_id, engine.incidents
