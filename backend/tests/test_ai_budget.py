import io
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock
from urllib import error

from backend.app.ai_budget import AIBudget, AIBudgetReached
from backend.app.db import connect, init_db
from backend.app.schemas import UploadedDocument
from backend.app.services import gemini_client
from backend.app.services.ocr import OCRService
from backend.app.services.reasoning import ReasoningService
from backend.tests.test_gemini_client import reply

URLOPEN = "backend.app.services.gemini_client.request.urlopen"


class AIBudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.conn = connect(self.root / "test.db")
        self.addCleanup(self.conn.close)
        init_db(self.conn)
        for module in ("ocr", "reasoning"):
            patcher = mock.patch(f"backend.app.services.{module}.save_recording")
            patcher.start()
            self.addCleanup(patcher.stop)

    def budget(self, limit: float) -> AIBudget:
        return AIBudget(self.conn, monthly_limit_usd=limit, input_usd_per_million=1.5, output_usd_per_million=7.5)

    def generate(self, budget: AIBudget, **urlopen):
        with mock.patch(URLOPEN, **urlopen) as sent:
            try:
                gemini_client.generate_content(
                    api_key="k", model="m", operation="o", payload={"contents": [{"parts": [{"text": "x" * 300}]}]},
                    budget=budget,
                )
            finally:
                self.calls = sent.call_count

    def test_true_cost_includes_thinking(self) -> None:
        budget = self.budget(50)
        response = mock.MagicMock()
        usage = {"promptTokenCount": 1000, "candidatesTokenCount": 200, "thoughtsTokenCount": 300, "totalTokenCount": 1500}
        response.__enter__.return_value.read.return_value = json.dumps({"usageMetadata": usage}).encode()
        self.generate(budget, return_value=response)
        self.assertAlmostEqual(budget.spent_this_month(), (1000 * 1.5 + 500 * 7.5) / 1e6)

    def test_no_call_is_made_at_the_limit(self) -> None:
        with self.assertRaises(AIBudgetReached):
            self.generate(self.budget(0.01), return_value=reply("x"))
        self.assertEqual(self.calls, 0)

    def test_refused_request_costs_nothing(self) -> None:
        budget = self.budget(50)
        with self.assertRaises(RuntimeError):
            self.generate(budget, side_effect=error.HTTPError("u", 400, "m", {}, io.BytesIO(b"quota")))
        self.assertEqual(budget.spent_this_month(), 0)

    def test_unknown_cost_keeps_the_largest_expected_cost(self) -> None:
        budget = self.budget(50)
        with self.assertRaises(TimeoutError):
            self.generate(budget, side_effect=TimeoutError)
        self.assertAlmostEqual(budget.spent_this_month(), budget.cost(100, gemini_client.MAX_OUTPUT_TOKENS))

    def test_last_month_is_not_counted(self) -> None:
        self.conn.execute("INSERT INTO api_usage VALUES ('old', 'm', 0, 0, 49.99, '2026-01-31T23:59:59+00:00')")
        self.assertEqual(self.budget(50).spent_this_month(), 0)

    def test_scanned_bill_at_the_limit_gives_the_reason(self) -> None:
        path = self.root / "bill.png"
        path.write_bytes(b"image")
        document = UploadedDocument(
            document_id="d", audit_id="a", filename="bill.png", mime_type="image/png",
            storage_path=str(path), created_at=datetime.now(UTC),
        )
        with self.assertRaisesRegex(AIBudgetReached, "AI limit for this month"):
            OCRService("k", "m", self.budget(0)).extract(document)

    def test_reasoning_uses_the_budget(self) -> None:
        with mock.patch(URLOPEN) as sent, self.assertRaises(AIBudgetReached):
            ReasoningService("k", "m", self.budget(0))._generate_text("prompt", operation="reasoning.write_report")
        sent.assert_not_called()


if __name__ == "__main__":
    unittest.main()
