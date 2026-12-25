"""Run a full audit from 12 PDF bills, without network, database or AI."""
import base64
import tempfile
import unittest
import zlib
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

from backend.app.analytics.peer import PeerClusterService
from backend.app.pipeline import AuditPipeline
from backend.app.schemas import UploadedDocument
from backend.app.services.ocr import OCRService
from backend.app.services.reasoning import ReasoningService
from backend.app.services.weather import WeatherService
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import DATA_DIR, saved

# Month, kWh, therms, peak kW. The energy has the shape of the demo bills, for a building of 100,000 ft².
BILLS = [
    ("January", 138517, 2152, 277), ("February", 124003, 1847, 248), ("March", 126953, 1469, 254),
    ("April", 132606, 689, 265), ("May", 148862, 392, 298), ("June", 160459, 105, 321),
    ("July", 187260, 149, 375), ("August", 170700, 159, 341), ("September", 155350, 276, 311),
    ("October", 125640, 814, 251), ("November", 134312, 1261, 269), ("December", 135246, 2283, 270),
]
USD_PER_KWH = 0.11
USD_PER_THERM = 0.95


def bill_pdf(month: str, kwh: int, therms: int, peak_kw: int) -> bytes:
    """Make a PDF with the text layout that the bill parser knows."""
    electric, gas = kwh * USD_PER_KWH, therms * USD_PER_THERM
    strings = [
        "Utility Statement", "100 Example Street", "Billing Month", month, "Usage (kWh)", f"{kwh:,}",
        "Peak Demand (kW)", f"{peak_kw:,}", "Electric Total ($)", f"{electric:,.2f}",
        "Gas Usage (Therms)", f"{therms:,}", "Gas Total ($)", f"{gas:,.2f}",
        f"Total Charges: ${electric + gas:,.2f}",
    ]
    text = "\n".join("({}) Tj".format(value.replace("(", r"\(").replace(")", r"\)")) for value in strings)
    stream = base64.a85encode(zlib.compress(text.encode("latin1")), adobe=False) + b"~>"
    return b"%PDF-1.4\n1 0 obj\n<< /Filter [/ASCII85Decode /FlateDecode] >>\nstream\n" + stream + b"endstream\nendobj\n%%EOF"


class FullAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repository = MagicMock()
        repository.get_building.return_value = make_building(squareFeet=100000)
        repository.storage_service.restore_file.side_effect = lambda document: document
        with tempfile.TemporaryDirectory() as folder:
            repository.list_documents.return_value = [cls.save_bill(Path(folder), bill) for bill in BILLS]
            AuditPipeline(
                repository, OCRService("", ""), WeatherService(), ReasoningService("", ""),
                PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv"),
            ).run("audit-1")
        cls.repository = repository
        cls.analysis = saved(repository, "save_analysis")

    @staticmethod
    def save_bill(folder: Path, bill: tuple[str, int, int, int]) -> UploadedDocument:
        path = folder / f"bill_{bill[0].lower()}_2025.pdf"
        path.write_bytes(bill_pdf(*bill))
        return UploadedDocument(
            document_id=bill[0], audit_id="audit-1", filename=path.name, mime_type="application/pdf",
            storage_path=str(path), created_at=datetime.now(timezone.utc),
        )

    def test_reads_all_bills(self):
        readings = saved(self.repository, "save_normalized_readings")
        self.assertEqual([reading.month for reading in readings], [f"2025-{month:02d}" for month in range(1, 13)])
        self.assertEqual((readings[0].kwh, readings[0].therms, readings[0].peak_kw), BILLS[0][1:])

    def test_totals_agree_with_the_bills(self):
        kwh, therms = sum(bill[1] for bill in BILLS), sum(bill[2] for bill in BILLS)
        self.assertAlmostEqual(self.analysis.totalElectricity, kwh)
        self.assertAlmostEqual(self.analysis.totalGas, therms)
        self.assertAlmostEqual(self.analysis.totalCost, kwh * USD_PER_KWH + therms * USD_PER_THERM, delta=1)

    def test_energy_split_is_complete_and_sensible(self):
        analysis = self.analysis
        self.assertAlmostEqual(analysis.heatingPercent + analysis.coolingPercent + analysis.baseloadPercent, 100, delta=0.5)
        self.assertGreater(analysis.heatingPercent, 5)
        self.assertGreater(analysis.coolingPercent, 1)
        self.assertGreater(analysis.baseloadPercent, 50)

    def test_savings_are_possible_and_agree(self):
        recommendations = saved(self.repository, "save_recommendations")
        total = sum(item.estimated_savings_usd for item in recommendations)
        self.assertTrue(recommendations)
        self.assertAlmostEqual(self.analysis.annualSavingsOpportunity, total)
        self.assertLessEqual(total, self.analysis.totalCost * 0.31)

    def test_audit_is_completed_with_a_report(self):
        self.assertIn("## ", saved(self.repository, "save_report").markdown)
        self.assertEqual(self.repository.update_status.call_args.kwargs["status"], "completed")


if __name__ == "__main__":
    unittest.main()
