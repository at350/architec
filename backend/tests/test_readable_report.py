import re
import unittest

from backend.app.months import readable_month, readable_months
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class ReadableReportTests(unittest.TestCase):
    def test_months_have_names(self):
        self.assertEqual(readable_month("2025-06"), "June 2025")
        self.assertEqual(readable_month("2025-13"), "2025-13")
        self.assertEqual(readable_months(["2025-01", "2025-01", "2024-12"]), "January 2025, December 2024")

    def test_report_without_ai_has_no_internal_values(self):
        for building_type, name in (("office", "office"), ("k12_school", "K-12 school")):
            with self.subTest(building_type=building_type):
                repository = run_audit(ocr_readings(), make_building(buildingType=building_type))
                report = saved(repository, "save_report").markdown
                self.assertIn(f"Building type: {name}\n", report)
                self.assertIsNone(re.search(r"\d{4}-\d{2}\b|\d\.\dth|\$-", report))
                self.assertNotIn("institutional", report)


if __name__ == "__main__":
    unittest.main()
