from __future__ import annotations

from backend.app.analytics.degree_days import estimate_degree_days
from backend.app.analytics.prism import KWH_TO_KBTU, THERMS_TO_KBTU, prism_degree_day_terms
from backend.app.schemas import BuildingProfile, NormalizedUtilityReading, WeatherMonthFeature

MONTHLY_TEMPS_F = [22.5, 26.7, 43.2, 49.0, 58.0, 72.0, 76.0, 73.0, 67.0, 55.0, 40.0, 28.0]

# Known loads of the synthetic building, in kBtu.
ELECTRIC_BASE = 34120.0
ELECTRIC_PER_CDD = 60.0
GAS_BASE = 5000.0
GAS_PER_HDD = 45.0
BASE_TEMP_F = 60.0


def make_building(**overrides) -> BuildingProfile:
    values = {
        "address": "100 Main St, Chicago, IL",
        "lat": 41.9,
        "lng": -87.6,
        "buildingType": "office",
        "squareFeet": 10000,
        "yearBuilt": 1980,
        "floors": 2,
        "operatingHours": 50,
        "hvacType": "packaged_rtu",
        "lightingType": "fluorescent",
        "hasRenovations": False,
        "occupancy": 90,
    }
    return BuildingProfile(**{**values, **overrides})


def make_weather() -> list[WeatherMonthFeature]:
    features = []
    for index, temp in enumerate(MONTHLY_TEMPS_F, start=1):
        month = f"2025-{index:02d}"
        hdd, cdd = estimate_degree_days(month, temp, 65)
        features.append(
            WeatherMonthFeature(
                month=month, avg_temp_f=temp, hdd=hdd, cdd=cdd, station_id="t", station_name="t", source="noaa"
            )
        )
    return features


def make_readings(weather: list[WeatherMonthFeature]) -> list[NormalizedUtilityReading]:
    """Bills of a building with electric cooling and gas heating, with no noise."""
    readings = []
    for feature in weather:
        hdd, cdd = prism_degree_day_terms(feature, BASE_TEMP_F)
        kwh = (ELECTRIC_BASE + ELECTRIC_PER_CDD * cdd) / KWH_TO_KBTU
        therms = (GAS_BASE + GAS_PER_HDD * hdd) / THERMS_TO_KBTU
        readings.append(
            NormalizedUtilityReading(
                month=feature.month,
                kwh=kwh,
                therms=therms,
                peak_kw=40.0,
                cost=round(kwh * 0.15 + therms * 1.0, 2),
                confidence=0.99,
                source_document_ids=[f"doc-{feature.month}"],
            )
        )
    return readings
