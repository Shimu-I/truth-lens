"""Structured (JSON-lines) logging with credential redaction.

Every record carries: ts (UTC ISO), level, component, message, optional
incident_id, and a context dict. Secrets are redacted before anything is
formatted, so they never reach a handler: URL credentials (rtsp://user:pw@host)
and values under keys such as password, token, api_key, authorization.
"""
import json
import logging
import re
from collections import deque
from datetime import datetime, timezone
from typing import Any, Optional

_URL_CREDS = re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@")
_SECRET_KEY = re.compile(r"pass(word|wd)?|secret|token|api[_-]?key|authorization|credential",
                         re.IGNORECASE)
REDACTED = "***"


def redact(value: Any, key: str = "") -> Any:
    if key and _SECRET_KEY.search(key):
        return REDACTED
    if isinstance(value, str):
        return _URL_CREDS.sub(r"\1" + REDACTED + "@", value)
    if isinstance(value, dict):
        return {k: redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "component": record.name,
            "message": redact(record.getMessage()),
        }
        incident_id = getattr(record, "incident_id", None)
        if incident_id:
            payload["incident_id"] = incident_id
        ctx = getattr(record, "ctx", None)
        if ctx:
            payload["context"] = redact(ctx)
        if record.exc_info:
            payload["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


class RingBufferHandler(logging.Handler):
    """Keeps the last N formatted records in memory so they can be attached to incidents."""

    def __init__(self, capacity: int = 2000) -> None:
        super().__init__()
        self.setFormatter(JsonFormatter())
        self.records: deque[tuple[Optional[str], str]] = deque(maxlen=capacity)

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append((getattr(record, "incident_id", None), self.format(record)))

    def excerpts_for(self, incident_id: str, limit: int = 50) -> list[str]:
        return [line for iid, line in self.records if iid == incident_id][-limit:]


def get_logger(component: str, handler: Optional[logging.Handler] = None) -> logging.Logger:
    logger = logging.getLogger(f"wtcl.{component}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if handler is not None and handler not in logger.handlers:
        logger.addHandler(handler)
    return logger


def log_event(logger: logging.Logger, level: int, message: str,
              incident_id: Optional[str] = None, **ctx: Any) -> None:
    logger.log(level, message, extra={"incident_id": incident_id, "ctx": ctx})
