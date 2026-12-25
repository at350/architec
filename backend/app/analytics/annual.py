from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from ..schemas import NormalizedUtilityReading, PrismFit, WeatherMonthFeature
from .prism import KWH_TO_KBTU, THERMS_TO_KBTU, fit_prism_series, prism_degree_day_terms

# With fewer billed months than this, the weather model has too few points to estimate other months.
MIN_MONTHS_FOR_WEATHER_MODEL = 6
# Electricity costs about four times as much as gas for the same energy. Used when the bills do not show it.
ELECTRIC_COST_WEIGHT = 4.0


@dataclass(frozen=True)
class AnnualMonth:
    """One of the 12 calendar months of a typical year. `month` is the YYYY-MM key of its weather."""

    month: str
    kwh: float
    therms: float
    cost: float
    estimated: bool = False


def missing_calendar_months(months: Iterable[str]) -> list[str]:
    """Return the months without bills in the 12 months that end with the latest bill."""
    billed = set(months)
    if not billed:
        return []
    calendar_months = {month[5:7] for month in billed}
    year, month_number = (int(part) for part in max(billed).split("-"))
    window = []
    for offset in range(12):
        index = year * 12 + (month_number - 1) - offset
        window.append(f"{index // 12}-{index % 12 + 1:02d}")
    return sorted(month for month in window if month[5:7] not in calendar_months)


def build_annual_months(
    readings: list[NormalizedUtilityReading],
    weather: list[WeatherMonthFeature],
    excluded_months: set[str],
    price_ratio: float = ELECTRIC_COST_WEIGHT,
) -> list[AnnualMonth]:
    """Convert the bills to a year of 12 calendar months.

    A calendar month with bills from more than one year gets their mean. A calendar
    month without bills gets an estimate, which is never above the highest bill.
    """
    by_calendar_month: dict[str, list[NormalizedUtilityReading]] = defaultdict(list)
    for reading in readings:
        by_calendar_month[reading.month[5:7]].append(reading)

    annual = [
        AnnualMonth(
            month=max(reading.month for reading in group),
            kwh=sum(reading.kwh for reading in group) / len(group),
            therms=sum(reading.therms for reading in group) / len(group),
            cost=sum(reading.cost for reading in group) / len(group),
        )
        for group in by_calendar_month.values()
    ]

    missing = missing_calendar_months(reading.month for reading in readings)
    if missing:
        weather_by_month = {feature.month: feature for feature in weather}
        kwh = _estimate_fuel(
            [(row.month, row.kwh * KWH_TO_KBTU) for row in annual], weather_by_month, missing, excluded_months
        )
        therms = _estimate_fuel(
            [(row.month, row.therms * THERMS_TO_KBTU) for row in annual], weather_by_month, missing, excluded_months
        )
        weighted_energy = sum(cost_weight(row.kwh, row.therms, price_ratio) for row in annual)
        rate = sum(row.cost for row in annual) / weighted_energy if weighted_energy > 0 else 0.0
        for month in missing:
            month_kwh = kwh[month] / KWH_TO_KBTU
            month_therms = therms[month] / THERMS_TO_KBTU
            month_cost = cost_weight(month_kwh, month_therms, price_ratio) * rate
            annual.append(AnnualMonth(month, month_kwh, month_therms, month_cost, estimated=True))
    return sorted(annual, key=lambda row: row.month)


def _estimate_fuel(
    billed: list[tuple[str, float]],
    weather_by_month: dict[str, WeatherMonthFeature],
    missing: list[str],
    excluded_months: set[str],
) -> dict[str, float]:
    mean = sum(value for _month, value in billed) / len(billed)
    highest = max(value for _month, value in billed)
    rows = [(month, value, 1.0) for month, value in billed]
    fit = fit_prism_series(rows, weather_by_month.values(), excluded_months)
    use_model = len(fit.modeled_months) >= MIN_MONTHS_FOR_WEATHER_MODEL
    return {
        month: min(highest, _predict(fit, weather_by_month[month])) if use_model and month in weather_by_month else mean
        for month in missing
    }


def _predict(fit: PrismFit, feature: WeatherMonthFeature) -> float:
    hdd, cdd = prism_degree_day_terms(feature, fit.base_temperature_f)
    return (
        fit.baseload_kbtu_per_month + fit.heating_slope_kbtu_per_hdd * hdd + fit.cooling_slope_kbtu_per_cdd * cdd
    )


def cost_weight(kwh: float, therms: float, price_ratio: float = ELECTRIC_COST_WEIGHT) -> float:
    return kwh * KWH_TO_KBTU * price_ratio + therms * THERMS_TO_KBTU
