import unittest

from backend.app.analytics.costs import fill_missing_costs
from backend.app.schemas import OCRReading


def bill(month: str, kwh: float, therms: float, cost: float) -> OCRReading:
    return OCRReading(month=month, kwh=kwh, therms=therms, cost=cost, source_document_id=month)


class MissingCostTests(unittest.TestCase):
    def test_uses_the_prices_on_the_other_bills(self):
        warnings: list[str] = []
        bills = fill_missing_costs([bill("2025-01", 1000, 0, 200), bill("2025-02", 1500, 0, 0)], warnings)
        self.assertEqual([item.cost for item in bills], [200, 300])
        self.assertIn("February 2025", warnings[0])
        self.assertIn("your other bills", warnings[0])

    def test_uses_average_prices_when_no_bill_has_a_cost(self):
        warnings: list[str] = []
        bills = fill_missing_costs([bill("2025-01", 1000, 100, 0)], warnings)
        self.assertAlmostEqual(bills[0].cost, 134.1 + 105.58, delta=0.1)
        self.assertIn("U.S. average energy prices", warnings[0])

    def test_does_not_change_complete_bills_or_bills_without_energy(self):
        warnings: list[str] = []
        bills = [bill("2025-01", 1000, 0, 200), bill("2025-02", 0, 0, 0)]
        self.assertEqual(fill_missing_costs(bills, warnings), bills)
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
