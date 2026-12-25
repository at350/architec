import unittest

from backend.app.analytics.interaction import MeasureSavings, remove_overlap
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class InteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        analysis = saved(run_audit(ocr_readings()), "save_analysis")
        # 100,000 kWh and 1,000 therms: 341,200 and 100,000 kBtu.
        cls.analysis = analysis.model_copy(
            update={"totalElectricity": 100000, "totalGas": 1000, "coolingPercent": 20, "heatingPercent": 15}
        )

    def savings(self, *measures):
        return remove_overlap([MeasureSavings(uses, kwh, therms, usd) for uses, kwh, therms, usd in measures], self.analysis)

    def test_two_measures_on_the_full_building(self):
        first, second = self.savings((("whole_building",), 10000, 100, 1000), (("whole_building",), 10000, 100, 1000))
        self.assertAlmostEqual(first.usd, 1000)
        self.assertAlmostEqual(second.kwh, 9000)
        self.assertAlmostEqual(second.therms, 90)
        self.assertAlmostEqual(second.usd, 900)

    def test_measures_on_different_uses_do_not_change(self):
        for saving, usd in zip(self.savings((("cooling",), 1000, 0, 150), (("heating",), 0, 50, 60), (("lighting",), 3000, 0, 450)), (150, 60, 450)):
            self.assertAlmostEqual(saving.usd, usd)

    def test_savings_cannot_exceed_the_energy_use(self):
        results = self.savings(*[(("cooling",), 20000, 0, 3000)] * 5)
        cooling_kwh = (341200 + 100000) * 0.2 / 3.412
        self.assertLessEqual(sum(item.kwh for item in results), cooling_kwh + 1)

    def test_building_without_gas(self):
        analysis = self.analysis.model_copy(update={"totalGas": 0})
        result = remove_overlap([MeasureSavings(("heating",), 100, 0, 15), MeasureSavings(("demand",), 0, 0, 50)], analysis)
        self.assertAlmostEqual(result[0].usd, 15)
        self.assertAlmostEqual(result[1].usd, 50)

    def test_report_explains_the_savings(self):
        report = saved(run_audit(ocr_readings()), "save_report").markdown
        self.assertIn("after the upgrades above it", report)


if __name__ == "__main__":
    unittest.main()
