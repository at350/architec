from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
RECORDINGS_DIR = REPO_ROOT / "gemini_recordings"


def fixture_path(operation: str) -> Path:
    safe = operation.replace("/", "_").replace(" ", "_")
    return RECORDINGS_DIR / f"{safe}.json"


def load_response_text(operation: str) -> str:
    path = fixture_path(operation)
    if not path.is_file():
        raise FileNotFoundError(
            f"Gemini fixture missing for {operation!r} at {path}. "
            "Run once with PROD=true and ARCHITEC_RECORD_GEMINI=true to record."
        )
    envelope = json.loads(path.read_text(encoding="utf-8"))
    text = envelope.get("response_text")
    if not isinstance(text, str):
        raise ValueError(f"Fixture {path} has no string response_text")
    return text


def recording_enabled() -> bool:
    return os.getenv("ARCHITEC_RECORD_GEMINI", "").strip().lower() in ("1", "true", "yes", "on")


def save_recording(
    operation: str,
    *,
    model: str,
    request_summary: dict[str, Any],
    response_text: str,
) -> None:
    """Keep a live call for playback, only if the developer asks for it: it contains customer data."""
    if not recording_enabled():
        return
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    envelope = {
        "operation": operation,
        "model": model,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "request_summary": request_summary,
        "response_text": response_text,
    }
    path = fixture_path(operation)
    path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
