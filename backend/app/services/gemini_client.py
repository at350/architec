from __future__ import annotations

import json
from typing import Any
from urllib import error, request

from .gemini_io import log_gemini_event

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
REQUEST_TIMEOUT_SECONDS = 90
# The limit includes the tokens that the model uses to think, so it must be larger than the answer.
MAX_OUTPUT_TOKENS = 16384


def generation_config(*, json_answer: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"maxOutputTokens": MAX_OUTPUT_TOKENS, "thinkingConfig": {"thinkingLevel": "low"}}
    if json_answer:
        config["responseMimeType"] = "application/json"
    return config


def generate_content(*, api_key: str, model: str, operation: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Send one generateContent request. Every live Gemini call goes through this function."""
    req = request.Request(
        url=f"{GEMINI_API_BASE}/{model}:generateContent",
        method="POST",
        data=json.dumps(payload).encode("utf-8"),
        # The key stays out of the URL, because servers and proxies write URLs to their logs.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        log_gemini_event(operation, "http_error", model=model, status=exc.code, body_preview=body[:1200])
        raise RuntimeError(body) from exc


def response_text(parsed: dict[str, Any]) -> str:
    """Get the answer text. An answer that stopped early, such as at the token limit, is an error."""
    try:
        candidate = parsed["candidates"][0]
        finish_reason = candidate.get("finishReason", "STOP")
        if finish_reason != "STOP":
            raise RuntimeError(f"Gemini stopped before the answer was complete: {finish_reason}")
        return candidate["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Gemini response payload: {parsed}") from exc
