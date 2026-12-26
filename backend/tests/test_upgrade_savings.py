import unittest

from backend.app.analytics.interaction import MeasureSavings, remove_overlap
from backend.app.analytics.upgrade_savings import MAX_VENTILATION_SHARE, lighting_savings, ventilation_savings
from backend.app.services.reasoning import _build_candidate_measures
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved

SYSTEMS = ("packaged_rtu", "chiller_boiler", "vav", "vrf", "split", "unknown")
BUILDING_TYPES = ("office", "university", "lab", "retail", "multifamily", "hospital", "k12_school", "warehouse", "other")


class UpgradeShareTests(unittest.TestCase):
    def test_each_answer_of_the_form_has_savings(self):
        for building_type in BUILDING_TYPES:
            for system in SYSTEMS:
                for area in (5_000, 80_000, 500_000):
                    building = make_building(buildingType=building_type, hvacType=system, squareFeet=area)
                    with self.subTest(building_type=building_type, system=system, area=area):
                        electric, fuel = lighting_savings(building)
                        self.assertTrue(0 < electric < 0.25)
                        self.assertTrue(-0.2 < fuel <= 0)
                        electric, fuel = ventilation_savings(building)
                        self.assertTrue(0 <= electric < 0.25)
                        self.assertTrue(-0.05 < fuel < 0.4)

    def test_old_lamps_save_more_than_led(self):
        led, mixed, fluorescent = (
            lighting_savings(make_building(lightingType=kind))[0] for kind in ("led", "mixed", "fluorescent")
        )
        self.assertLess(led, mixed)
        self.assertLess(mixed, fluorescent)

    def test_building_that_is_always_open_saves_less_ventilation(self):
        always, usual = (ventilation_savings(make_building(operatingHours=hours)) for hours in (168, 50))
        self.assertLess(always[0], usual[0])
        self.assertLess(always[1], usual[1])


class UpgradeCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        audit = run_audit(ocr_readings())
        cls.peer = saved(audit, "save_peer_assignment")
        # A large building, so that the savings are not rounded.
        analysis = saved(audit, "save_analysis")
        cls.analysis = analysis.model_copy(
            update={"totalElectricity": 1_000_000, "totalGas": 30_000, "totalCost": 180_000, "heatingPercent": 35}
        )

        # Much gas, so that the heating upgrades pay back.
        cls.heated = cls.analysis.model_copy(update={"totalGas": 200_000, "totalCost": 350_000})

    def candidates(self, analysis=None, **building):
        building = make_building(**{"squareFeet": 80_000, "yearBuilt": 1960, **building})
        measures = _build_candidate_measures(building, analysis or self.analysis, self.peer, [], [])
        return {measure.key: measure for measure in measures}

    def test_no_upgrade_for_equipment_that_the_system_does_not_have(self):
        for system in SYSTEMS:
            measures = self.candidates(self.heated, hvacType=system)
            with self.subTest(system=system):
                self.assertEqual("steam_distribution" in measures, system in {"chiller_boiler", "vav", "unknown"})
                self.assertEqual("ventilation_scheduling" in measures, system != "split")
                title = measures["cooling_plant_optimization"].title
                self.assertEqual("plant" in title, system in {"chiller_boiler", "vav", "unknown"})

    def test_steam_bills_keep_the_steam_upgrade(self):
        analysis = self.heated.model_copy(update={"fuelMix": {"steam": 1.0}})
        self.assertIn("steam_distribution", self.candidates(analysis, hvacType="packaged_rtu"))

    def test_lighting_savings_include_the_cost_of_more_heating(self):
        lighting = self.candidates()["lighting_controls"]
        self.assertGreater(lighting.estimated_savings_kwh, 0)
        self.assertLess(lighting.estimated_savings_therms, 0)
        no_gas = self.candidates(self.analysis.model_copy(update={"totalGas": 0}))["lighting_controls"]
        self.assertEqual(no_gas.estimated_savings_therms, 0)

    def test_ventilation_savings_stay_below_the_measured_projects(self):
        saving = self.candidates(hvacType="vav")["ventilation_scheduling"].estimated_savings_usd
        self.assertAlmostEqual(saving / self.analysis.totalCost, MAX_VENTILATION_SHARE, delta=0.005)

    def test_overlap_keeps_the_extra_heating(self):
        first = MeasureSavings(("whole_building",), 100_000, 0, 15_000)
        lighting = MeasureSavings(("lighting",), 100_000, -1_000, 14_000)
        _, result = remove_overlap([first, lighting], self.analysis)
        self.assertAlmostEqual(result.therms / lighting.therms, result.kwh / lighting.kwh)
        self.assertAlmostEqual(result.usd / lighting.usd, result.kwh / lighting.kwh)


if __name__ == "__main__":
    unittest.main()
