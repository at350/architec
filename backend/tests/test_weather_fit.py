import unittest

from backend.app.analytics.prism import fit_prism_series
from backend.tests.factories import make_weather
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class WeatherFitTests(unittest.TestCase):
    def fit(self, values):
        weather = make_weather()
        return fit_prism_series([(row.month, value, 1.0) for row, value in zip(weather, values)], weather)

    def test_constant_energy_use_agrees_with_the_model(self):
        # r_squared is 0 here, although the model is correct.
        self.assertAlmostEqual(self.fit([1000.0] * 12).cv_rmse, 0, places=3)

    def test_energy_use_that_the_weather_does_not_explain(self):
        self.assertGreater(self.fit([1000.0, 3000.0] * 6).cv_rmse, 0.25)

    def test_too_few_months_to_measure_it(self):
        self.assertIsNone(self.fit([1000.0, 1200.0, 900.0, 1100.0]).cv_rmse)

    def test_report_shows_the_difference(self):
        readings = ocr_readings()
        self.assertIn("Weather model: the typical difference", saved(run_audit(readings), "save_report").markdown)


if __name__ == "__main__":
    unittest.main()
