import base64
import tempfile
import unittest
import zlib
from datetime import datetime, timezone
from pathlib import Path

from backend.app.schemas import UploadedDocument
from backend.app.services.ocr import OCRService


def make_pdf(strings: list[str]) -> bytes:
    escaped = [value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for value in strings]
    content = "\n".join(f"({value}) Tj" for value in escaped).encode("latin1")
    stream = base64.a85encode(zlib.compress(content), adobe=False) + b"~>"
    return b"%PDF-1.4\n1 0 obj\nstream\n<~" + stream + b"endstream\nendobj\n%%EOF"


class BillParserTests(unittest.TestCase):
    def extract(self, strings: list[str], filename: str = "bill.pdf"):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / filename
            path.write_bytes(make_pdf(strings))
            document = UploadedDocument(
                document_id="doc-1", audit_id="audit-1", filename=filename, mime_type="application/pdf",
                storage_path=str(path), created_at=datetime.now(timezone.utc),
            )
            return OCRService("", "").extract(document)

    def test_electric_bill(self):
        result = self.extract([
            "Billing Period:", "01/01/2025 - 01/31/2025",
            "Electric Usage (kWh)", "12,345",
            "Peak Demand (kW)", "56.7",
            "Supply Charges ($)", "1,000.00",
            "Delivery Charges ($)", "234.50",
        ])
        reading = result.readings[0]
        self.assertEqual((reading.month, reading.kwh, reading.therms), ("2025-01", 12345, 0))
        self.assertEqual((reading.peak_kw, reading.cost), (56.7, 1234.5))

    def test_electric_and_gas_bill(self):
        result = self.extract([
            "Billing Period", "02/01/2025 - 02/28/2025",
            "Usage (kWh)", "10,000",
            "Gas Usage (Therms)", "2,500",
            "Total Utility Charges This Period: $4,321.09",
        ])
        reading = result.readings[0]
        self.assertEqual((reading.month, reading.kwh, reading.therms), ("2025-02", 10000, 2500))
        self.assertEqual(reading.cost, 4321.09)

    def test_month_name_uses_year_from_filename(self):
        result = self.extract(
            ["Billing Month", "March", "Usage (kWh)", "100", "Gas Usage (Therms)", "5", "Total Charges: $20.00"],
            filename="bill_2023.pdf",
        )
        self.assertEqual(result.readings[0].month, "2023-03")

    def test_unknown_document_gives_no_readings(self):
        self.assertEqual(self.extract(["Lunch menu"]).readings, [])


if __name__ == "__main__":
    unittest.main()
