"""Check the readings that an AI model gives, because their format is not always correct."""
from __future__ import annotations

import math
import re
from datetime import date
from typing import Any

from ..analytics.fuels import THERMS_PER_UNIT
from ..schemas import OCRReading

MONTH_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
DEFAULT_CONFIDENCE = 0.75
OTHER_FUEL_KEYS = {"fuel_oil": "fuel_oil_gallons", "propane": "propane_gallons", "steam": "steam_thousand_pounds"}


def parse_ai_readings(answer: Any, document_id: str) -> tuple[list[OCRReading], list[str], float]:
    """Return the usable readings, the notes and the confidence of the document."""
    if isinstance(answer, list):
        answer = {"readings": answer}
    if not isinstance(answer, dict):
        answer = {}
    confidence = parse_confidence(answer.get("document_confidence"), DEFAULT_CONFIDENCE)
    notes = _texts(answer.get("notes"))
    items = answer.get("readings")
    readings = []
    for item in items if isinstance(items, list) else []:
        reading = _parse_reading(item, document_id, confidence)
        if reading is None:
            notes.append("A reading was not used, because its month or energy use was not clear.")
        else:
            readings.append(reading)
    return readings, notes, confidence


def _parse_reading(item: Any, document_id: str, document_confidence: float) -> OCRReading | None:
    if not isinstance(item, dict):
        return None
    month = parse_month(item.get("month"))
    kwh = parse_amount(item.get("kwh"))
    therms = parse_amount(item.get("therms"))
    other_fuels = {
        fuel: round(amount * THERMS_PER_UNIT[fuel], 2)
        for fuel, key in OTHER_FUEL_KEYS.items()
        if (amount := parse_amount(item.get(key))) is not None and amount > 0
    }
    if month is None or (kwh is None and therms is None and not other_fuels):
        return None
    pages = item.get("source_pages")
    return OCRReading(
        month=month,
        kwh=kwh or 0,
        therms=max(therms or 0, 0) + sum(other_fuels.values()) if other_fuels else therms or 0,
        other_fuels=other_fuels,
        peak_kw=parse_amount(item.get("peak_kw")),
        cost=parse_amount(item.get("cost")) or 0,
        electric_cost=parse_amount(item.get("electric_cost")),
        gas_cost=parse_amount(item.get("gas_cost")),
        confidence=parse_confidence(item.get("confidence"), document_confidence),
        source_document_id=document_id,
        source_pages=[int(page) for page in pages if str(page).isdecimal()] if isinstance(pages, list) else [],
        extraction_notes=_texts(item.get("extraction_notes")),
    )


def parse_month(value: Any) -> str | None:
    """Return YYYY-MM. For a period with two dates, use the month of its middle day."""
    text = str(value or "").strip().lower()
    dates = _dates(text)
    if len(dates) == 2 and dates[0] <= dates[1]:
        middle = dates[0] + (dates[1] - dates[0]) / 2
        return middle.strftime("%Y-%m")
    if len(dates) == 1:
        return dates[0].strftime("%Y-%m")
    if dates:
        return None
    if match := re.fullmatch(r"(\d{4})[-/](\d{1,2})", text):
        return _month_key(match[1], match[2])
    if match := re.fullmatch(r"(\d{1,2})[-/](\d{4})", text):
        return _month_key(match[2], match[1])
    if match := re.fullmatch(r"([a-z]{3,9})\.?,?\s+(\d{4})|(\d{4})\s+([a-z]{3,9})\.?", text):
        name, year = match[1] or match[4], match[2] or match[3]
        if name[:3] in MONTH_NAMES:
            return _month_key(year, MONTH_NAMES.index(name[:3]) + 1)
    return None


def parse_amount(value: Any) -> float | None:
    """Read a number, or a text such as "$1,234.50" or "1,200 kWh"."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        match = re.fullmatch(r"\$?\s*(-?[\d,]*\.?\d+)\s*[a-z]*", value.strip().lower())
        if match is None:
            return None
        value = match[1].replace(",", "")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def parse_confidence(value: Any, default: float) -> float:
    """Return 0 to 1. A model can also give a percentage, such as 95."""
    number = parse_amount(value.rstrip("% ") if isinstance(value, str) else value)
    if number is None or not 0 <= number <= 100:
        return default
    return number / 100 if number > 1 else number


def _dates(text: str) -> list[date]:
    dates = []
    for match in re.finditer(r"(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})/(\d{1,2})/(\d{4})", text):
        year, month, day = (match[1], match[2], match[3]) if match[1] else (match[6], match[4], match[5])
        try:
            dates.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return dates


def _month_key(year: str | int, month: str | int) -> str | None:
    return f"{int(year)}-{int(month):02d}" if 1 <= int(month) <= 12 else None


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value] if isinstance(value, list) else []
