from __future__ import annotations

import logging
import time
from functools import lru_cache
from typing import Any

import anthropic
from anthropic.types import Message

from ..ai_budget import AIBudget
from .ai_log import log_ai_event

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 300
# The limit includes the tokens that the model uses to think, so it must be larger than the answer.
MAX_OUTPUT_TOKENS = 16000
# A PDF page uses a maximum of about 4,500 tokens. Without this limit, one long PDF can cost some dollars.
MAX_INPUT_TOKENS = 100_000
# Too many requests, or a short failure at Anthropic. Anthropic does not charge for these.
TEMPORARY_ERRORS = {429, 500, 502, 503, 504, 529}
RETRY_DELAYS_SECONDS = (2, 10)


@lru_cache(maxsize=2)
def get_client(api_key: str) -> anthropic.Anthropic:
    # The SDK also sends a request again after a timeout, but Anthropic can charge for each of them, and the
    # budget would record only one. Thus _send does the retries.
    return anthropic.Anthropic(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0)


def ask_claude(
    *,
    api_key: str,
    model: str,
    operation: str,
    content: str | list[dict[str, Any]],
    system: str | None = None,
    schema: dict[str, Any] | None = None,
    budget: AIBudget | None = None,
) -> str:
    """Send one request and return the text of the answer. Every live AI call goes through this function.

    With a schema, the text is JSON that agrees with it.
    """
    client = get_client(api_key)
    prompt: dict[str, Any] = {"model": model, "messages": [{"role": "user", "content": content}]}
    if system is not None:
        prompt["system"] = system
    output_config: dict[str, Any] = {"effort": "medium"}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": schema}

    usage_id = None
    try:
        # Token counts are free, and they include the pages of a PDF.
        input_tokens = _send(lambda: client.messages.count_tokens(**prompt), operation).input_tokens
        if input_tokens > MAX_INPUT_TOKENS:
            raise RuntimeError(f"The request has {input_tokens} tokens. The limit is {MAX_INPUT_TOKENS}.")
        if budget is not None:
            usage_id = budget.reserve(model=model, input_tokens=input_tokens, max_output_tokens=MAX_OUTPUT_TOKENS)
        message = _send(
            lambda: client.messages.create(**prompt, max_tokens=MAX_OUTPUT_TOKENS, output_config=output_config),
            operation,
        )
    except anthropic.APIStatusError as exc:
        if budget is not None and usage_id is not None:
            # Anthropic does not charge for a refused request.
            budget.settle(usage_id, input_tokens=0, output_tokens=0)
        # Only the status and the request ID, because the message can repeat text from the bill.
        logger.warning("Claude call %s failed with status %d (request %s)", operation, exc.status_code, exc.request_id)
        raise RuntimeError(exc.message) from exc

    if budget is not None and usage_id is not None:
        # The output tokens include the tokens that the model used to think.
        budget.settle(usage_id, input_tokens=message.usage.input_tokens, output_tokens=message.usage.output_tokens)
    log_ai_event(
        operation, "response", model=model, stop_reason=message.stop_reason, usage=message.usage.model_dump(mode="json")
    )
    return _answer_text(message)


def _send(send_once, operation: str):
    """Send the request, and send it again after a temporary error.

    A request that gets no answer in time is not sent again, because Anthropic can charge for it.
    """
    for delay in RETRY_DELAYS_SECONDS:
        try:
            return send_once()
        except anthropic.APIStatusError as exc:
            if exc.status_code not in TEMPORARY_ERRORS:
                raise
            log_ai_event(operation, "retry", status=exc.status_code, delay_seconds=delay)
        time.sleep(delay)
    return send_once()


def _answer_text(message: Message) -> str:
    """Get the answer text. An answer that stopped early, such as at the token limit, is an error."""
    if message.stop_reason != "end_turn":
        raise RuntimeError(f"Claude stopped before the answer was complete: {message.stop_reason}")
    texts = [block.text for block in message.content if block.type == "text"]
    if not texts:
        raise RuntimeError("Claude gave an answer without text")
    return texts[-1]
