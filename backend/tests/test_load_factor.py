import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


def load_factor(peaks: list[float | None]) -> float | None:
    readings = [
        reading.model_copy(update={"kwh": 7300, "peak_kw": peak}) for reading, peak in zip(ocr_readings(), peaks)
    ]
    return saved(run_audit(readings), "save_analysis").loadFactor


class LoadFactorTests(unittest.TestCase):
    def test_uses_average_and_peak_demand(self):
        self.assertAlmostEqual(load_factor([20] * 12), 0.5)

    def test_months_without_a_peak_are_ignored(self):
        self.assertAlmostEqual(load_factor([20, None, 0] * 4), 0.5)

    def test_impossible_peak_gives_no_result(self):
        for peak in (0, None, 5):
            with self.subTest(peak=peak):
                self.assertIsNone(load_factor([peak] * 12))


if __name__ == "__main__":
    unittest.main()
