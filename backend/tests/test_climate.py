import unittest
from unittest.mock import patch

from backend.app.analytics.climate import nearest_climate_normals, nearest_climate_zone
from backend.app.services.weather import WeatherService
from backend.tests.factories import make_building

CITIES = {
    # city: (lat, lng, January °F, July °F)
    "Chicago": (41.88, -87.63, 26, 76),
    "Phoenix": (33.45, -112.07, 57, 95),
    "Seattle": (47.61, -122.33, 43, 67),
    "Miami": (25.77, -80.19, 69, 84),
    "Honolulu": (21.31, -157.86, 74, 81),
}


class ClimateNormalsTests(unittest.TestCase):
    def test_average_temperatures_of_known_cities(self):
        for city, (lat, lng, january, july) in CITIES.items():
            with self.subTest(city=city):
                normals = nearest_climate_normals(lat, lng)
                self.assertAlmostEqual(normals.avg_temp_f[0], january, delta=3)
                self.assertAlmostEqual(normals.avg_temp_f[6], july, delta=3)

    def test_degree_days_agree_with_temperatures(self):
        normals = nearest_climate_normals(41.88, -87.63)
        self.assertAlmostEqual(normals.hdd[0], (65 - normals.avg_temp_f[0]) * 31, delta=10)

    @patch("backend.app.services.weather.save_fixture")
    def test_weather_without_noaa_uses_the_normals(self, _save):
        january = WeatherService().build_monthly_features(make_building(), ["2025-01"])[0]
        self.assertEqual(january.source, "climate_normals")
        self.assertLess(january.avg_temp_f, 32)


class ClimateZoneTests(unittest.TestCase):
    def test_zones_of_known_cities(self):
        cities = {
            "Chicago": (41.88, -87.63, "5A"),
            "Phoenix": (33.45, -112.07, "2B"),
            "Seattle": (47.61, -122.33, "4C"),
            "San Francisco": (37.77, -122.42, "3C"),
            "Denver": (39.74, -104.99, "5B"),
            "Miami": (25.77, -80.19, "1A"),
            "Minneapolis": (44.98, -93.27, "6A"),
            "Anchorage": (61.22, -149.9, "7"),
            "Fairbanks": (64.84, -147.72, "8"),
        }
        for city, (lat, lng, zone) in cities.items():
            with self.subTest(city=city):
                self.assertEqual(nearest_climate_zone(lat, lng), zone)


if __name__ == "__main__":
    unittest.main()
