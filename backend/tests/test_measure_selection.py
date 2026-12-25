import unittest

from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class MeasureSelectionTests(unittest.TestCase):
    def test_gas_only_building_gets_no_electric_measures(self):
        readings = [reading.model_copy(update={"kwh": 0, "peak_kw": None}) for reading in ocr_readings()]
        # A larger building, so that the savings are not rounded to zero.
        readings = [reading.model_copy(update={"therms": reading.therms * 50, "cost": reading.cost * 50}) for reading in readings]
        measures = saved(run_audit(readings), "save_recommendations")
        self.assertTrue(measures)
        for measure in measures:
            with self.subTest(measure=measure.title):
                self.assertGreater(measure.estimated_savings_usd, 0)
                self.assertGreater(measure.estimated_savings_therms, 0)


if __name__ == "__main__":
    unittest.main()
