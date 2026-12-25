import unittest

from backend.app.analytics.anomaly import detect_anomalies
from backend.tests.factories import make_readings, make_weather


class AnomalyTests(unittest.TestCase):
    def test_no_readings(self):
        self.assertEqual(detect_anomalies([], []), [])

    def test_flags_the_month_with_unexplained_use(self):
        weather = make_weather()
        readings = make_readings(weather)
        # Small variations, so that the residuals are not all zero.
        for index, reading in enumerate(readings):
            reading.kwh *= 1 + (0.01 if index % 2 else -0.01)
        readings[3].kwh *= 1.8

        flagged = [signal.month for signal in detect_anomalies(readings, weather) if signal.flagged]

        # The outlier also moves the fit, so one more month can be flagged.
        self.assertIn("2025-04", flagged)
        self.assertLessEqual(len(flagged), 2)

    def test_missing_weather_does_not_flag(self):
        signals = detect_anomalies(make_readings(make_weather()), [])
        self.assertEqual(len(signals), 12)
        self.assertFalse(any(signal.flagged for signal in signals))


if __name__ == "__main__":
    unittest.main()
