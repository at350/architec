from __future__ import annotations

import json
import logging
import os
from typing import Any

_logger = logging.getLogger("architec.gemini")


def log_gemini_enabled() -> bool:
    return os.getenv("ARCHITEC_LOG_GEMINI", "").strip().lower() in ("1", "true", "yes", "on")


def _jsonable(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return str(value)


def log_gemini_event(operation: str, phase: str, **fields: Any) -> None:
    if not log_gemini_enabled():
        return
    payload = _jsonable({"operation": operation, "phase": phase, **fields})
    line = json.dumps(payload, default=str)
    if len(line) > 24000:
        line = line[:24000] + "...(truncated)"
    _logger.info("%s", line)
