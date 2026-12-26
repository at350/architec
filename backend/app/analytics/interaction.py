"""Savings of measures that act on the same energy use.

The first measure reduces the energy that the next measure can save. For example, if two measures
each save 10% of the cooling energy, the total is 19%, not 20%.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..schemas import AnalysisResults
from .annual import cost_weight
from .prism import KWH_TO_KBTU, THERMS_TO_KBTU

ALL_USES = ("heating", "cooling", "other")
END_USE_GROUPS = {
    "heating": ("heating",),
    "cooling": ("cooling",),
    "whole_building": ALL_USES,
    "demand": ALL_USES,
}


@dataclass(frozen=True)
class MeasureSavings:
    end_uses: tuple[str, ...]
    kwh: float
    therms: float
    usd: float


def remove_overlap(measures: list[MeasureSavings], analysis: AnalysisResults) -> list[MeasureSavings]:
    """Return the savings of each measure after the measures before it in the list."""
    electric, gas = _energy_by_use(analysis)
    electric_left, gas_left = dict(electric), dict(gas)
    adjusted = []
    for measure in measures:
        uses = {use for end_use in measure.end_uses for use in END_USE_GROUPS.get(end_use, ("other",))}
        kwh = _take(measure.kwh, uses, electric, electric_left)
        if measure.therms < 0:
            # The measure needs more fuel, because it gives less heat. This changes in proportion to its electricity savings.
            therms = measure.therms * (kwh / measure.kwh if measure.kwh > 0 else 1.0)
        else:
            therms = _take(measure.therms, uses, gas, gas_left)
        before = cost_weight(measure.kwh, measure.therms, analysis.electricGasPriceRatio)
        share = cost_weight(kwh, therms, analysis.electricGasPriceRatio) / before if before > 0 else 1.0
        adjusted.append(MeasureSavings(measure.end_uses, kwh, therms, measure.usd * share))
    return adjusted


def _energy_by_use(analysis: AnalysisResults) -> tuple[dict[str, float], dict[str, float]]:
    """Divide electricity (kWh) and gas (therms) by use. Heating uses gas first, and cooling uses only electricity."""
    electric = analysis.totalElectricity * KWH_TO_KBTU
    gas = analysis.totalGas * THERMS_TO_KBTU
    cooling = min(electric, (electric + gas) * analysis.coolingPercent / 100)
    heating = (electric + gas) * analysis.heatingPercent / 100
    gas_heating = min(gas, heating)
    electric_heating = min(electric - cooling, heating - gas_heating)
    return (
        {
            "heating": electric_heating / KWH_TO_KBTU,
            "cooling": cooling / KWH_TO_KBTU,
            "other": (electric - cooling - electric_heating) / KWH_TO_KBTU,
        },
        {"heating": gas_heating / THERMS_TO_KBTU, "cooling": 0.0, "other": (gas - gas_heating) / THERMS_TO_KBTU},
    )


def _take(savings: float, uses: set[str], energy: dict[str, float], left: dict[str, float]) -> float:
    total = sum(energy[use] for use in uses)
    if total <= 0:
        # The measure saves energy that the weather model did not assign to its uses.
        uses, total = set(ALL_USES), sum(energy.values())
    if savings <= 0 or total <= 0:
        return 0.0
    rate = min(1.0, savings / total)
    taken = 0.0
    for use in uses:
        amount = left[use] * rate
        left[use] -= amount
        taken += amount
    return taken
