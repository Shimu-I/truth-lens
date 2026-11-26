import json
import logging

from app.diagnostics.incidents import EngineConfig, IncidentEngine
from app.logging_setup import JsonFormatter, RingBufferHandler, get_logger, log_event, redact
from app.monitoring.stream_health import Observation


def fmt(logger_name="t", **kw):
    rec = logging.LogRecord(logger_name, logging.WARNING, __file__, 1, kw.pop("msg", "hello"),
                            None, None)
    for k, v in kw.items():
        setattr(rec, k, v)
    return json.loads(JsonFormatter().format(rec))


def test_record_has_required_fields():
    d = fmt(incident_id="INC-1", ctx={"fps": 15})
    assert set(d) >= {"ts", "level", "component", "message", "incident_id", "context"}
    assert d["level"] == "WARNING" and d["context"] == {"fps": 15}


def test_url_credentials_are_redacted_in_message_and_context():
    d = fmt(msg="open rtsp://admin:hunter2@10.0.0.5/stream failed",
            ctx={"url": "rtsp://admin:hunter2@10.0.0.5/stream"})
    assert "hunter2" not in json.dumps(d)
    assert "rtsp://***@10.0.0.5" in d["message"]


def test_secret_keys_are_redacted_recursively():
    out = redact({"password": "x", "nested": {"API_KEY": "y", "Authorization": "z", "ok": 1}})
    assert out == {"password": "***", "nested": {"API_KEY": "***", "Authorization": "***", "ok": 1}}


def test_ring_buffer_filters_by_incident_and_is_bounded():
    ring = RingBufferHandler(capacity=3)
    lg = get_logger("rbtest", ring)
    for i in range(5):
        log_event(lg, logging.INFO, f"m{i}", incident_id="A" if i % 2 == 0 else "B")
    assert len(ring.records) == 3
    assert all(json.loads(x)["incident_id"] == "A" for x in ring.excerpts_for("A"))
    lg.removeHandler(ring)


def test_engine_logs_every_transition_with_incident_id():
    ring = RingBufferHandler()
    lg = get_logger("enginetest", ring)
    e = IncidentEngine(EngineConfig(), logger=lg)
    e.ingest(Observation("BRIGHTNESS_LOW", 10.0))
    e.advance(12.5)
    e.ingest(Observation("BRIGHTNESS_NORMAL", 14.0))
    e.advance(40.0)
    lines = [json.loads(x) for x in ring.excerpts_for("INC-0001")]
    assert [l["message"].split("-> ")[1] for l in lines] == [
        "DETECTED", "INVESTIGATING", "RECOVERING", "RESOLVED"]
    lg.removeHandler(ring)
