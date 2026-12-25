from __future__ import annotations

import calendar
from math import erf, exp, pi, sqrt


REFERENCE_BASE_F = 65.0

# Typical spread of daily mean temperatures around the monthly mean. It keeps mild
# months from reporting zero degree days when only the monthly mean is known.
DAILY_TEMP_STDDEV_F = 8.0


def days_in_month(month: str) -> int:
    year, month_num = (int(part) for part in month.split("-"))
    return calendar.monthrange(year, month_num)[1]


def estimate_degree_days(month: str, avg_temp_f: float, base_temperature_f: float) -> tuple[float, float]:
    """Estimate monthly (HDD, CDD) from a monthly mean, assuming normally distributed daily means."""
    days = days_in_month(month)
    gap = base_temperature_f - avg_temp_f
    z = gap / DAILY_TEMP_STDDEV_F
    density = exp(-0.5 * z * z) / sqrt(2 * pi)
    cumulative = 0.5 * (1 + erf(z / sqrt(2)))
    hdd = days * (gap * cumulative + DAILY_TEMP_STDDEV_F * density)
    cdd = hdd - days * gap
    return max(0.0, hdd), max(0.0, cdd)


def rebase_degree_days(
    month: str,
    avg_temp_f: float,
    hdd_65: float,
    cdd_65: float,
    base_temperature_f: float,
) -> tuple[float, float]:
    """Move base-65 degree days to another base; the observed values are unchanged at 65."""
    ref_hdd, ref_cdd = estimate_degree_days(month, avg_temp_f, REFERENCE_BASE_F)
    new_hdd, new_cdd = estimate_degree_days(month, avg_temp_f, base_temperature_f)
    return max(0.0, hdd_65 + new_hdd - ref_hdd), max(0.0, cdd_65 + new_cdd - ref_cdd)
