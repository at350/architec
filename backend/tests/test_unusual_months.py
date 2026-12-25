import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class UnusualMonthTests(unittest.TestCase):
    def test_unusual_month_does_not_change_the_energy_split(self):
        readings = ocr_readings()
        usual = saved(run_audit(readings), "save_analysis")
        readings[4] = readings[4].model_copy(update={"kwh": readings[4].kwh * 5})
        unusual = saved(run_audit(readings), "save_analysis")
        self.assertEqual([row.month for row in unusual.monthlyBreakdown if row.isAnomaly], ["2025-05"])
        # May is a mild month, so the split without May has a little more heating and cooling.
        self.assertAlmostEqual(unusual.estimatedBaseload / usual.estimatedBaseload, 1, delta=0.01)
        self.assertAlmostEqual(unusual.baseloadPercent, usual.baseloadPercent, delta=3)
        self.assertAlmostEqual(
            unusual.baseloadPercent + unusual.heatingPercent + unusual.coolingPercent, 100, delta=0.2
        )


if __name__ == "__main__":
    unittest.main()
