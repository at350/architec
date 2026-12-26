import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

import anthropic
import httpx2

from backend.app.ai_budget import AIBudget, AIBudgetReached
from backend.app.config import Settings
from backend.app.db import connect, init_db
from backend.app.schemas import UploadedDocument
from backend.app.services import claude_client
from backend.app.services.ocr import OCRService
from backend.app.services.reasoning import ReasoningService
from backend.tests.fake_claude import FakeClaude, answer, failure


class AIBudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.conn = connect(self.root / "test.db")
        self.addCleanup(self.conn.close)
        init_db(self.conn)

    def budget(self, limit: float) -> AIBudget:
        return AIBudget(self.conn, monthly_limit_usd=limit, input_usd_per_million=4, output_usd_per_million=20)

    def ask(self, budget: AIBudget) -> None:
        claude_client.ask_claude(api_key="k", model="m", operation="o", content="prompt", budget=budget)

    def test_true_cost_replaces_the_largest_expected_cost(self) -> None:
        budget = self.budget(50)
        FakeClaude(self, answer("x", input_tokens=1100, output_tokens=500))
        self.ask(budget)
        self.assertAlmostEqual(budget.spent_this_month(), (1100 * 4 + 500 * 20) / 1e6)

    def test_answer_that_is_not_complete_has_a_cost(self) -> None:
        budget = self.budget(50)
        FakeClaude(self, answer("x", "max_tokens", input_tokens=1000, output_tokens=16000))
        with self.assertRaises(RuntimeError):
            self.ask(budget)
        self.assertAlmostEqual(budget.spent_this_month(), (1000 * 4 + 16000 * 20) / 1e6)

    def test_no_call_is_made_at_the_limit(self) -> None:
        claude = FakeClaude(self)
        with self.assertRaises(AIBudgetReached):
            self.ask(self.budget(0.01))
        self.assertEqual(claude.requests, [])

    def test_default_prices_are_those_of_the_default_model(self) -> None:
        defaults = Settings.__dataclass_fields__
        names = ("ocr_model", "reasoning_model", "ai_input_usd_per_million", "ai_output_usd_per_million")
        self.assertEqual([defaults[name].default for name in names], ["claude-opus-5-6", "claude-opus-5-6", 4, 20])

    def test_refused_request_costs_nothing(self) -> None:
        budget = self.budget(50)
        FakeClaude(self, failure(400))
        with self.assertRaises(RuntimeError):
            self.ask(budget)
        self.assertEqual(budget.spent_this_month(), 0)

    def test_unknown_cost_keeps_the_largest_expected_cost(self) -> None:
        budget = self.budget(50)
        FakeClaude(self, httpx2.ReadTimeout("slow"), counted_tokens=2000)
        with self.assertRaises(anthropic.APITimeoutError):
            self.ask(budget)
        self.assertAlmostEqual(budget.spent_this_month(), budget.cost(2000, claude_client.MAX_OUTPUT_TOKENS))

    def test_last_month_is_not_counted(self) -> None:
        self.conn.execute("INSERT INTO api_usage VALUES ('old', 'm', 0, 0, 49.99, '2026-01-31T23:59:59+00:00')")
        self.assertEqual(self.budget(50).spent_this_month(), 0)

    def test_scanned_bill_at_the_limit_gives_the_reason(self) -> None:
        FakeClaude(self)
        path = self.root / "bill.pdf"
        path.write_bytes(b"%PDF-1.4 scan")
        document = UploadedDocument(
            document_id="d", audit_id="a", filename="bill.pdf", mime_type="application/pdf",
            storage_path=str(path), created_at=datetime.now(UTC),
        )
        with self.assertRaisesRegex(AIBudgetReached, "AI limit for this month"):
            OCRService("k", "m", self.budget(0)).extract(document)

    def test_reasoning_uses_the_budget(self) -> None:
        claude = FakeClaude(self)
        with self.assertRaises(AIBudgetReached):
            ReasoningService("k", "m", self.budget(0))._generate_text("prompt", operation="reasoning.write_report")
        self.assertEqual(claude.requests, [])


if __name__ == "__main__":
    unittest.main()
