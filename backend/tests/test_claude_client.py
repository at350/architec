import base64
import io
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

import anthropic
import httpx2
from PIL import Image

from backend.app.schemas import UploadedDocument
from backend.app.services import claude_client
from backend.app.services.ocr import READINGS_SCHEMA, OCRService
from backend.app.services.reasoning import HYPOTHESES_SCHEMA, SELECTION_SCHEMA, ReasoningService
from backend.tests.fake_claude import FakeClaude, answer, failure


def ask(**options) -> str:
    return claude_client.ask_claude(api_key="k", model="m", operation="o", content="prompt", **options)


class ClaudeRequestTest(unittest.TestCase):
    def read_bill(self, content: bytes, mime_type: str, filename: str = "bill"):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bill"
            path.write_bytes(content)
            document = UploadedDocument(
                document_id="d", audit_id="a", filename=filename, mime_type=mime_type,
                storage_path=str(path), created_at=datetime.now(UTC),
            )
            return OCRService("secret-key", "model").extract(document)

    def test_temporary_error_is_tried_again(self) -> None:
        claude = FakeClaude(self, failure(529), failure(429), answer("done"))
        self.assertEqual(ask(), "done")
        self.assertEqual((len(claude.requests), claude.sleep.call_args_list), (3, [mock.call(2), mock.call(10)]))

    def test_error_that_stays_is_reported(self) -> None:
        claude = FakeClaude(self, *(failure(503, "busy") for _ in range(3)))
        with self.assertRaisesRegex(RuntimeError, "busy"):
            ask()
        self.assertEqual(len(claude.requests), 3)

    def test_other_errors_are_not_tried_again(self) -> None:
        for error in (failure(400), failure(401), httpx2.ReadTimeout("slow")):
            with self.subTest(error=error):
                claude = FakeClaude(self, error)
                with self.assertRaises((RuntimeError, anthropic.APITimeoutError)):
                    ask()
                self.assertEqual((len(claude.requests), claude.sleep.call_count), (1, 0))

    def test_bill_reading_sends_the_file_the_schema_and_the_key(self) -> None:
        picture = io.BytesIO()
        Image.new("RGB", (30, 20)).save(picture, "PNG")
        files = {
            "image/png": ("image", picture.getvalue()),
            # The name of the file does not decide its type.
            "application/pdf": ("document", b"%PDF-1.4 scan"),
        }
        for mime_type, (kind, content) in files.items():
            with self.subTest(mime_type=mime_type):
                claude = FakeClaude(
                    self, answer(json.dumps({"document_confidence": 0.9, "readings": [{"month": "2025-01", "kwh": 10}]}))
                )
                result = self.read_bill(content, mime_type, "bill.png")
                self.assertEqual((result.provider, result.readings[0].kwh), ("claude", 10))
                block = claude.body()["messages"][0]["content"][0]
                self.assertEqual((block["type"], block["source"]["media_type"]), (kind, mime_type))
                self.assertEqual(base64.b64decode(block["source"]["data"]), content)
                self.assertEqual(claude.body()["output_config"]["format"]["schema"], READINGS_SCHEMA)
                self.assertIn("secret-key", str(claude.requests[0].headers.multi_items()))
                self.assertNotIn("secret-key", str(claude.requests[0].url))

    def test_very_long_pdf_is_not_read(self) -> None:
        claude = FakeClaude(self, counted_tokens=claude_client.MAX_INPUT_TOKENS + 1)
        result = self.read_bill(b"%PDF-1.4 scan", "application/pdf")
        self.assertEqual((result.readings, len(claude.requests)), ([], 0))
        self.assertIn("limit", " ".join(result.notes))

    def test_report_is_text_without_a_schema(self) -> None:
        claude = FakeClaude(self, answer("# Report"))
        text = ReasoningService("k", "m")._generate_text("prompt", operation="reasoning.write_report")
        self.assertEqual(text, "# Report")
        self.assertNotIn("format", claude.body()["output_config"])
        self.assertEqual(claude.body()["max_tokens"], claude_client.MAX_OUTPUT_TOKENS)

    def test_incomplete_answers_are_not_used(self) -> None:
        for reason in ("max_tokens", "refusal", "schema_enforcement_failed"):
            with self.subTest(reason=reason):
                FakeClaude(self, answer("# Rep", reason))
                with self.assertRaisesRegex(RuntimeError, reason):
                    ask()

    def test_schemas_require_each_property(self) -> None:
        # Claude refuses an object schema that permits other properties.
        def check(schema: dict) -> None:
            if schema["type"] == "object":
                self.assertFalse(schema["additionalProperties"])
                self.assertEqual(schema["required"], list(schema["properties"]))
                for child in schema["properties"].values():
                    check(child)
            elif schema["type"] == "array":
                check(schema["items"])

        for schema in (READINGS_SCHEMA, HYPOTHESES_SCHEMA, SELECTION_SCHEMA):
            check(schema)


if __name__ == "__main__":
    unittest.main()
