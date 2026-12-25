"""Fuel oil, propane and steam.

The audit adds these fuels to the gas energy: `therms` of a reading is the total of all fuels, and `other_fuels`
gives the part of each fuel that is not gas. One therm is 100 kBtu.
"""
from __future__ import annotations

from typing import Iterable

from ..schemas import NormalizedUtilityReading
from .annual import missing_calendar_months
from .climate import nearest_climate_normals

# kBtu for each unit, from the ENERGY STAR Portfolio Manager Technical Reference "Thermal Energy Conversions".
THERMS_PER_UNIT = {"fuel_oil": 138 / 100, "propane": 92 / 100, "steam": 1194 / 100}
# Tanks get these fuels in some deliveries for each year. The bill does not show when the building used the fuel.
DELIVERED_FUELS = {"fuel_oil", "propane"}

# Assumption: hot water is about 5% of the heating need.
EVEN_SHARE = 0.05


def fuel_mix(readings: Iterable[NormalizedUtilityReading]) -> dict[str, float]:
    """Return the part of each fuel in the fuel energy. The parts add up to 1."""
    readings = list(readings)
    total = sum(reading.therms for reading in readings)
    if total <= 0:
        return {"gas": 1.0}
    amounts = {
        fuel: sum(reading.other_fuels.get(fuel, 0) for reading in readings) for fuel in THERMS_PER_UNIT
    }
    # A visitor can correct the total to less than the other fuels.
    scale = max(1.0, sum(amounts.values()) / total)
    mix = {fuel: amount / scale / total for fuel, amount in amounts.items() if amount > 0}
    return {"gas": max(0.0, 1 - sum(mix.values())), **mix}


def is_delivery(reading: NormalizedUtilityReading) -> bool:
    return reading.kwh <= 0 and bool(reading.other_fuels) and set(reading.other_fuels) <= DELIVERED_FUELS


def spread_deliveries(
    deliveries: list[NormalizedUtilityReading], metered_months: list[str], lat: float, lng: float
) -> list[NormalizedUtilityReading]:
    """Divide the deliveries between the months of the other bills, in proportion to the heating need.

    Without other bills, use the 12 months that end with the latest delivery.
    """
    unique = {(row.month, row.therms, row.cost, tuple(sorted(row.other_fuels.items()))): row for row in deliveries}.values()
    months = metered_months
    if not months:
        delivery_months = {row.month for row in unique}
        months = sorted(delivery_months | set(missing_calendar_months(delivery_months)))
    normals = nearest_climate_normals(lat, lng)
    need = [normals.hdd[int(month[5:7]) - 1] for month in months]
    # A small even part is for hot water. It also gives each month a value in a place that needs no heating.
    even = max(EVEN_SHARE * sum(need) / len(need), 1.0)
    weights = [value + even for value in need]
    cost = sum(row.cost for row in unique)
    fuels = {fuel: sum(row.other_fuels.get(fuel, 0) for row in unique) for row in unique for fuel in row.other_fuels}
    parts = [weight / sum(weights) for weight in weights]
    return [
        NormalizedUtilityReading(
            month=month,
            therms=round(sum(fuels.values()) * part, 2),
            cost=round(cost * part, 2),
            other_fuels={fuel: round(amount * part, 2) for fuel, amount in fuels.items()},
            confidence=min(row.confidence for row in unique),
            source_document_ids=list(dict.fromkeys(item for row in unique for item in row.source_document_ids)),
        )
        for month, part in zip(months, parts)
    ]
