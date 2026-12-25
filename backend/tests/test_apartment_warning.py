import unittest

from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import ocr_readings, run_audit


class ApartmentWarningTests(unittest.TestCase):
    def test_only_apartment_buildings_get_the_warning(self):
        for building_type, expected in (("multifamily", True), ("office", False)):
            with self.subTest(building_type=building_type):
                repository = run_audit(ocr_readings(), make_building(buildingType=building_type))
                warnings = repository.update_status.call_args.kwargs["warnings"]
                self.assertEqual(any("no apartment buildings" in warning for warning in warnings), expected)


if __name__ == "__main__":
    unittest.main()
