import unittest

from backend.tests.factories import make_weather
from backend.tests.test_audit_pipeline import ocr_readings, run_audit


class WeatherWarningTests(unittest.TestCase):
    def test_warns_when_the_weather_is_an_average(self):
        weather = make_weather()
        self.assertEqual(run_audit(ocr_readings()).update_status.call_args.kwargs["warnings"], [])
        weather[0].source = "climate_normals"
        status = run_audit(ocr_readings(), weather_features=weather).update_status.call_args.kwargs
        self.assertIn("30-year average weather", status["warnings"][0])


if __name__ == "__main__":
    unittest.main()
