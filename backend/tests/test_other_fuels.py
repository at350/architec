import unittest

from backend.app.analytics.costs import fill_missing_costs
from backend.app.analytics.emissions import fuel_tons
from backend.app.analytics.fuels import fuel_mix, spread_deliveries
from backend.app.analytics.source_energy import source_kbtu
from backend.app.schemas import NormalizedUtilityReading
from backend.app.services.ai_readings import parse_ai_readings
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved
from backend.tests.test_corrected_readings import rerun


def read(**item):
    return parse_ai_readings({"readings": [item]}, "bill")[0][0]


def oil(month, gallons, cost):
    return read(month=month, fuel_oil_gallons=gallons, cost=cost)


def electric_bills():
    return [reading.model_copy(update={"therms": 0, "cost": reading.kwh * 0.15}) for reading in ocr_readings()]


class OtherFuelTests(unittest.TestCase):
    def test_reads_the_units_of_each_fuel(self):
        self.assertAlmostEqual(oil("2025-01", 100, 400).therms, 138)
        self.assertAlmostEqual(read(month="2025-01", propane_gallons="1,000", cost=9).therms, 920)
        steam = read(month="2025-01", kwh=5, therms=10, steam_thousand_pounds=10, cost=9)
        self.assertAlmostEqual(steam.therms, 129.4)
        self.assertEqual(steam.other_fuels, {"steam": 119.4})

    def test_gas_and_electric_bills_do_not_change(self):
        reading = read(month="2025-01", kwh=5, therms=10, cost=9)
        self.assertEqual((reading.therms, reading.other_fuels), (10, {}))
        self.assertIsNone(saved(run_audit(ocr_readings()), "save_analysis").fuelMix)

    def test_deliveries_are_divided_by_the_heating_need(self):
        delivery = NormalizedUtilityReading(month="2025-01", therms=1000, cost=3000, other_fuels={"fuel_oil": 1000})
        months = [f"2025-{month:02d}" for month in range(1, 13)]
        parts = spread_deliveries([delivery, delivery], months, 41.9, -87.6)
        self.assertEqual([part.month for part in parts], months)
        # The second bill is a copy, so the audit must not count it.
        self.assertAlmostEqual(sum(part.therms for part in parts), 1000, delta=0.1)
        self.assertAlmostEqual(sum(part.cost for part in parts), 3000, delta=0.1)
        self.assertGreater(parts[0].therms, 10 * parts[6].therms)
        self.assertGreater(parts[6].therms, 0)

    def test_audit_with_electric_bills_and_oil_deliveries(self):
        deliveries = [oil("2024-12", 1000, 4000), oil("2025-02", 1500, 6000), oil("2025-02", 500, 2000)]
        repository = run_audit(electric_bills() + deliveries)
        analysis = saved(repository, "save_analysis")
        self.assertEqual(len(analysis.monthlyBreakdown), 12)
        self.assertAlmostEqual(analysis.totalGas, 3000 * 1.38, delta=1)
        self.assertAlmostEqual(analysis.totalCost, sum(bill.cost for bill in electric_bills()) + 12000, delta=1)
        self.assertEqual(analysis.fuelMix, {"gas": 0, "fuel_oil": 1})
        self.assertAlmostEqual(analysis.gasEmissionsTons, 3000 * 1.38 * 7.4203 / 1000, delta=0.1)
        warnings = repository.update_status.call_args.kwargs["warnings"]
        self.assertTrue(any("show deliveries" in warning for warning in warnings))
        self.assertFalse(any("no fuel use" in warning for warning in warnings))

    def test_audit_with_only_oil_deliveries_uses_a_full_year(self):
        analysis = saved(run_audit([oil("2025-01", 1000, 4000), oil("2025-11", 1000, 4000)]), "save_analysis")
        self.assertEqual(len(analysis.monthlyBreakdown), 12)
        self.assertAlmostEqual(analysis.totalGas, 2760, delta=1)

    def test_a_new_calculation_from_saved_readings_gives_the_same_result(self):
        for bills in (electric_bills() + [oil("2025-02", 2000, 8000)], [oil("2025-01", 1000, 4000)]):
            with self.subTest(bills=len(bills)):
                first = run_audit(bills)
                second, _ocr = rerun(saved(first, "save_normalized_readings"))
                self.assertAlmostEqual(
                    saved(second, "save_analysis").totalGas, saved(first, "save_analysis").totalGas, delta=0.5
                )

    def test_gas_and_steam_bills_for_the_same_month_are_added(self):
        steam = [read(month=bill.month, steam_thousand_pounds=10, cost=200) for bill in ocr_readings()]
        gas_therms = sum(bill.therms for bill in ocr_readings())
        analysis = saved(run_audit(ocr_readings() + steam), "save_analysis")
        self.assertAlmostEqual(analysis.totalGas, gas_therms + 12 * 119.4, delta=1)
        self.assertAlmostEqual(analysis.fuelMix["steam"], 12 * 119.4 / analysis.totalGas, places=2)

    def test_missing_cost_uses_the_published_price_of_the_fuel(self):
        warnings = []
        bills = fill_missing_costs(
            [
                read(month="2025-01", kwh=1000, cost=200),
                oil("2025-01", 100, None),
                read(month="2025-02", propane_gallons=100),
                read(month="2025-03", steam_thousand_pounds=10),
            ],
            warnings,
        )
        # $20.07, $17.96 and $14.11 per million Btu.
        self.assertAlmostEqual(bills[1].cost, 13.8 * 20.07, delta=0.1)
        self.assertAlmostEqual(bills[2].cost, 9.2 * 17.96, delta=0.1)
        self.assertAlmostEqual(bills[3].cost, 11.94 * 14.11, delta=0.1)
        self.assertEqual(len(warnings), 3)
        self.assertIn("fuel oil bills for January 2025. The cost is an estimate", warnings[0])
        self.assertIn("2018 (U.S. Energy Information Administration)", warnings[2])

    def test_missing_cost_uses_the_price_on_the_other_bills_of_the_same_fuel(self):
        warnings = []
        bills = fill_missing_costs([oil("2025-01", 100, 500), oil("2025-03", 200, None)], warnings)
        self.assertAlmostEqual(bills[1].cost, 1000, delta=0.1)
        self.assertIn("the prices on your other bills", warnings[0])

    def test_oil_price_does_not_change_the_estimate_for_electricity(self):
        bills = fill_missing_costs(
            [read(month="2025-01", kwh=1000, cost=200), oil("2025-01", 100, 5000), read(month="2025-02", kwh=500)], []
        )
        self.assertAlmostEqual(bills[2].cost, 100, delta=0.1)

    def test_missing_cost_of_a_bill_with_two_fuels(self):
        warnings = []
        bills = fill_missing_costs(
            [read(month="2025-01", kwh=1000, cost=200), read(month="2025-02", kwh=500, steam_thousand_pounds=10)], warnings
        )
        self.assertAlmostEqual(bills[1].cost, 100 + 11.94 * 14.11, delta=0.2)
        self.assertEqual(len(warnings), 2)

    def test_mix_changes_emissions_and_source_energy(self):
        mix = {"gas": 0.5, "fuel_oil": 0.5}
        self.assertAlmostEqual(fuel_tons(1000, mix), (5.3115 + 7.4203) / 2, places=3)
        self.assertAlmostEqual(source_kbtu(0, 100, mix), 10000 * 1.03)

    def test_mix_after_a_visitor_decreased_the_total(self):
        self.assertEqual(
            fuel_mix([NormalizedUtilityReading(month="2025-01", therms=50, other_fuels={"steam": 100})]), {"gas": 0, "steam": 1}
        )


if __name__ == "__main__":
    unittest.main()
