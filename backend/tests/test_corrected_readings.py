import unittest
from unittest.mock import MagicMock, patch

from backend.app.analytics.peer import PeerClusterService
from backend.app.config import DATA_DIR
from backend.app.pipeline import AuditPipeline
from backend.app.services.reasoning import ReasoningService
from backend.app.services.weather import WeatherService
from backend.tests.factories import make_building, make_readings, make_weather
from backend.tests.test_audit_pipeline import saved


def rerun(readings):
    """Run the pipeline from corrected readings. Return the mock repository and the mock bill reader."""
    repository = MagicMock()
    repository.get_building.return_value = make_building()
    repository.list_normalized_readings.return_value = readings
    ocr = MagicMock()
    weather = WeatherService()
    pipeline = AuditPipeline(
        repository, ocr, weather, ReasoningService("", ""),
        PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv"),
    )
    with patch.object(weather, "build_monthly_features", return_value=make_weather()):
        pipeline.rerun_from_review("audit-1")
    return repository, ocr


class CorrectedReadingTests(unittest.TestCase):
    def test_results_use_the_corrections(self):
        readings = make_readings(make_weather())
        original = sum(reading.kwh for reading in readings)
        readings[0] = readings[0].model_copy(update={"kwh": readings[0].kwh + 5000, "confidence": 0.3})
        repository, ocr = rerun(readings)
        ocr.extract.assert_not_called()
        repository.save_raw_readings.assert_not_called()
        self.assertAlmostEqual(saved(repository, "save_analysis").totalElectricity, original + 5000, delta=0.1)
        # The visitor examined the values, so the audit does not ask for a second review.
        self.assertEqual(repository.update_status.call_args.kwargs["status"], "completed")

    def test_separate_electricity_and_gas_values_are_added(self):
        readings = []
        for reading in make_readings(make_weather()):
            readings.append(reading.model_copy(update={"therms": 0}))
            readings.append(reading.model_copy(update={"kwh": 0, "peak_kw": None}))
        repository, _ocr = rerun(list(reversed(readings)))
        normalized = saved(repository, "save_normalized_readings")
        self.assertEqual([reading.month for reading in normalized], [f"2025-{month:02d}" for month in range(1, 13)])
        self.assertTrue(all(reading.kwh > 0 and reading.therms > 0 for reading in normalized))

    def test_missing_cost_gets_an_estimate(self):
        readings = make_readings(make_weather())
        cost = readings[3].cost
        readings[3] = readings[3].model_copy(update={"cost": 0})
        repository, _ocr = rerun(readings)
        self.assertAlmostEqual(saved(repository, "save_normalized_readings")[3].cost, cost, delta=cost * 0.2)

    def test_incorrect_values_give_an_instruction(self):
        reading = make_readings(make_weather())[0]
        for change, text in (({"month": "January"}, "YYYY-MM"), ({"kwh": 0, "therms": 0}, "one month")):
            with self.subTest(change=change), self.assertRaisesRegex(RuntimeError, text):
                rerun([reading.model_copy(update=change)])


if __name__ == "__main__":
    unittest.main()
