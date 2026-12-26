import unittest
from unittest.mock import MagicMock, patch

from backend.app.analytics.annual import build_annual_months, missing_calendar_months
from backend.app.analytics.financials import build_financial_projection
from backend.app.analytics.peer import PeerClusterService
from backend.app.config import DATA_DIR
from backend.app.ai_budget import AIBudgetReached
from backend.app.pipeline import UNEXPECTED_FAILURE, AuditPipeline
from backend.app.schemas import ECMRecommendation, OCRReading
from backend.app.services.reasoning import ReasoningService, _apply_savings_cap, _limit_total_savings, _round_savings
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


def run_audit(readings: list[OCRReading], building=None, weather_features=None):
    """Run the full pipeline without network, database or AI. Return the mock repository."""
    repository = MagicMock()
    repository.get_building.return_value = building or make_building()
    repository.list_documents.return_value = [MagicMock()]
    ocr = MagicMock()
    ocr.extract.return_value.readings = readings
    weather = WeatherService()
    pipeline = AuditPipeline(
        repository, ocr, weather, ReasoningService("", ""),
        PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv"),
    )
    with patch.object(weather, "build_monthly_features", return_value=weather_features or make_weather()):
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

    def test_savings_total_is_the_sum_of_the_measures(self):
        def total(repository) -> float:
            return sum(item.estimated_savings_usd for item in saved(repository, "save_recommendations"))

        self.assertEqual(self.analysis.annualSavingsOpportunity, total(self.repository))
        self.assertIn(f"${total(self.repository):,.0f}", saved(self.repository, "save_report").markdown)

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

    def test_audit_without_bills_stops(self):
        repository = MagicMock()
        repository.get_building.return_value = make_building()
        repository.list_documents.return_value = []
        pipeline = AuditPipeline(repository, MagicMock(), MagicMock(), MagicMock(), MagicMock())
        with self.assertRaisesRegex(RuntimeError, "one utility bill"):
            pipeline.run("audit-1")
        repository.save_normalized_readings.assert_not_called()
        self.assertEqual(repository.update_status.call_args.kwargs["status"], "failed")

    def failure_text(self, ocr: MagicMock, error: type[Exception] = RuntimeError) -> str:
        repository = MagicMock()
        repository.get_building.return_value = make_building()
        repository.list_documents.return_value = [MagicMock(mime_type="image/png", filename="bill.png")]
        repository.storage_service.restore_file.side_effect = lambda document: document
        pipeline = AuditPipeline(repository, ocr, MagicMock(), MagicMock(), MagicMock())
        with self.assertRaises(error):
            pipeline.run("audit-1")
        return repository.update_status.call_args.kwargs["error"]

    def test_visitor_sees_that_the_ai_limit_is_reached(self):
        ocr = MagicMock()
        ocr.extract.side_effect = AIBudgetReached()
        self.assertIn("AI limit for this month", self.failure_text(ocr, AIBudgetReached))

    def test_visitor_does_not_see_server_details(self):
        ocr = MagicMock()
        ocr.extract.side_effect = RuntimeError('{"error": {"message": "API key not valid"}}')
        with self.assertLogs("backend.app.pipeline", "ERROR") as logs:
            self.assertEqual(self.failure_text(ocr), UNEXPECTED_FAILURE)
        self.assertIn("API key not valid", logs.output[0])

    def test_unreadable_images_give_an_instruction(self):
        ocr = MagicMock()
        ocr.extract.return_value.readings = []
        text = self.failure_text(ocr)
        self.assertIn("PDF bills", text)
        self.assertNotIn("ANTHROPIC", text)


class SeparateBillTests(unittest.TestCase):
    def split_bills(self) -> list[OCRReading]:
        bills = []
        for reading in ocr_readings():
            gas_cost = round(reading.therms, 2)
            bills.append(reading.model_copy(update={"therms": 0, "cost": reading.cost - gas_cost}))
            bills.append(
                reading.model_copy(
                    update={"kwh": 0, "peak_kw": None, "cost": gas_cost, "confidence": 0.8, "source_document_id": "gas"}
                )
            )
        return bills

    def test_separate_bills_give_the_same_result_as_combined_bills(self):
        combined = saved(run_audit(ocr_readings()), "save_analysis")
        separate = saved(run_audit(self.split_bills()), "save_analysis")
        for field in ("totalElectricity", "totalGas", "totalCost", "siteEUI", "loadFactor", "peerPercentile"):
            self.assertAlmostEqual(getattr(separate, field), getattr(combined, field), delta=0.2, msg=field)

    def test_merged_month_keeps_sources_and_lowest_confidence(self):
        month = saved(run_audit(self.split_bills()), "save_normalized_readings")[0]
        self.assertEqual(month.source_document_ids, ["doc-2025-01", "gas"])
        self.assertEqual((month.confidence, month.peak_kw), (0.8, 40.0))

    def test_combined_bill_is_not_added_to_a_separate_bill(self):
        readings = ocr_readings()
        readings.append(readings[0].model_copy(update={"kwh": 0}))
        month = saved(run_audit(readings), "save_normalized_readings")[0]
        self.assertEqual(month.cost, readings[0].cost)
        self.assertGreater(month.kwh, 0)

    def test_warns_about_a_missing_gas_bill(self):
        warnings = run_audit(self.split_bills()[:-1]).update_status.call_args.kwargs["warnings"]
        self.assertTrue(any("no gas use for December 2025" in warning for warning in warnings))


class PartialYearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = saved(run_audit(ocr_readings()), "save_analysis")

    def test_missing_month_window(self):
        self.assertEqual(missing_calendar_months(["2024-11", "2024-12", "2025-02"])[0], "2024-03")
        self.assertIn("2025-01", missing_calendar_months(["2024-11", "2024-12", "2025-02"]))
        self.assertEqual(missing_calendar_months([f"2025-{month:02d}" for month in range(1, 13)]), [])

    def test_partial_year_gives_yearly_results(self):
        for months in (slice(0, 6), slice(6, 12), slice(0, 11)):
            with self.subTest(months=months):
                partial = saved(run_audit(ocr_readings()[months]), "save_analysis")
                self.assertAlmostEqual(partial.siteEUI / self.full.siteEUI, 1, delta=0.1)
                self.assertAlmostEqual(partial.totalCost / self.full.totalCost, 1, delta=0.1)
                self.assertAlmostEqual(partial.peerPercentile, self.full.peerPercentile, delta=5)

    def test_partial_year_shows_only_billed_months(self):
        repository = run_audit(ocr_readings()[:6])
        self.assertEqual(len(saved(repository, "save_analysis").monthlyBreakdown), 6)
        self.assertIn("6 of 12", repository.update_status.call_args.kwargs["warnings"][0])

    def test_few_months_use_the_mean(self):
        readings = ocr_readings()[:3]
        analysis = saved(run_audit(readings), "save_analysis")
        self.assertAlmostEqual(analysis.totalElectricity, sum(reading.kwh for reading in readings) * 4, delta=1)

    def test_estimate_is_never_above_the_highest_bill(self):
        # Winter bills give almost no information about cooling.
        weather = make_weather()
        readings = make_readings(weather)[:4] + make_readings(weather)[10:]
        for index, reading in enumerate(readings):
            reading.kwh *= 1 + (0.05 if index % 2 else -0.05)
        annual = build_annual_months(readings, weather, set())
        highest = max(reading.kwh for reading in readings)
        self.assertEqual(len(annual), 12)
        self.assertTrue(all(0 <= row.kwh <= highest + 0.01 for row in annual))

    def test_two_years_of_bills_give_one_year(self):
        readings = ocr_readings()
        previous = [
            reading.model_copy(update={"month": reading.month.replace("2025", "2024"), "kwh": reading.kwh * 1.2})
            for reading in readings
        ]
        analysis = saved(run_audit(previous + readings), "save_analysis")
        self.assertAlmostEqual(analysis.totalElectricity, self.full.totalElectricity * 1.1, delta=1)
        self.assertAlmostEqual(analysis.totalGas, self.full.totalGas, delta=1)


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

    def test_savings_of_all_measures_stay_below_the_limit(self):
        measures = [
            ECMRecommendation(
                recommendation_id="r", title="t", description="d", rationale="r", estimated_cost_range="$10,000",
                estimated_savings_kwh=1000, estimated_savings_therms=100, estimated_savings_usd=savings,
                simple_payback_years=None, npv_10y=0, implementation_complexity="Low", priority=1,
            )
            for savings in (3000, 1000)
        ]
        limited = _limit_total_savings(measures, 2000)
        self.assertEqual([item.estimated_savings_usd for item in limited], [1500, 500])
        self.assertEqual((limited[0].estimated_savings_kwh, limited[0].estimated_savings_therms), (500, 50))
        self.assertEqual(_limit_total_savings(measures, 5000), measures)

    def test_small_savings_are_not_rounded_to_zero(self):
        for value, expected in ((0, 0), (4.4, 4), (42, 42), (187, 190), (1234, 1200), (25460, 25000), (783499, 780000)):
            with self.subTest(value=value):
                self.assertEqual(_round_savings(value), expected)

    def test_savings_cap_scales_energy_and_money_together(self):
        self.assertEqual(_apply_savings_cap(1000, 100, 20000, 10000), (500, 50, 10000))
        self.assertEqual(_apply_savings_cap(1000, 100, 0, 10000), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
