from __future__ import annotations

from typing import Iterable, TypeVar

from ..schemas import NormalizedUtilityReading, OCRReading
from ..months import readable_months
from .annual import ELECTRIC_COST_WEIGHT, cost_weight
from .prism import KWH_TO_KBTU, THERMS_TO_KBTU

Reading = TypeVar("Reading", OCRReading, NormalizedUtilityReading)

# U.S. average prices for commercial customers in 2025, from the U.S. Energy Information Administration:
# 13.41 cents per kWh (Monthly Energy Review, table 9.8), and $10.98 per thousand cubic feet of gas (series N3020US3).
# One thousand cubic feet of gas has about 10.4 therms.
AVERAGE_USD_PER_KWH = 0.1341
AVERAGE_USD_PER_THERM = 10.98 / 10.4
# U.S. average prices for commercial buildings, from the U.S. Energy Information Administration. One therm is 0.1 million Btu.
# Fuel oil (distillate) and propane: $20.07 and $17.96 per million Btu in 2024 (State Energy Data System 2024, table ET4).
# Steam: $4,303 million for 305 trillion Btu of district heat in 2018 (CBECS 2018, table C36, the newest survey).
PUBLISHED_USD_PER_THERM = {"fuel_oil": 2.007, "propane": 1.796, "steam": 4303 / 305 / 10}
PUBLISHED_PRICE_YEARS = {"fuel_oil": 2024, "propane": 2024, "steam": 2018}
FUEL_NAMES = {"fuel_oil": "fuel oil", "propane": "propane", "steam": "steam"}
# Assumption: a price that is this far from the U.S. average is a reading or typing error, such as a missing digit.
LOWEST_PRICE_LEVEL = 0.2
HIGHEST_PRICE_LEVEL = 5.0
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


def unusual_price_warning(readings: Iterable[NormalizedUtilityReading]) -> str | None:
    """Return a warning if the cost on the bills does not agree with the energy use."""
    cost = usual_cost = 0.0
    for reading in readings:
        gas = max(reading.therms - sum(reading.other_fuels.values()), 0)
        cost += reading.cost
        usual_cost += reading.kwh * AVERAGE_USD_PER_KWH + gas * AVERAGE_USD_PER_THERM
        usual_cost += sum(therms * PUBLISHED_USD_PER_THERM[fuel] for fuel, therms in reading.other_fuels.items())
    if usual_cost <= 0 or LOWEST_PRICE_LEVEL <= cost / usual_cost <= HIGHEST_PRICE_LEVEL:
        return None
    level = "low" if cost < usual_cost else "high"
    return (
        f"The cost on the bills is very {level} for this energy use. Make sure that the costs are correct, "
        "because the savings and the payback times depend on them."
    )


def fill_missing_costs(readings: list[Reading], warnings: list[str]) -> list[Reading]:
    """Estimate the cost of bills that show energy but no cost, because a cost of $0 makes all savings too low."""
    missing = [reading for reading in readings if reading.cost <= 0 and _weight(reading) > 0]
    if not missing:
        return readings

    priced = [reading for reading in readings if reading.cost > 0 and _weight(reading) > 0]
    # The price of oil, propane or steam does not tell the price of electricity or gas.
    usual = [reading for reading in priced if not reading.other_fuels]
    ratio = electric_gas_price_ratio(usual)
    rate = sum(reading.cost for reading in usual) / sum(_weight(reading, ratio) for reading in usual) if usual else None
    fuel_prices = {fuel: _price_on_bills(fuel, priced) for fuel in PUBLISHED_USD_PER_THERM}

    own_prices: set[str] = set()
    average_prices: set[str] = set()
    published_fuels: set[str] = set()
    costs = {}
    for reading in missing:
        cost = 0.0
        for fuel, therms in reading.other_fuels.items():
            price = fuel_prices[fuel]
            cost += therms * (PUBLISHED_USD_PER_THERM[fuel] if price is None else price)
            if price is None:
                published_fuels.add(fuel)
            else:
                own_prices.add(reading.month)
        kwh, gas = max(reading.kwh, 0), max(reading.therms - sum(reading.other_fuels.values()), 0)
        if kwh > 0 or gas > 0:
            (average_prices if rate is None else own_prices).add(reading.month)
            cost += (
                kwh * AVERAGE_USD_PER_KWH + gas * AVERAGE_USD_PER_THERM
                if rate is None
                else cost_weight(kwh, gas, ratio) * rate
            )
        costs[id(reading)] = round(cost, 2)

    for months, source in ((own_prices, "the prices on your other bills"), (average_prices, "U.S. average energy prices")):
        if months:
            warnings.append(
                f"No cost was found on the bills for {readable_months(sorted(months))}. The audit uses an estimate from {source}."
            )
    for fuel in sorted(published_fuels):
        months = sorted({reading.month for reading in missing if fuel in reading.other_fuels})
        warnings.append(
            f"No cost was found on the {FUEL_NAMES[fuel]} bills for {readable_months(months)}. The cost is an estimate from the "
            f"U.S. average price for commercial buildings in {PUBLISHED_PRICE_YEARS[fuel]} (U.S. Energy Information Administration)."
        )
    return [
        reading.model_copy(update={"cost": costs[id(reading)]}) if id(reading) in costs else reading for reading in readings
    ]


def _price_on_bills(fuel: str, priced: list[Reading]) -> float | None:
    """Return the price for each therm from the bills that have only this fuel."""
    bills = [reading for reading in priced if reading.kwh <= 0 and set(reading.other_fuels) == {fuel}]
    bills = [reading for reading in bills if reading.other_fuels[fuel] >= reading.therms * 0.999]
    therms = sum(reading.therms for reading in bills)
    return sum(reading.cost for reading in bills) / therms if therms > 0 else None


def _weight(reading: OCRReading | NormalizedUtilityReading, ratio: float = ELECTRIC_COST_WEIGHT) -> float:
    return cost_weight(max(reading.kwh, 0), max(reading.therms, 0), ratio)
