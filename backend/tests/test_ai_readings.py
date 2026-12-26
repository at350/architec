import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from backend.app.schemas import UploadedDocument
from backend.app.services.ai_readings import parse_ai_readings, parse_amount, parse_confidence, parse_month
from backend.app.services.ocr import OCRService


class AIReadingTests(unittest.TestCase):
    def test_months(self):
        months = {
            "2025-12": "2025-12",
            "2025-1": "2025-01",
            "12/2025": "2025-12",
            "December 2025": "2025-12",
            "Dec. 2025": "2025-12",
            "2025 Sept": "2025-09",
            "2025-12-15": "2025-12",
            "12/15/2025": "2025-12",
            "2025-01-05 to 2025-02-03": "2025-01",
            "01/31/2025 - 03/01/2025": "2025-02",
            "2025-13": None,
            "Winter 2025": None,
            "December": None,
            "": None,
            None: None,
            12: None,
        }
        for text, month in months.items():
            with self.subTest(text=text):
                self.assertEqual(parse_month(text), month)

    def test_amounts(self):
        for value, amount in {"$1,234.50": 1234.5, "1,200 kWh": 1200, 5: 5, "-20": -20, "n/a": None, "": None, "nan": None}.items():
            with self.subTest(value=value):
                self.assertEqual(parse_amount(value), amount)
        self.assertIsNone(parse_amount(float("inf")))

    def test_confidence(self):
        for value, confidence in {0.9: 0.9, 95: 0.95, "95%": 0.95, 0: 0, "high": 0.75, None: 0.75, -1: 0.75, 500: 0.75}.items():
            with self.subTest(value=value):
                self.assertEqual(parse_confidence(value, 0.75), confidence)

    def test_one_bad_reading_does_not_remove_the_others(self):
        readings, notes, _confidence = parse_ai_readings(
            {
                "notes": "Clear scan",
                "readings": [
                    {"month": "December 2025", "kwh": "1,200", "cost": "$180", "source_pages": [1, "two"]},
                    {"kwh": 100},
                    {"month": "2025-11"},
                    "no data",
                ],
            },
            "doc-1",
        )
        self.assertEqual([(item.month, item.kwh, item.cost, item.source_pages) for item in readings], [("2025-12", 1200, 180, [1])])
        self.assertEqual(notes[0], "Clear scan")
        self.assertEqual(len(notes), 4)

    def test_answers_without_the_expected_structure(self):
        for answer in (None, "text", {}, {"readings": None}, []):
            with self.subTest(answer=answer):
                self.assertEqual(parse_ai_readings(answer, "doc-1")[0], [])

    def test_ocr_service_uses_the_checked_readings(self):
        document = UploadedDocument(
            document_id="doc-1", audit_id="audit-1", filename="bill.png", mime_type="image/png",
            storage_path="bill.png", created_at=datetime.now(timezone.utc),
        )
        answer = json.dumps({"document_confidence": 90, "readings": [{"month": "Dec 2025", "kwh": 10}]})
        with patch("backend.app.services.ocr.settings") as settings, patch(
            "backend.app.services.ocr.load_response_text", return_value=answer
        ):
            settings.prod = False
            result = OCRService("", "").extract(document)
        self.assertEqual((result.provider, result.overall_confidence), ("claude", 0.9))
        self.assertEqual((result.readings[0].month, result.readings[0].confidence), ("2025-12", 0.9))


if __name__ == "__main__":
    unittest.main()
