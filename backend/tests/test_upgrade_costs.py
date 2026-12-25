from __future__ import annotations

import unittest

from backend.app.analytics.upgrade_costs import (
    COMMISSIONING_SHARES,
    demand_control_cost,
    lighting_cost,
    plug_control_cost,
    tuning_cost,
)


def limits(cost_range: str) -> tuple[float, float]:
    low, high = (float(part.strip("$").replace(",", "")) for part in cost_range.split("-"))
    return low, high


class UpgradeCostTests(unittest.TestCase):
    def test_small_building_does_not_get_the_cost_of_a_large_building(self):
        for lighting in ("led", "mixed", "fluorescent"):
            self.assertLess(limits(lighting_cost(lighting, 2000))[1], 6000)
        for measure in COMMISSIONING_SHARES:
            self.assertLess(limits(tuning_cost(measure, 2000))[1], 4000)
        self.assertLess(limits(plug_control_cost(2000))[1], 2000)
        self.assertLess(limits(demand_control_cost(1))[1], 10000)

    def test_commissioning_agrees_with_the_study_at_its_median_size(self):
        # The study gives $0.15 to $0.56 for each square foot in 2017 dollars, and a median size of 180,158 ft2.
        low, high = limits(tuning_cost("retro_commissioning", 180_158))
        inflation = 315.285 / 239.051
        self.assertAlmostEqual(low / 180_158 / inflation, 0.15, delta=0.05)
        self.assertAlmostEqual(high / 180_158 / inflation, 0.56, delta=0.15)

    def test_cost_increases_with_floor_area(self):
        areas = [1000, 5000, 20_000, 54_000, 100_000, 250_000, 430_000, 1_000_000]
        calculations = [lambda area, m=measure: tuning_cost(m, area) for measure in COMMISSIONING_SHARES]
        calculations += [lambda area, source=lighting: lighting_cost(source, area) for lighting in ("led", "mixed", "fluorescent")]
        calculations.append(plug_control_cost)
        for calculate in calculations:
            ranges = [limits(calculate(area)) for area in areas]
            for low, high in ranges:
                self.assertLess(low, high)
            for (low, high), (next_low, next_high) in zip(ranges, ranges[1:]):
                self.assertLess(low, next_low)
                self.assertLess(high, next_high)

    def test_led_building_pays_only_for_controls(self):
        led, mixed, fluorescent = (limits(lighting_cost(kind, 50_000)) for kind in ("led", "mixed", "fluorescent"))
        self.assertLess(led[1], mixed[1])
        self.assertLess(mixed[1], fluorescent[1])


if __name__ == "__main__":
    unittest.main()
