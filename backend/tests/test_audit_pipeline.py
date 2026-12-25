import unittest
from unittest.mock import MagicMock, patch

from backend.app.analytics.financials import build_financial_projection
from backend.app.analytics.peer import PeerClusterService
from backend.app.config import DATA_DIR
from backend.app.pipeline import AuditPipeline
from backend.app.schemas import ECMRecommendation, OCRReading
from backend.app.services.reasoning import ReasoningService, _apply_savings_cap
from backend.app.services.weather import WeatherService
from backend.tests.factories import (
    BASE_TEMP_F,
    ELECTRIC_BASE,
    GAS_BASE,
    make_building,
    make_readings,
    make_weather,
)


def ocr_readings() -> list[OCRReading]:
    return [
        OCRReading(
            month=reading.month, kwh=reading.kwh, therms=reading.therms, peak_kw=reading.peak_kw, cost=reading.cost,
            confidence=reading.confidence, source_document_id=reading.source_document_ids[0],
        )
        for reading in make_readings(make_weather())
    ]


def run_audit(readings: list[OCRReading], building=None):
    """Run the full pipeline without network, database or AI. Return the mock repository."""
    repository = MagicMock()
    repository.get_building.return_value = building or make_building()
    repository.list_documents.return_value = [MagicMock()] if readings else []
    ocr = MagicMock()
    ocr.extract.return_value.readings = readings
    weather = WeatherService()
    pipeline = AuditPipeline(
        repository, ocr, weather, ReasoningService("", ""),
        PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv"),
    )
    with patch.object(weather, "build_monthly_features", return_value=make_weather()):
        pipeline.run("audit-1")
    return repository


def saved(repository, name: str):
    return getattr(repository, name).call_args.args[1]


class AuditPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readings = ocr_readings()
        cls.repository = run_audit(cls.readings)
        cls.analysis = saved(cls.repository, "save_analysis")

    def test_totals_and_site_eui(self):
        kwh = sum(reading.kwh for reading in self.readings)
        therms = sum(reading.therms for reading in self.readings)
        energy = kwh * 3.412 + therms * 100
        self.assertAlmostEqual(self.analysis.totalElectricity, kwh, delta=0.1)
        self.assertAlmostEqual(self.analysis.totalGas, therms, delta=0.1)
        self.assertAlmostEqual(self.analysis.totalEnergy, energy, delta=5)
        self.assertAlmostEqual(self.analysis.siteEUI, energy / 10000, delta=0.01)

    def test_end_use_split_matches_known_loads(self):
        baseload = 12 * (ELECTRIC_BASE + GAS_BASE) / self.analysis.totalEnergy * 100
        cooling = (self.analysis.totalElectricity * 3.412 - 12 * ELECTRIC_BASE) / self.analysis.totalEnergy * 100
        heating = (self.analysis.totalGas * 100 - 12 * GAS_BASE) / self.analysis.totalEnergy * 100
        self.assertAlmostEqual(self.analysis.baseloadPercent, baseload, delta=0.2)
        self.assertAlmostEqual(self.analysis.coolingPercent, cooling, delta=0.2)
        self.assertAlmostEqual(self.analysis.heatingPercent, heating, delta=0.2)

    def test_energy_model_fits_clean_bills(self):
        self.assertEqual(self.analysis.prism.base_temperature_f, BASE_TEMP_F)
        self.assertGreater(self.analysis.prism.r_squared, 0.999)

    def test_peak_month_and_load_factor(self):
        self.assertEqual(self.analysis.peakMonth, "2025-01")
        self.assertAlmostEqual(self.analysis.loadFactor, self.analysis.totalElectricity / 8760 / 40, delta=0.001)

    def test_savings_stay_below_annual_cost(self):
        self.assertGreater(self.analysis.annualSavingsOpportunity, 0)
        self.assertLessEqual(self.analysis.annualSavingsOpportunity, self.analysis.totalCost * 0.30 + 0.01)

    def test_recommendations_have_matching_financials(self):
        recommendations = saved(self.repository, "save_recommendations")
        financials = saved(self.repository, "save_financials")
        self.assertEqual(len(recommendations), 4)
        self.assertEqual(
            [item.recommendation_id for item in recommendations], [item.recommendation_id for item in financials]
        )
        for recommendation, projection in zip(recommendations, financials):
            self.assertGreaterEqual(recommendation.estimated_savings_usd, 0)
            self.assertEqual(recommendation.npv_10y, projection.npv_10y)

    def test_audit_completes_with_a_report(self):
        status = self.repository.update_status.call_args.kwargs
        self.assertEqual((status["status"], status["progress"]), ("completed", 100))
        self.assertTrue(saved(self.repository, "save_report").markdown.strip())

    def test_low_confidence_needs_review(self):
        readings = ocr_readings()
        readings[0].confidence = 0.4
        status = run_audit(readings).update_status.call_args.kwargs
        self.assertEqual(status["status"], "needs_review")

    def test_duplicate_month_keeps_highest_confidence(self):
        readings = ocr_readings()
        readings.append(readings[0].model_copy(update={"kwh": 1, "confidence": 0.6}))
        normalized = saved(run_audit(readings), "save_normalized_readings")
        self.assertEqual(len(normalized), 12)
        self.assertGreater(normalized[0].kwh, 1)

    def test_audit_without_files_uses_demo_readings(self):
        status = run_audit([]).update_status.call_args.kwargs
        self.assertTrue(any("Demo readings" in warning for warning in status["warnings"]))


class FinancialTests(unittest.TestCase):
    def project(self, cost_range: str, savings: float, **rates):
        recommendation = ECMRecommendation(
            recommendation_id="r", title="t", description="d", rationale="r", estimated_cost_range=cost_range,
            estimated_savings_kwh=0, estimated_savings_therms=0, estimated_savings_usd=savings,
            simple_payback_years=None, npv_10y=0, implementation_complexity="Low", priority=1,
        )
        return build_financial_projection(recommendation, **rates)

    def test_uses_middle_of_cost_range(self):
        projection = self.project("$10,000-$20,000", 5000, discount_rate=0, escalation_rate=0)
        self.assertEqual(projection.simple_payback_years, 3)
        self.assertEqual(projection.cumulative_savings_10y, 50000)
        self.assertEqual(projection.npv_10y, 35000)

    def test_discount_decreases_net_present_value(self):
        projection = self.project("$10,000", 5000, discount_rate=0.08, escalation_rate=0)
        self.assertAlmostEqual(projection.npv_10y, 5000 * 6.71008 - 10000, delta=1)

    def test_no_savings_has_no_payback(self):
        projection = self.project("$10,000", 0)
        self.assertIsNone(projection.simple_payback_years)
        self.assertEqual(projection.npv_10y, -10000)

    def test_savings_cap_scales_energy_and_money_together(self):
        self.assertEqual(_apply_savings_cap(1000, 100, 20000, 10000), (500, 50, 10000))
        self.assertEqual(_apply_savings_cap(1000, 100, 0, 10000), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
