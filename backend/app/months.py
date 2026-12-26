"""Names of months for texts that a visitor reads."""
from __future__ import annotations

import re
from calendar import month_name
from typing import Iterable


def readable_month(month: str) -> str:
    """Change "2025-06" to "June 2025". Other text stays as it is."""
    match = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", month)
    return f"{month_name[int(match.group(2))]} {match.group(1)}" if match else month


def readable_months(months: Iterable[str]) -> str:
    return ", ".join(readable_month(month) for month in dict.fromkeys(months))
