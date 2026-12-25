import unittest
from unittest.mock import MagicMock

from backend.app.pipeline import AuditPipeline
from backend.tests.test_audit_pipeline import ocr_readings


class UnreadBillTests(unittest.TestCase):
    def test_warns_about_files_that_cannot_be_read(self):
        bad_months = ("2025-13", "January 2025", "0205-01", "2025-1")
        bills = {"good.pdf": ocr_readings(), "photo.jpg": []}
        for index, month in enumerate(bad_months):
            bills[f"bad-{index}.pdf"] = [ocr_readings()[0].model_copy(update={"month": month})]
        repository = MagicMock()
        documents = []
        for name in bills:
            document = MagicMock()
            document.filename = name
            documents.append(document)
        ocr = MagicMock()
        ocr.extract.side_effect = lambda document: MagicMock(readings=bills[document.filename])
        pipeline = AuditPipeline(repository, ocr, MagicMock(), MagicMock(), MagicMock())
        warnings: list[str] = []
        self.assertEqual(len(pipeline._extract_documents(documents, warnings)), 12)
        self.assertEqual(len(warnings), 1)
        self.assertIn("photo.jpg, bad-0.pdf, bad-1.pdf, bad-2.pdf, bad-3.pdf", warnings[0])


if __name__ == "__main__":
    unittest.main()
