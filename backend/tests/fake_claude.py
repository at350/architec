"""Answers the requests of the Anthropic SDK, so that tests send nothing to the internet."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import anthropic
import httpx2

from backend.app.services import claude_client


def answer(text: str, stop_reason: str = "end_turn", input_tokens: int = 1000, output_tokens: int = 500) -> httpx2.Response:
    # The model gives its (empty) thinking block before the text.
    content = [{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": text}]
    return httpx2.Response(
        200,
        json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "m", "content": content,
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
        },
    )


def failure(status: int, message: str = "message") -> httpx2.Response:
    return httpx2.Response(status, json={"type": "error", "error": {"type": "api_error", "message": message}})


class FakeClaude:
    """Gives the answers in sequence. An exception is raised in place of an answer."""

    def __init__(self, test: unittest.TestCase, *answers: httpx2.Response | Exception, counted_tokens: int = 1000) -> None:
        self.answers = list(answers)
        self.counted_tokens = counted_tokens
        self.counts: list[httpx2.Request] = []
        self.requests: list[httpx2.Request] = []
        self.sleep = mock.patch.object(claude_client.time, "sleep").start()
        real_client = claude_client.get_client

        def fake_client(api_key: str) -> anthropic.Anthropic:
            # The settings of the real client, with a different connection.
            http_client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(self.handle))
            return real_client(api_key).with_options(http_client=http_client, base_url="https://claude.invalid")

        mock.patch.object(claude_client, "get_client", fake_client).start()
        for module in ("ocr", "reasoning"):
            mock.patch(f"backend.app.services.{module}.save_recording").start()
        test.addCleanup(mock.patch.stopall)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/count_tokens"):
            self.counts.append(request)
            return httpx2.Response(200, json={"input_tokens": self.counted_tokens})
        self.requests.append(request)
        result = self.answers.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def body(self) -> dict:
        return json.loads(self.requests[-1].content)
