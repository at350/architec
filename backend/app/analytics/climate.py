from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from math import asin, cos, radians, sin, sqrt

from ..config import DATA_DIR

NORMALS_PATH = DATA_DIR / "climate_normals_1991_2020.csv"
ZONES_PATH = DATA_DIR / "iecc_climate_zones.csv"


@dataclass(frozen=True)
class ClimateNormals:
    """NOAA 1991-2020 monthly averages of one station. Index 0 is January. Degree days use base 65 °F."""

    station_id: str
    name: str
    lat: float
    lng: float
    avg_temp_f: tuple[float, ...]
    hdd: tuple[float, ...]
    cdd: tuple[float, ...]


def nearest_climate_normals(lat: float, lng: float) -> ClimateNormals:
    return min(_load_normals(), key=lambda station: distance_km(lat, lng, station.lat, station.lng))


@lru_cache(maxsize=1)
def _load_normals() -> list[ClimateNormals]:
    with NORMALS_PATH.open(newline="", encoding="utf-8") as file:
        return [
            ClimateNormals(
                station_id=row["station_id"],
                name=row["name"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                avg_temp_f=_year(row, "tavg"),
                hdd=_year(row, "hdd"),
                cdd=_year(row, "cdd"),
            )
            for row in csv.DictReader(file)
        ]


def nearest_climate_zone(lat: float, lng: float) -> str:
    """Return the IECC climate zone, such as "4C", of the nearest U.S. ZIP code area."""
    locations = _load_zones()
    # Compare in a flat projection, which is sufficient over the short distance to the nearest ZIP code.
    scale = cos(radians(lat))
    return min(locations, key=lambda row: (row[0] - lat) ** 2 + ((row[1] - lng) * scale) ** 2)[2]


@lru_cache(maxsize=1)
def _load_zones() -> list[tuple[float, float, str]]:
    with ZONES_PATH.open(newline="", encoding="utf-8") as file:
        return [(float(row["lat"]), float(row["lng"]), row["climate_zone"]) for row in csv.DictReader(file)]


def _year(row: dict[str, str], key: str) -> tuple[float, ...]:
    return tuple(float(row[f"{key}_{month:02d}"]) for month in range(1, 13))


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    half = (
        sin(radians(lat2 - lat1) / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2
    )
    return 6371.0 * 2 * asin(sqrt(half))
