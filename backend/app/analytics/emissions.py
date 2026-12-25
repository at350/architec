"""Carbon emissions of the energy that a building uses, in metric tons of CO2 equivalent for each year.

Sources:
- Electricity: U.S. EPA eGRID2023 (revision 2), total output emission rate of each grid region.
- Gas: U.S. EPA GHG Emission Factors Hub 2025, table 1, with the global warming potentials of table 11.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from math import cos, radians

from ..config import DATA_DIR

REGIONS_PATH = DATA_DIR / "grid_regions.csv"
KG_PER_LB = 0.45359237

# Pounds of CO2 equivalent for each MWh.
GRID_LB_PER_MWH = {
    "AKGD": 905.1, "AKMS": 522.4, "AZNM": 706.2, "CAMX": 430.0, "ERCT": 736.6, "FRCC": 784.8, "HIMS": 1133.3,
    "HIOA": 1498.9, "MROE": 1405.0, "MROW": 926.6, "NEWE": 543.2, "NWPP": 635.3, "NYCW": 865.7, "NYLI": 1189.3,
    "NYUP": 242.8, "PRMS": 1548.5, "RFCE": 599.2, "RFCM": 976.0, "RFCW": 916.1, "RMPA": 1042.5, "SPNO": 867.7,
    "SPSO": 875.6, "SRMV": 741.7, "SRMW": 1248.6, "SRSO": 846.0, "SRTV": 903.3, "SRVC": 596.3,
}
# One therm is 0.1 mmBtu. For each mmBtu: 53.06 kg CO2, 1.0 g CH4 (28 times CO2) and 0.10 g N2O (265 times CO2).
GAS_KG_PER_THERM = 0.1 * (53.06 + 0.001 * 28 + 0.0001 * 265)
# The other fuels of the same document: distillate fuel oil no. 2 and propane (table 1), and steam (table 7).
FUEL_KG_PER_THERM = {
    "gas": GAS_KG_PER_THERM,
    "fuel_oil": 0.1 * (73.96 + 0.003 * 28 + 0.0006 * 265),
    "propane": 0.1 * (62.87 + 0.003 * 28 + 0.0006 * 265),
    "steam": 0.1 * (66.33 + 0.00125 * 28 + 0.000125 * 265),
}


def nearest_grid_region(lat: float, lng: float) -> str:
    """Return the eGRID region, such as "RFCW", of the nearest U.S. ZIP code area."""
    # Compare in a flat projection, which is sufficient over the short distance to the nearest ZIP code.
    scale = cos(radians(lat))
    return min(_load_regions(), key=lambda row: (row[0] - lat) ** 2 + ((row[1] - lng) * scale) ** 2)[2]


def electricity_tons(kwh: float, region: str) -> float:
    return kwh / 1000 * GRID_LB_PER_MWH[region] * KG_PER_LB / 1000


def fuel_tons(therms: float, mix: dict[str, float] | None = None) -> float:
    """`mix` is the part of each fuel in `therms`. Without it, all therms are gas."""
    return therms * sum(FUEL_KG_PER_THERM[fuel] * part for fuel, part in (mix or {"gas": 1.0}).items()) / 1000


@lru_cache(maxsize=1)
def _load_regions() -> list[tuple[float, float, str]]:
    with REGIONS_PATH.open(newline="", encoding="utf-8") as file:
        return [(float(row["lat"]), float(row["lng"]), row["region"]) for row in csv.DictReader(file)]
