import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


def finding_titles(readings) -> str:
    return " ".join(item.title for item in saved(run_audit(readings), "save_hypotheses"))


class SummerPeakTests(unittest.TestCase):
    def test_winter_gas_use_is_not_a_cooling_problem(self):
        for kwh in (0, 5000):
            with self.subTest(kwh=kwh):
                readings = [reading.model_copy(update={"kwh": kwh}) for reading in ocr_readings()]
                self.assertNotIn("summer electric peaks", finding_titles(readings))

    def test_high_summer_electric_use_is_a_cooling_problem(self):
        self.assertIn("summer electric peaks", finding_titles(ocr_readings()))


if __name__ == "__main__":
    unittest.main()
