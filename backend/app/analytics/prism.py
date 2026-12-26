from __future__ import annotations

from typing import Iterable

import numpy as np
from scipy.optimize import nnls

from ..schemas import NormalizedUtilityReading, PrismFit, WeatherMonthFeature
from .degree_days import rebase_degree_days


# Base temperature, baseload, heating slope and cooling slope.
MODEL_PARAMETERS = 4
# With fewer months than this, the model agrees with any bills, so its heating and cooling parts mean nothing.
MIN_MONTHS_FOR_WEATHER_MODEL = 6
KWH_TO_KBTU = 3.412
THERMS_TO_KBTU = 100.0


def reading_to_total_kbtu(reading: NormalizedUtilityReading) -> float:
    return reading.kwh * KWH_TO_KBTU + reading.therms * THERMS_TO_KBTU


def fit_prism_model(
    readings: Iterable[NormalizedUtilityReading],
    weather: Iterable[WeatherMonthFeature],
    excluded_months: set[str] | None = None,
) -> PrismFit:
    rows = [
        (
            reading.month,
            reading_to_total_kbtu(reading),
            max(reading.confidence, 0.25),
        )
        for reading in readings
    ]
    return fit_prism_series(rows, weather, excluded_months)


def fit_prism_series(
    rows: Iterable[tuple[str, float, float]],
    weather: Iterable[WeatherMonthFeature],
    excluded_months: set[str] | None = None,
) -> PrismFit:
    excluded = excluded_months or set()
    weather_by_month = {feature.month: feature for feature in weather}
    rows_with_weather = [(month, value, weight) for month, value, weight in rows if month in weather_by_month]
    filtered_rows = [row for row in rows_with_weather if row[0] not in excluded]
    if len(rows_with_weather) < MIN_MONTHS_FOR_WEATHER_MODEL or len(filtered_rows) < 3:
        return PrismFit(
            base_temperature_f=65,
            r_squared=0,
            baseload_kbtu_per_month=0,
            heating_slope_kbtu_per_hdd=0,
            cooling_slope_kbtu_per_cdd=0,
            modeled_months=[],
        )

    best: tuple[float, float, np.ndarray] | None = None
    for base_temp in range(45, 76):
        targets = []
        design = []
        weights = []
        for month, value, weight in filtered_rows:
            feature = weather_by_month[month]
            hdd_term, cdd_term = prism_degree_day_terms(feature, float(base_temp))
            targets.append(value)
            design.append([1.0, hdd_term, cdd_term])
            weights.append(weight)

        y = np.asarray(targets, dtype=float)
        x = np.asarray(design, dtype=float)
        w = np.sqrt(np.asarray(weights, dtype=float))[:, np.newaxis]
        weighted_x = x * w
        weighted_y = y * w[:, 0]
        # Weather cannot decrease energy use, so all coefficients must be zero or more. To set a negative
        # result to zero after a free fit would make the other two coefficients wrong.
        coeffs, _residual = nnls(weighted_x, weighted_y)
        fitted = x @ coeffs
        residual = np.sum((y - fitted) ** 2)
        total = np.sum((y - np.mean(y)) ** 2)
        r2 = float(1 - residual / total) if total > 0 else 0
        if best is None or r2 > best[0]:
            best = (r2, float(base_temp), coeffs)

    assert best is not None
    r2, base_temperature_f, coeffs = best
    baseload, heating_slope, cooling_slope = coeffs.tolist()
    errors = [
        value - baseload - heating_slope * hdd - cooling_slope * cdd
        for (hdd, cdd), value in (
            (prism_degree_day_terms(weather_by_month[month], base_temperature_f), value) for month, value, _weight in filtered_rows
        )
    ]
    return PrismFit(
        base_temperature_f=base_temperature_f,
        r_squared=max(0, round(r2, 4)),
        cv_rmse=_cv_rmse(errors, [value for _month, value, _weight in filtered_rows]),
        baseload_kbtu_per_month=max(0, round(baseload, 2)),
        heating_slope_kbtu_per_hdd=max(0, round(heating_slope, 4)),
        cooling_slope_kbtu_per_cdd=max(0, round(cooling_slope, 4)),
        modeled_months=[month for month, _value, _weight in filtered_rows],
    )


def _cv_rmse(errors: list[float], values: list[float]) -> float | None:
    """Return the CV(RMSE), or None if there are too few months to measure it."""
    freedom = len(values) - MODEL_PARAMETERS
    mean = sum(values) / len(values)
    if freedom <= 0 or mean <= 0:
        return None
    return round((sum(error**2 for error in errors) / freedom) ** 0.5 / mean, 4)


def prism_degree_day_terms(feature: WeatherMonthFeature, base_temperature_f: float) -> tuple[float, float]:
    return rebase_degree_days(feature.month, feature.avg_temp_f, feature.hdd, feature.cdd, base_temperature_f)


def estimate_prism_components(
    prism: PrismFit,
    weather: Iterable[WeatherMonthFeature],
    months: Iterable[str],
) -> tuple[float, float, float]:
    weather_by_month = {feature.month: feature for feature in weather}
    baseload_total = 0.0
    heating_total = 0.0
    cooling_total = 0.0

    for month in months:
        feature = weather_by_month.get(month)
        if feature is None:
            continue
        hdd_term, cdd_term = prism_degree_day_terms(feature, prism.base_temperature_f)
        baseload_total += prism.baseload_kbtu_per_month
        heating_total += prism.heating_slope_kbtu_per_hdd * hdd_term
        cooling_total += prism.cooling_slope_kbtu_per_cdd * cdd_term

    return (
        max(0.0, baseload_total),
        max(0.0, heating_total),
        max(0.0, cooling_total),
    )
