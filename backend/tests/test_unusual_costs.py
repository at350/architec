import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit
from backend.tests.test_unusual_bills import warnings_of


class UnusualCostTests(unittest.TestCase):
    def test_warns_if_the_cost_does_not_agree_with_the_energy_use(self):
        for factor, text in ((0.01, "very low"), (1, None), (100, "very high")):
            with self.subTest(factor=factor):
                readings = [reading.model_copy(update={"cost": reading.cost * factor}) for reading in ocr_readings()]
                found = [warning for warning in warnings_of(run_audit(readings)) if "The cost on the bills" in warning]
                self.assertEqual(len(found), 1 if text else 0)
                if text:
                    self.assertIn(text, found[0])


if __name__ == "__main__":
    unittest.main()
