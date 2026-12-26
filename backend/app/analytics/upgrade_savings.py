"""Savings of lighting and ventilation upgrades, as a part of the energy that the building uses in one year.

The values are from simulated U.S. buildings: ComStock 2025 Release 3 of the National Laboratory of the Rockies.
backend/scripts/build_upgrade_savings.py makes the table and tells how.
"""
from __future__ import annotations

import csv
from functools import lru_cache

from ..config import DATA_DIR
from ..schemas import BuildingProfile

SAVINGS_PATH = DATA_DIR / "comstock_upgrade_savings.csv"

SAVINGS_SOURCES = (
    "Lighting and ventilation savings are averages of similar simulated buildings. Data includes information from the "
    "ComStock™ dataset developed by the National Laboratory of the Rockies (NLR) with funding from the U.S. Department of "
    "Energy (DOE). Ventilation savings are limited to what measured projects save. The savings of the other upgrades are estimates of this app."
)

# Only one of four measured commissioning projects saves more than this part of the energy (Lawrence Berkeley National
# Laboratory, https://www.osti.gov/pages/servlets/purl/1667375, section 3.1.1). Ventilation control is a part of
# commissioning, but the simulated savings of some offices are larger. The app does not promise more than the measurements.
MAX_VENTILATION_SHARE = 0.124

HOURS_PER_WEEK = 168
# Average opening hours each week in the CBECS 2018 survey, weighted by floor area.
_USUAL_HOURS = {"office": 69, "retail": 81, "k12_school": 59, "hospital": 123, "warehouse": 73}
_USUAL_HOURS_OF_ALL = 80
# The floor area where ComStock changes the office model, in square feet.
_MEDIUM_OFFICE_FROM = 25_000
_LARGE_OFFICE_FROM = 150_000

Shares = tuple[float, float]


def lighting_savings(building: BuildingProfile) -> Shares:
    """Return the part of the electricity and of the fuel. The fuel is negative, because LED lights give less heat."""
    led = _shares("led", building)
    controls = _shares("lighting_controls", building)
    # The same assumption as for the cost: a building with mixed or unknown lighting is calculated as half LED.
    old_share = {"led": 0.0, "fluorescent": 1.0}.get(building.lightingType, 0.5)
    return tuple(_together(new_lamps * old_share, control) for new_lamps, control in zip(led, controls))


def ventilation_savings(building: BuildingProfile) -> Shares:
    """Return the part of the electricity and of the fuel for less outside air when there are few or no people."""
    occupied = _shares("demand_ventilation", building)
    unoccupied = _shares("unoccupied_ventilation", building)
    usual_hours = _USUAL_HOURS.get(building.buildingType, _USUAL_HOURS_OF_ALL)
    # A building that is always open has no closed hours to save energy in.
    closed = min(1.0, max(0, HOURS_PER_WEEK - building.operatingHours) / (HOURS_PER_WEEK - usual_hours))
    return tuple(_together(open_hours, closed_hours * closed) for open_hours, closed_hours in zip(occupied, unoccupied))


def _together(first: float, second: float) -> float:
    """The second measure acts on the energy that stays after the first."""
    return 1 - (1 - first) * (1 - second)


def _shares(upgrade: str, building: BuildingProfile) -> Shares:
    table = _load_savings()
    building_type = _comstock_type(building)
    for key in ((building_type, building.hvacType), (building_type, "all"), ("all", building.hvacType)):
        if (upgrade, *key) in table:
            return table[(upgrade, *key)]
    return table[(upgrade, "all", "all")]


def _comstock_type(building: BuildingProfile) -> str:
    """ComStock has no universities, laboratories or apartment buildings. These use the average of all buildings."""
    if building.buildingType != "office":
        return building.buildingType if building.buildingType in _USUAL_HOURS else "all"
    if building.squareFeet < _MEDIUM_OFFICE_FROM:
        return "small_office"
    return "medium_office" if building.squareFeet < _LARGE_OFFICE_FROM else "large_office"


@lru_cache(maxsize=1)
def _load_savings() -> dict[tuple[str, str, str], Shares]:
    with SAVINGS_PATH.open(newline="", encoding="utf-8") as file:
        return {
            (row["upgrade"], row["building_type"], row["system"]): (float(row["electric_share"]), float(row["fuel_share"]))
            for row in csv.DictReader(file)
        }
