import io
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock
from urllib import error

from backend.app.config import Settings
from backend.app.schemas import UploadedDocument
from backend.app.services import gemini_client
from backend.app.services.ocr import OCRService
from backend.app.services.reasoning import ReasoningService


def reply(text: str, finish_reason: str = "STOP") -> mock.MagicMock:
    response = mock.MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": finish_reason}]}
    ).encode()
    return response


def http_error(code: int) -> error.HTTPError:
    return error.HTTPError("url", code, "", {}, io.BytesIO(f"message {code}".encode()))


class GeminiRequestTest(unittest.TestCase):
    def setUp(self) -> None:
        for module in ("ocr", "reasoning"):
            patcher = mock.patch(f"backend.app.services.{module}.save_recording")
            patcher.start()
            self.addCleanup(patcher.stop)

    def assert_key_only_in_header(self, urlopen: mock.MagicMock) -> None:
        sent = urlopen.call_args.args[0]
        self.assertNotIn("secret-key", sent.full_url)
        self.assertEqual(sent.get_header("X-goog-api-key"), "secret-key")

    def generate(self, *results) -> tuple[mock.MagicMock, mock.MagicMock, object]:
        with (
            mock.patch.object(gemini_client.request, "urlopen", side_effect=results) as urlopen,
            mock.patch.object(gemini_client.time, "sleep") as sleep,
        ):
            try:
                answer = gemini_client.generate_content(api_key="k", model="m", operation="o", payload={})
            except Exception as exc:
                answer = exc
        return urlopen, sleep, answer

    def test_temporary_error_is_tried_again(self) -> None:
        urlopen, sleep, answer = self.generate(http_error(503), http_error(429), reply("done"))
        self.assertEqual(gemini_client.response_text(answer), "done")
        self.assertEqual((urlopen.call_count, sleep.call_args_list), (3, [mock.call(2), mock.call(10)]))

    def test_error_that_stays_is_reported(self) -> None:
        urlopen, _, answer = self.generate(*(http_error(503) for _ in range(3)))
        self.assertEqual((urlopen.call_count, str(answer)), (3, "message 503"))

    def test_other_errors_are_not_tried_again(self) -> None:
        for error_type in (http_error(400), http_error(403), TimeoutError()):
            with self.subTest(error=error_type):
                urlopen, sleep, _ = self.generate(error_type)
                self.assertEqual((urlopen.call_count, sleep.call_count), (1, 0))

    def test_bill_reading_sends_the_key_in_the_header(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bill.png"
            path.write_bytes(b"image")
            document = UploadedDocument(
                document_id="d",
                audit_id="a",
                filename="bill.png",
                mime_type="image/png",
                storage_path=str(path),
                created_at=datetime.now(UTC),
            )
            text = json.dumps({"document_confidence": 0.9, "readings": [{"month": "2025-01", "kwh": 10}]})
            with mock.patch.object(gemini_client.request, "urlopen", return_value=reply(text)) as urlopen:
                result = OCRService("secret-key", "model").extract(document)
        self.assertEqual(result.readings[0].kwh, 10)
        self.assert_key_only_in_header(urlopen)

    def test_reasoning_sends_the_key_in_the_header(self) -> None:
        with mock.patch.object(gemini_client.request, "urlopen", return_value=reply("# Report")) as urlopen:
            text = ReasoningService("secret-key", "model")._generate_text("prompt", operation="reasoning.write_report")
        self.assertEqual(text, "# Report")
        self.assert_key_only_in_header(urlopen)

    def test_requests_limit_the_answer_and_use_no_retired_settings(self) -> None:
        service = ReasoningService("k", "m")
        for call, text in ((service._generate_json, "{}"), (service._generate_text, "# Report")):
            with mock.patch.object(gemini_client.request, "urlopen", return_value=reply(text)) as urlopen:
                call("prompt", operation="reasoning.diagnose")
            config = json.loads(urlopen.call_args.args[0].data)["generationConfig"]
            self.assertEqual(config["maxOutputTokens"], gemini_client.MAX_OUTPUT_TOKENS)
            self.assertNotIn("temperature", config)

    def test_default_models_have_exact_names(self) -> None:
        defaults = Settings.__dataclass_fields__
        for name in ("ocr_model", "reasoning_model"):
            self.assertNotIn("latest", defaults[name].default)

    def test_incomplete_report_is_not_used(self) -> None:
        with mock.patch.object(gemini_client.request, "urlopen", return_value=reply("# Rep", "MAX_TOKENS")):
            with self.assertRaisesRegex(RuntimeError, "MAX_TOKENS"):
                ReasoningService("k", "m")._generate_text("prompt", operation="reasoning.write_report")

    def test_answer_without_text_is_an_error(self) -> None:
        for parsed in ({}, {"candidates": []}, {"candidates": [{"content": {}, "finishReason": "STOP"}]}):
            with self.subTest(parsed=parsed), self.assertRaises(RuntimeError):
                gemini_client.response_text(parsed)

    def test_http_error_gives_the_response_body(self) -> None:
        failure = error.HTTPError("https://example.invalid", 400, "Bad request", {}, io.BytesIO(b"quota"))
        with mock.patch.object(gemini_client.request, "urlopen", side_effect=failure):
            with self.assertRaisesRegex(RuntimeError, "quota"):
                gemini_client.generate_content(api_key="k", model="m", operation="o", payload={})


if __name__ == "__main__":
    unittest.main()
