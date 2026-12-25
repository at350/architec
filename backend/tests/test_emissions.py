import unittest

from backend.app.analytics.emissions import (
    GRID_LB_PER_MWH,
    _load_regions,
    electricity_tons,
    fuel_tons,
    nearest_grid_region,
)
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class EmissionsTests(unittest.TestCase):
    def test_grid_region_of_known_places(self):
        places = {
            "Chicago": (41.88, -87.63, "RFCW"),
            "New York City": (40.75, -73.99, "NYCW"),
            "Buffalo": (42.89, -78.88, "NYUP"),
            "Houston": (29.76, -95.37, "ERCT"),
            "Los Angeles": (34.05, -118.24, "CAMX"),
            "Honolulu": (21.31, -157.86, "HIOA"),
            "Anchorage": (61.22, -149.90, "AKGD"),
            "San Juan": (18.47, -66.11, "PRMS"),
        }
        for name, (lat, lng, region) in places.items():
            with self.subTest(name=name):
                self.assertEqual(nearest_grid_region(lat, lng), region)

    def test_each_region_has_an_emission_rate(self):
        self.assertEqual({region for _lat, _lng, region in _load_regions()}, set(GRID_LB_PER_MWH))

    def test_emissions_of_known_quantities(self):
        # 916.1 lb is 415.5 kg.
        self.assertAlmostEqual(electricity_tons(1000, "RFCW"), 0.4155, places=4)
        self.assertAlmostEqual(fuel_tons(1000), 5.311, places=3)

    def test_audit_shows_the_emissions(self):
        repository = run_audit(ocr_readings())
        analysis = saved(repository, "save_analysis")
        self.assertEqual(analysis.gridRegion, "RFCW")
        self.assertAlmostEqual(analysis.electricityEmissionsTons, electricity_tons(analysis.totalElectricity, "RFCW"), places=1)
        self.assertAlmostEqual(analysis.gasEmissionsTons, fuel_tons(analysis.totalGas), places=1)
        self.assertIn("Carbon emissions", saved(repository, "save_report").markdown)


if __name__ == "__main__":
    unittest.main()
