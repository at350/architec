from __future__ import annotations

from typing import TypeVar

from ..schemas import NormalizedUtilityReading, OCRReading
from .annual import cost_weight

Reading = TypeVar("Reading", OCRReading, NormalizedUtilityReading)

# U.S. average prices for commercial customers in 2025, from the U.S. Energy Information Administration:
# 13.41 cents per kWh (Monthly Energy Review, table 9.8), and $10.98 per thousand cubic feet of gas (series N3020US3).
# One thousand cubic feet of gas has about 10.4 therms.
AVERAGE_USD_PER_KWH = 0.1341
AVERAGE_USD_PER_THERM = 10.98 / 10.4


def fill_missing_costs(readings: list[Reading], warnings: list[str]) -> list[Reading]:
    """Estimate the cost of bills that show energy but no cost, because a cost of $0 makes all savings too low."""
    missing = [reading for reading in readings if reading.cost <= 0 and _weight(reading) > 0]
    if not missing:
        return readings

    priced = [reading for reading in readings if reading.cost > 0 and _weight(reading) > 0]
    rate = sum(reading.cost for reading in priced) / sum(_weight(reading) for reading in priced) if priced else None
    source = "the prices on your other bills" if priced else "U.S. average energy prices"
    months = ", ".join(sorted({reading.month for reading in missing}))
    warnings.append(f"No cost was found on the bills for {months}. The audit uses an estimate from {source}.")
    return [
        reading.model_copy(update={"cost": round(_estimate(reading, rate), 2)}) if reading in missing else reading
        for reading in readings
    ]


def _weight(reading: OCRReading | NormalizedUtilityReading) -> float:
    return cost_weight(max(reading.kwh, 0), max(reading.therms, 0))


def _estimate(reading: OCRReading | NormalizedUtilityReading, rate: float | None) -> float:
    if rate is not None:
        return _weight(reading) * rate
    return max(reading.kwh, 0) * AVERAGE_USD_PER_KWH + max(reading.therms, 0) * AVERAGE_USD_PER_THERM
