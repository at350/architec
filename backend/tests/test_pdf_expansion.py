import base64
import unittest
import zlib
from unittest import mock

from backend.app.services import ocr


def pdf(*streams: bytes) -> bytes:
    parts = [b"stream\n" + base64.a85encode(zlib.compress(stream), adobe=True) + b"\nendstream" for stream in streams]
    return b"%PDF-1.4\n" + b"\n".join(parts)


class PdfExpansionTest(unittest.TestCase):
    def test_normal_text_is_read(self) -> None:
        self.assertEqual(ocr._extract_pdf_strings(pdf(b"(Usage) Tj", b"(100) Tj")), ["Usage", "100"])

    def test_one_stream_cannot_fill_the_memory(self) -> None:
        with mock.patch.object(ocr, "MAX_EXPANDED_PDF_BYTES", 1000):
            self.assertEqual(ocr._extract_pdf_strings(pdf(b"(a) Tj", b" " * 100_000)), [])

    def test_many_streams_share_one_limit(self) -> None:
        with mock.patch.object(ocr, "MAX_EXPANDED_PDF_BYTES", 1000):
            self.assertEqual(ocr._extract_pdf_strings(pdf(*[b" " * 400] * 3)), [])

    def test_damaged_stream_is_skipped(self) -> None:
        cut = zlib.compress(b"(cut) Tj" * 50)[:-8]
        damaged = b"stream\n" + base64.a85encode(cut, adobe=True) + b"\nendstream\n"
        self.assertEqual(ocr._extract_pdf_strings(damaged + pdf(b"(ok) Tj")), ["ok"])


if __name__ == "__main__":
    unittest.main()
