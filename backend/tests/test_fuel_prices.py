import unittest

from backend.app.analytics.annual import cost_weight
from backend.app.analytics.costs import electric_gas_price_ratio, fill_missing_costs
from backend.app.schemas import OCRReading
from backend.app.services.ai_readings import parse_ai_readings
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


def bill(kwh, therms, cost, electric_cost=None, gas_cost=None, month="2025-01"):
    return OCRReading(
        month=month, kwh=kwh, therms=therms, cost=cost, electric_cost=electric_cost, gas_cost=gas_cost, source_document_id="bill"
    )


class FuelPriceTests(unittest.TestCase):
    def test_ratio_from_separate_costs(self):
        # $0.20 per kWh and $1.00 per therm.
        expected = (0.20 / 3.412) / (1.00 / 100)
        self.assertAlmostEqual(electric_gas_price_ratio([bill(1000, 100, 300, 200, 100)]), expected, places=2)
        self.assertAlmostEqual(electric_gas_price_ratio([bill(1000, 0, 200), bill(0, 100, 100)]), expected, places=2)

    def test_usual_ratio_when_the_bills_do_not_show_it(self):
        for bills in ([], [bill(1000, 100, 300)], [bill(1000, 0, 200)], [bill(1000, 100, 300, 299, 0.01)]):
            with self.subTest(bills=bills):
                self.assertEqual(electric_gas_price_ratio(bills), 4.0)

    def test_missing_cost_uses_the_prices_on_the_bills(self):
        bills = fill_missing_costs([bill(1000, 0, 200), bill(0, 100, 100), bill(0, 50, 0, month="2025-02")], [])
        self.assertAlmostEqual(bills[2].cost, 50, places=1)

    def test_audit_divides_the_cost_with_the_bill_prices(self):
        readings = [
            reading.model_copy(
                update={
                    "cost": round(reading.kwh * 0.2 + reading.therms, 2),
                    "electric_cost": round(reading.kwh * 0.2, 2),
                    "gas_cost": round(reading.therms, 2),
                }
            )
            for reading in ocr_readings()
        ]
        analysis = saved(run_audit(readings), "save_analysis")
        ratio = analysis.electricGasPriceRatio
        self.assertAlmostEqual(ratio, 5.86, places=1)
        per_weight = analysis.totalCost / cost_weight(analysis.totalElectricity, analysis.totalGas, ratio)
        self.assertAlmostEqual(cost_weight(1, 0, ratio) * per_weight, 0.2, places=3)

    def test_separate_bills_for_each_fuel(self):
        readings = []
        for reading in ocr_readings():
            readings.append(reading.model_copy(update={"therms": 0, "cost": reading.kwh * 0.2}))
            readings.append(reading.model_copy(update={"kwh": 0, "peak_kw": None, "cost": reading.therms}))
        analysis = saved(run_audit(readings), "save_analysis")
        self.assertAlmostEqual(analysis.electricGasPriceRatio, 5.86, places=1)

    def test_ai_reading_with_separate_costs(self):
        item = {"month": "2025-01", "kwh": 10, "therms": 5, "cost": 9, "electric_cost": "$4.00", "gas_cost": None}
        reading = parse_ai_readings({"readings": [item]}, "bill")[0][0]
        self.assertEqual((reading.electric_cost, reading.gas_cost), (4, None))


if __name__ == "__main__":
    unittest.main()
