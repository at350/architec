"""Typical upgrade costs from published studies.

The published costs are for a range of projects. They are not a quote for one building.
"""
from __future__ import annotations

import math

# Consumer price index CPI-W, yearly average.
# https://www.ssa.gov/oact/STATS/avgcpi.html
_CPI = {2015: 231.810, 2017: 239.051, 2023: 298.990, 2025: 315.285}

# Lawrence Berkeley National Laboratory, commissioning costs and savings of 985 projects in existing
# buildings: 25th and 75th percentile, 2017 dollars for each square foot.
# https://www.osti.gov/pages/servlets/purl/1667375 (section 3.1.2)
_COMMISSIONING_SMALL = (54_000, 0.43, 1.14)
_COMMISSIONING_LARGE = (430_000, 0.09, 0.21)

# The study has no cost for only a part of the building systems. These shares are an assumption of this app.
COMMISSIONING_SHARES = {
    "retro_commissioning": 1.0,
    "heating_plant_optimization": 1.0,
    "ventilation_scheduling": 0.7,
    "cooling_plant_optimization": 0.7,
    "steam_distribution": 0.6,
}

# General Services Administration, LED and Controls Guidance (2023), first cost for each square foot.
# https://www.gsa.gov/system/files/LED%20and%20Controls%20Guidance%20for%20GSA%2012-06-23.pdf (tables 2 and 3)
_LED_TUBES = 0.28
_LED_TUBES_WITH_ZONE_CONTROLS = 0.34
_LED_KIT_WITH_ZONE_CONTROLS = (1.72, 1.67)  # 5,000 ft2 and 50,000 ft2
_LED_KIT_WITH_ROOM_CONTROLS = (2.45, 2.27)

# Lawrence Berkeley National Laboratory, costs to automate demand response: lowest and highest program
# average, 2015 dollars for each kW of controlled load.
# https://www.osti.gov/servlets/purl/1373278 (table 4)
_DEMAND_CONTROL_PER_KW = (73, 373)
# One 5-ton air conditioner, the smallest system in that report.
_MIN_CONTROLLED_KW = 15

# National Renewable Energy Laboratory, plug load controls: $20 for a simple advanced power strip to
# $100 for each device. https://www.nrel.gov/docs/fy13osti/55780.pdf
_PLUG_CONTROL_PER_DEVICE = (20, 100)
# An assumption of this app: one controlled device for each workstation area.
_SQUARE_FEET_PER_DEVICE = 200

COST_SOURCES = (
    "Costs are typical ranges from published studies by Lawrence Berkeley National Laboratory, "
    "the General Services Administration and the National Renewable Energy Laboratory. Get a quote before you decide."
)


def tuning_cost(measure: str, square_feet: float) -> str:
    small_area, small_low, small_high = _COMMISSIONING_SMALL
    large_area, large_low, large_high = _COMMISSIONING_LARGE
    position = _log_position(square_feet, small_area, large_area)
    factor = square_feet * COMMISSIONING_SHARES[measure] * _to_2025(2017)
    return _format_range(
        small_low * (large_low / small_low) ** position * factor,
        small_high * (large_high / small_high) ** position * factor,
    )


def lighting_cost(lighting_type: str, square_feet: float) -> str:
    position = _log_position(square_feet, 5_000, 50_000)
    zone_kit, room_kit = (
        small + (large - small) * position for small, large in (_LED_KIT_WITH_ZONE_CONTROLS, _LED_KIT_WITH_ROOM_CONTROLS)
    )
    all_fixtures = (_LED_TUBES_WITH_ZONE_CONTROLS, room_kit)
    controls_only = (_LED_TUBES_WITH_ZONE_CONTROLS - _LED_TUBES, room_kit - zone_kit)
    # A building with mixed or unknown lighting is calculated as half LED.
    old_share = {"led": 0.0, "fluorescent": 1.0}.get(lighting_type, 0.5)
    low, high = (old * old_share + led * (1 - old_share) for old, led in zip(all_fixtures, controls_only))
    factor = square_feet * _to_2025(2023)
    return _format_range(low * factor, high * factor)


def demand_control_cost(controlled_kw: float) -> str:
    low, high = _DEMAND_CONTROL_PER_KW
    factor = max(controlled_kw, _MIN_CONTROLLED_KW) * _to_2025(2015)
    return _format_range(low * factor, high * factor)


def plug_control_cost(square_feet: float) -> str:
    low, high = _PLUG_CONTROL_PER_DEVICE
    devices = max(1, math.ceil(square_feet / _SQUARE_FEET_PER_DEVICE))
    return _format_range(low * devices, high * devices)


def _to_2025(year: int) -> float:
    return _CPI[2025] / _CPI[year]


def _log_position(value: float, start: float, end: float) -> float:
    """0 at start or below, 1 at end or above, in proportion to the logarithm between them."""
    return min(1.0, max(0.0, math.log(max(value, 1) / start) / math.log(end / start)))


def _format_range(low: float, high: float) -> str:
    return f"${_round_cost(low):,.0f}-${_round_cost(high):,.0f}"


def _round_cost(value: float) -> float:
    """Round to two significant digits."""
    if value < 10:
        return max(1, round(value))
    step = 10 ** (len(str(int(value))) - 2)
    return round(value / step) * step
