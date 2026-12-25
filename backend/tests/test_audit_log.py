import unittest
from unittest.mock import MagicMock

from backend.app.ai_budget import AIBudgetReached
from backend.app.pipeline import AuditPipeline
from backend.tests import test_database


class AuditLogTests(test_database.DatabaseTestCase):
    def test_each_step_has_a_line_without_customer_data(self) -> None:
        building = test_database.make_building(address="9 Private Road")
        audit_id, _, _ = self.repository.create_audit(building)
        self.repository.save_uploaded_bytes(audit_id, "private-bill.pdf", "application/pdf", b"%PDF-1.4")
        ocr = MagicMock()
        ocr.extract.side_effect = AIBudgetReached
        pipeline = AuditPipeline(self.repository, ocr, MagicMock(), MagicMock(), MagicMock())
        with self.assertLogs("backend.app", "INFO") as logs, self.assertRaises(AIBudgetReached):
            pipeline.run(audit_id)
        text = "\n".join(logs.output)
        self.assertIn(f"Audit {audit_id}: status running, step ocr", text)
        self.assertIn(f"Audit {audit_id}: status failed, step failed", text)
        self.assertRegex(text, f"Audit {audit_id} stopped after [0-9.]+ seconds")
        self.assertNotIn("rivate", text)


if __name__ == "__main__":
    unittest.main()
