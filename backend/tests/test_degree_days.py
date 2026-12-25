import unittest

from backend.app.analytics.degree_days import estimate_degree_days, rebase_degree_days
from backend.app.analytics.prism import estimate_prism_components, fit_prism_series, prism_degree_day_terms
from backend.app.schemas import BuildingProfile, WeatherMonthFeature
from backend.app.services.weather import WeatherService

TEMPS = [22.5, 26.7, 43.2, 49.0, 58.0, 72.0, 76.0, 73.0, 67.0, 55.0, 40.0, 28.0]


def weather_year() -> list[WeatherMonthFeature]:
    features = []
    for index, temp in enumerate(TEMPS, start=1):
        month = f"2025-{index:02d}"
        hdd, cdd = estimate_degree_days(month, temp, 65)
        features.append(
            WeatherMonthFeature(
                month=month, avg_temp_f=temp, hdd=hdd, cdd=cdd, station_id="t", station_name="t", source="noaa"
            )
        )
    return features


class DegreeDayTests(unittest.TestCase):
    def test_cold_month_uses_full_days(self):
        hdd, cdd = estimate_degree_days("2025-01", 25.0, 65.0)
        self.assertAlmostEqual(hdd, 40 * 31, delta=1)
        self.assertAlmostEqual(cdd, 0, delta=1)

    def test_rebase_keeps_observed_values_at_65(self):
        hdd, cdd = rebase_degree_days("2025-04", 50.0, 455.0, 5.0, 65.0)
        self.assertAlmostEqual(hdd, 455.0)
        self.assertAlmostEqual(cdd, 5.0)

    def test_lower_base_means_less_heating_and_more_cooling(self):
        feature = weather_year()[4]
        low_hdd, low_cdd = prism_degree_day_terms(feature, 55)
        high_hdd, high_cdd = prism_degree_day_terms(feature, 70)
        self.assertLess(low_hdd, high_hdd)
        self.assertGreater(low_cdd, high_cdd)

    def test_prism_recovers_known_model(self):
        weather = weather_year()
        rows = []
        for feature in weather:
            hdd, cdd = prism_degree_day_terms(feature, 58)
            rows.append((feature.month, 40000 + 30 * hdd + 50 * cdd, 1.0))
        fit = fit_prism_series(rows, weather)
        self.assertEqual(fit.base_temperature_f, 58)
        self.assertAlmostEqual(fit.baseload_kbtu_per_month, 40000, delta=5)
        self.assertAlmostEqual(fit.heating_slope_kbtu_per_hdd, 30, delta=0.05)
        self.assertAlmostEqual(fit.cooling_slope_kbtu_per_cdd, 50, delta=0.05)

    def test_model_agrees_with_total_when_winter_use_is_low(self):
        # A school uses less electricity in winter. A free fit gives a negative heating slope here.
        weather = weather_year()
        rows = [
            (feature.month, 40000 + 50 * prism_degree_day_terms(feature, 60)[1] - (6000 if index in (0, 1, 11) else 0), 1.0)
            for index, feature in enumerate(weather)
        ]
        fit = fit_prism_series(rows, weather)
        months = [month for month, _value, _weight in rows]
        modeled = sum(estimate_prism_components(fit, weather, months))
        self.assertEqual(fit.heating_slope_kbtu_per_hdd, 0)
        self.assertAlmostEqual(modeled / sum(value for _month, value, _weight in rows), 1, delta=0.005)

    def test_fallback_weather_has_monthly_degree_day_totals(self):
        building = BuildingProfile(
            address="Chicago, IL", lat=41.9, lng=-87.6, buildingType="office", squareFeet=10000, yearBuilt=1980,
            floors=2, operatingHours=50, hvacType="packaged_rtu", lightingType="led", hasRenovations=False, occupancy=90,
        )
        january = WeatherService()._build_fallback_monthly_features(building, ["2025-01"])[0]
        self.assertAlmostEqual(january.hdd, (65 - january.avg_temp_f) * 31, delta=5)


if __name__ == "__main__":
    unittest.main()
