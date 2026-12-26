import unittest

from backend.app.pipeline import AuditInputError
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


def warnings_of(repository) -> list[str]:
    return repository.update_status.call_args.kwargs["warnings"]


class UnusualBillTests(unittest.TestCase):
    def test_bill_without_energy_does_not_change_the_yearly_total(self):
        readings = ocr_readings()
        full = saved(run_audit(readings), "save_analysis")
        empty = readings[4].model_copy(update={"kwh": 0, "therms": 0})
        repository = run_audit([*readings[:4], empty, *readings[5:]])
        self.assertAlmostEqual(saved(repository, "save_analysis").totalEnergy / full.totalEnergy, 1, delta=0.03)
        self.assertTrue(any("May 2025 show no energy use" in warning for warning in warnings_of(repository)))

    def test_audit_stops_if_no_bill_shows_energy(self):
        with self.assertRaises(AuditInputError):
            run_audit([reading.model_copy(update={"kwh": 0, "therms": 0}) for reading in ocr_readings()])

    def test_warns_about_an_impossible_floor_area(self):
        self.assertEqual(warnings_of(run_audit(ocr_readings())), [])
        for square_feet, text in ((1_000_000, "very low"), (500, "very high")):
            with self.subTest(square_feet=square_feet):
                warnings = warnings_of(run_audit(ocr_readings(), make_building(squareFeet=square_feet)))
                self.assertIn(text, warnings[0])

    def test_warns_if_no_bill_shows_electricity(self):
        gas_only = [reading.model_copy(update={"kwh": 0, "peak_kw": None}) for reading in ocr_readings()]
        self.assertTrue(any("show no electricity." in warning for warning in warnings_of(run_audit(gas_only))))


if __name__ == "__main__":
    unittest.main()
