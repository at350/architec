import unittest

from pydantic import ValidationError

from backend.app.schemas import CreateAuditRequest
from backend.tests.factories import make_building


def create(**values) -> CreateAuditRequest:
    return CreateAuditRequest(building={**make_building().model_dump(), **values})


class BuildingLimitTests(unittest.TestCase):
    def test_accepts_usual_buildings(self):
        for values in ({}, {"lat": 21.3, "lng": -157.9}, {"lat": 64.8, "lng": -147.7}, {"operatingHours": 168}):
            with self.subTest(values=values):
                create(**values)

    def test_refuses_impossible_buildings(self):
        for values in (
            {"squareFeet": 0}, {"squareFeet": -500}, {"floors": 0}, {"operatingHours": 0}, {"operatingHours": 200},
            {"lat": 0, "lng": 0}, {"lat": 48.9, "lng": 2.4}, {"yearBuilt": 1500}, {"occupancy": 150},
        ):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                create(**values)


if __name__ == "__main__":
    unittest.main()
