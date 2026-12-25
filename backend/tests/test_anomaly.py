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

        self.assertEqual(flagged, ["2025-04"])

    def test_very_large_error_does_not_flag_correct_months(self):
        weather = make_weather()
        for index in (0, 6, 11):
            with self.subTest(month=index + 1):
                readings = make_readings(weather)
                readings[index].therms *= 100
                readings[index].kwh *= 100
                flagged = [signal.month for signal in detect_anomalies(readings, weather) if signal.flagged]
                self.assertEqual(flagged, [readings[index].month])

    def test_usual_variation_is_not_flagged(self):
        weather = make_weather()
        readings = make_readings(weather)
        for index, reading in enumerate(readings):
            reading.kwh *= 1 + 0.03 * (-1) ** index
        self.assertFalse(any(signal.flagged for signal in detect_anomalies(readings, weather)))

    def test_missing_weather_does_not_flag(self):
        signals = detect_anomalies(make_readings(make_weather()), [])
        self.assertEqual(len(signals), 12)
        self.assertFalse(any(signal.flagged for signal in signals))


if __name__ == "__main__":
    unittest.main()
