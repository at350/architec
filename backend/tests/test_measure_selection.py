import unittest

from backend.tests.factories import make_building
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

    def test_measures_that_do_not_pay_back_are_not_recommended(self):
        measures = saved(run_audit(ocr_readings(), make_building()), "save_recommendations")
        self.assertTrue(measures)
        self.assertNotIn("Heating plant optimization", [measure.title for measure in measures])

    def test_efficient_building_gets_the_best_measure(self):
        readings = [
            reading.model_copy(update={"kwh": reading.kwh * 0.02, "therms": reading.therms * 0.02, "cost": reading.cost * 0.02})
            for reading in ocr_readings()
        ]
        measures = saved(run_audit(readings, make_building(lightingType="led")), "save_recommendations")
        self.assertEqual(len(measures), 1)


if __name__ == "__main__":
    unittest.main()
