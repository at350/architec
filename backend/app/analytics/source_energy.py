"""Source energy: the energy on the bills, plus the energy that is lost to make and deliver it.

The ratios are from the ENERGY STAR Portfolio Manager Technical Reference "Source Energy" (August 2023).
backend/scripts/build_cbecs_peer_dataset.py uses the same ratios for the comparison buildings.
"""
from __future__ import annotations

from .prism import KWH_TO_KBTU, THERMS_TO_KBTU

ELECTRICITY_RATIO = 2.80
GAS_RATIO = 1.05


def source_kbtu(kwh: float, therms: float) -> float:
    return kwh * KWH_TO_KBTU * ELECTRICITY_RATIO + therms * THERMS_TO_KBTU * GAS_RATIO
