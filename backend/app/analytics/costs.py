from __future__ import annotations

from typing import Iterable, TypeVar

from ..schemas import NormalizedUtilityReading, OCRReading
from .annual import ELECTRIC_COST_WEIGHT, cost_weight
from .prism import KWH_TO_KBTU, THERMS_TO_KBTU

Reading = TypeVar("Reading", OCRReading, NormalizedUtilityReading)

# U.S. average prices for commercial customers in 2025, from the U.S. Energy Information Administration:
# 13.41 cents per kWh (Monthly Energy Review, table 9.8), and $10.98 per thousand cubic feet of gas (series N3020US3).
# One thousand cubic feet of gas has about 10.4 therms.
AVERAGE_USD_PER_KWH = 0.1341
AVERAGE_USD_PER_THERM = 10.98 / 10.4
# A ratio out of this range is probably a reading error.
LOWEST_PRICE_RATIO = 0.5
HIGHEST_PRICE_RATIO = 20.0


def electric_gas_price_ratio(readings: Iterable[OCRReading | NormalizedUtilityReading]) -> float:
    """Price of electricity divided by the price of gas for the same energy, from the costs on the bills."""
    electric_usd = electric_kbtu = gas_usd = gas_kbtu = 0.0
    for reading in readings:
        electric_cost, gas_cost = fuel_costs(reading)
        if electric_cost and reading.kwh > 0:
            electric_usd += electric_cost
            electric_kbtu += reading.kwh * KWH_TO_KBTU
        if gas_cost and reading.therms > 0:
            gas_usd += gas_cost
            gas_kbtu += reading.therms * THERMS_TO_KBTU
    if min(electric_usd, gas_usd) <= 0:
        return ELECTRIC_COST_WEIGHT
    ratio = (electric_usd / electric_kbtu) / (gas_usd / gas_kbtu)
    return ratio if LOWEST_PRICE_RATIO <= ratio <= HIGHEST_PRICE_RATIO else ELECTRIC_COST_WEIGHT


def fuel_costs(reading: OCRReading | NormalizedUtilityReading) -> tuple[float | None, float | None]:
    """Return the electricity cost and the gas cost. A bill for one fuel has only the cost of that fuel."""
    if reading.therms <= 0:
        return reading.cost, None
    if reading.kwh <= 0:
        return None, reading.cost
    return reading.electric_cost, reading.gas_cost


def fill_missing_costs(readings: list[Reading], warnings: list[str]) -> list[Reading]:
    """Estimate the cost of bills that show energy but no cost, because a cost of $0 makes all savings too low."""
    missing = [reading for reading in readings if reading.cost <= 0 and _weight(reading) > 0]
    if not missing:
        return readings

    priced = [reading for reading in readings if reading.cost > 0 and _weight(reading) > 0]
    ratio = electric_gas_price_ratio(priced)
    rate = sum(reading.cost for reading in priced) / sum(_weight(reading, ratio) for reading in priced) if priced else None
    source = "the prices on your other bills" if priced else "U.S. average energy prices"
    months = ", ".join(sorted({reading.month for reading in missing}))
    warnings.append(f"No cost was found on the bills for {months}. The audit uses an estimate from {source}.")
    return [
        reading.model_copy(update={"cost": round(_estimate(reading, rate, ratio), 2)}) if reading in missing else reading
        for reading in readings
    ]


def _weight(reading: OCRReading | NormalizedUtilityReading, ratio: float = ELECTRIC_COST_WEIGHT) -> float:
    return cost_weight(max(reading.kwh, 0), max(reading.therms, 0), ratio)


def _estimate(reading: OCRReading | NormalizedUtilityReading, rate: float | None, ratio: float) -> float:
    if rate is not None:
        return _weight(reading, ratio) * rate
    return max(reading.kwh, 0) * AVERAGE_USD_PER_KWH + max(reading.therms, 0) * AVERAGE_USD_PER_THERM
