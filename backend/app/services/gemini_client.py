from __future__ import annotations

import json
import logging
import time
from typing import Any
from urllib import error, request

from ..ai_budget import AIBudget
from .gemini_io import log_gemini_event

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
REQUEST_TIMEOUT_SECONDS = 90
# The limit includes the tokens that the model uses to think, so it must be larger than the answer.
MAX_OUTPUT_TOKENS = 16384
ESTIMATED_TOKENS_PER_FILE = 5000
# Too many requests, or a short failure at Google. Google does not charge for these.
TEMPORARY_ERRORS = {429, 500, 502, 503, 504}
RETRY_DELAYS_SECONDS = (2, 10)


def generation_config(*, json_answer: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"maxOutputTokens": MAX_OUTPUT_TOKENS, "thinkingConfig": {"thinkingLevel": "low"}}
    if json_answer:
        config["responseMimeType"] = "application/json"
    return config


def estimate_input_tokens(payload: dict[str, Any]) -> int:
    """Estimate before the call. The true number replaces it after the call."""
    parts = [part for content in payload.get("contents", []) for part in content.get("parts", [])]
    text = sum(len(part.get("text", "")) for part in parts)
    files = sum("inline_data" in part for part in parts)
    return text // 3 + files * ESTIMATED_TOKENS_PER_FILE


def token_counts(parsed: dict[str, Any]) -> tuple[int, int] | None:
    usage = parsed.get("usageMetadata") or {}
    if "promptTokenCount" not in usage:
        return None
    prompt = int(usage["promptTokenCount"])
    answer = int(usage.get("candidatesTokenCount") or 0) + int(usage.get("thoughtsTokenCount") or 0)
    # Google also charges for tokens that only the total includes.
    return prompt, max(answer, int(usage.get("totalTokenCount") or 0) - prompt)


def generate_content(
    *, api_key: str, model: str, operation: str, payload: dict[str, Any], budget: AIBudget | None = None
) -> dict[str, Any]:
    """Send one generateContent request. Every live Gemini call goes through this function."""
    usage_id = None
    if budget is not None:
        usage_id = budget.reserve(
            model=model, input_tokens=estimate_input_tokens(payload), max_output_tokens=MAX_OUTPUT_TOKENS
        )
    req = request.Request(
        url=f"{GEMINI_API_BASE}/{model}:generateContent",
        method="POST",
        data=json.dumps(payload).encode("utf-8"),
        # The key stays out of the URL, because servers and proxies write URLs to their logs.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        parsed = _send(req, model=model, operation=operation)
    except error.HTTPError as exc:
        if budget is not None and usage_id is not None:
            # Google does not charge for a refused request.
            budget.settle(usage_id, input_tokens=0, output_tokens=0)
        body = exc.read().decode("utf-8", errors="replace")
        log_gemini_event(operation, "http_error", model=model, status=exc.code, body_preview=body[:1200])
        # Only the status, because the answer can repeat text from the bill.
        logger.warning("Gemini call %s failed with status %d", operation, exc.code)
        raise RuntimeError(body) from exc
    counts = token_counts(parsed)
    if budget is not None and usage_id is not None and counts is not None:
        budget.settle(usage_id, input_tokens=counts[0], output_tokens=counts[1])
    return parsed


def _send(req: request.Request, *, model: str, operation: str) -> dict[str, Any]:
    """Send the request, and send it again after a temporary error.

    A request that gets no answer in time is not sent again, because Google can charge for it.
    """
    for delay in RETRY_DELAYS_SECONDS:
        try:
            return _send_once(req)
        except error.HTTPError as exc:
            if exc.code not in TEMPORARY_ERRORS:
                raise
            log_gemini_event(operation, "retry", model=model, status=exc.code, delay_seconds=delay)
            exc.close()
        time.sleep(delay)
    return _send_once(req)


def _send_once(req: request.Request) -> dict[str, Any]:
    with request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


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
