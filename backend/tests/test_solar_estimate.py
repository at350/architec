import unittest

from backend.app.services.solar import PANEL_AREA_M2, SolarOverlayBuilder
from backend.tests.factories import make_building


class SolarEstimateTest(unittest.TestCase):
    def test_output_agrees_with_the_panels(self) -> None:
        solar = SolarOverlayBuilder.build(make_building(squareFeet=20000, floors=2))
        stats = solar.roofStats
        self.assertEqual(solar.source, "estimate")
        self.assertLessEqual(stats["maxArrayPanelsCount"] * PANEL_AREA_M2, stats["areaMeters2"])
        kwh_per_panel = stats["estimatedAnnualKwh"] / stats["maxArrayPanelsCount"]
        self.assertAlmostEqual(kwh_per_panel, 0.375 * stats["maxSunshineHoursPerYear"] * 0.82, delta=1)


if __name__ == "__main__":
    unittest.main()
