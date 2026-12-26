"""Run a full audit of 12 scanned bills with the live Claude API, and show the true cost.

The bills are invented. The test costs money, so it is not part of the usual tests:
    ANTHROPIC_API_KEY=... python -m backend.scripts.live_ai_test
"""
from __future__ import annotations

import io
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

from PIL import Image, ImageDraw, ImageFont

from backend.app.ai_budget import AIBudget
from backend.app.analytics.peer import PeerClusterService
from backend.app.config import settings
from backend.app.db import connect, init_db
from backend.app.pipeline import AuditPipeline
from backend.app.schemas import UploadedDocument
from backend.app.services.ocr import OCRService
from backend.app.services.reasoning import ReasoningService
from backend.app.services.weather import WeatherService
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import DATA_DIR, saved
from backend.tests.test_full_audit import BILLS, USD_PER_KWH, USD_PER_THERM

# The test stops here, whatever the monthly limit of the site is.
LIMIT_USD = 3
REASONING_CALLS = 3


def scanned_bill(number: int, kwh: int, therms: int, peak_kw: int, file_format: str) -> bytes:
    """Draw a bill as a picture that is not fully straight. A PDF contains only the picture, with no text."""
    electric, gas = kwh * USD_PER_KWH, therms * USD_PER_THERM
    lines = [
        "EXAMPLE CITY POWER & GAS", "Service address: 100 Example Street", "",
        f"Service period: {number:02d}/01/2025 - {number:02d}/28/2025", "",
        f"Electricity used            {kwh:,} kWh", f"Highest demand              {peak_kw:,} kW",
        f"Natural gas used            {therms:,} therms", "",
        f"Electric charges            ${electric:,.2f}", f"Gas charges                 ${gas:,.2f}",
        f"TOTAL AMOUNT DUE            ${electric + gas:,.2f}",
    ]
    page = Image.new("RGB", (1275, 1650), "white")
    ImageDraw.Draw(page).multiline_text((130, 150), "\n".join(lines), "#222222", ImageFont.load_default(34), spacing=26)
    output = io.BytesIO()
    page.rotate(1.2, fillcolor="#eeeeee").save(output, file_format)
    return output.getvalue()


def main() -> int:
    if not settings.anthropic_api_key:
        print("Set ANTHROPIC_API_KEY.")
        return 1
    repository = MagicMock()
    repository.get_building.return_value = make_building(squareFeet=100000)
    repository.storage_service.restore_file.side_effect = lambda document: document
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        documents = []
        for number, (month, *amounts) in enumerate(BILLS, start=1):
            file_format, mime_type = ("PNG", "image/png") if number % 2 else ("PDF", "application/pdf")
            path = folder / f"bill_{number}"
            path.write_bytes(scanned_bill(number, *amounts, file_format))
            documents.append(
                UploadedDocument(
                    document_id=month, audit_id="live", filename=f"{path.name}.{file_format.lower()}",
                    mime_type=mime_type, storage_path=str(path), created_at=datetime.now(UTC),
                )
            )
        repository.list_documents.return_value = documents
        conn = connect(folder / "live.db")
        init_db(conn)
        budget = AIBudget(
            conn,
            monthly_limit_usd=LIMIT_USD,
            input_usd_per_million=settings.ai_input_usd_per_million,
            output_usd_per_million=settings.ai_output_usd_per_million,
        )
        AuditPipeline(
            repository,
            OCRService(settings.anthropic_api_key, settings.ocr_model, budget),
            WeatherService(),
            ReasoningService(settings.anthropic_api_key, settings.reasoning_model, budget),
            PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv"),
        ).run("live")
        calls = [tuple(row) for row in conn.execute("SELECT model, input_tokens, output_tokens, cost_usd FROM api_usage").fetchall()]
        spent = budget.spent_this_month()
        conn.close()

    for model, input_tokens, output_tokens, cost in calls:
        print(f"{model}: {input_tokens} input tokens, {output_tokens} output tokens, ${cost:.4f}")
    print(f"Cost of the audit: ${spent:.2f} for {len(calls)} calls")

    problems = []
    if repository.save_normalized_readings.called:
        readings = [(r.month, r.kwh, r.therms, r.peak_kw) for r in saved(repository, "save_normalized_readings")]
    else:
        readings = []
    expected = [(f"2025-{number:02d}", *amounts) for number, (_, *amounts) in enumerate(BILLS, start=1)]
    if readings != expected:
        problems.append(f"The readings are not correct.\nExpected: {expected}\nRead: {readings}")
    # The app hides a failed call of these, because it then uses its own findings.
    answered = [call for call in calls if call[3] > 0]
    if len(answered) != len(BILLS) + REASONING_CALLS:
        problems.append(f"{len(answered)} calls got an answer. Expected: {len(BILLS) + REASONING_CALLS}")
    if not repository.save_report.called or saved(repository, "save_report").provider != "claude":
        problems.append("Claude did not write the report.")
    else:
        print("\n" + saved(repository, "save_report").markdown)
    print("\n".join(problems) or "\nAll 12 bills are read correctly, and Claude wrote the report.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
