import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.storage import DocumentStorageService


def store(directory: str, **settings: str):
    service = DocumentStorageService(upload_dir=Path(directory), supabase_url="https://storage.example", **settings)
    return service.store_bytes(
        audit_id="audit", document_id="document", filename="bill.pdf", mime_type="application/pdf", content=b"%PDF-1.4"
    )


class StorageWarningTests(unittest.TestCase):
    def test_failed_upload_keeps_the_file_and_hides_the_server_details(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(DocumentStorageService, "_upload_to_supabase", side_effect=RuntimeError("bucket secret-name")),
                self.assertLogs("backend.app.storage", "ERROR") as logs,
            ):
                stored = store(directory, supabase_service_role_key="key")
            self.assertEqual(stored.local_path.read_bytes(), b"%PDF-1.4")
        self.assertEqual(len(stored.warnings), 1)
        self.assertNotIn("secret-name", stored.warnings[0])
        self.assertIn("secret-name", logs.output[0])

    def test_missing_key_is_named_only_in_the_server_log(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertLogs("backend.app.storage", "WARNING") as logs:
                stored = store(directory)
        self.assertNotIn("SUPABASE", stored.warnings[0])
        self.assertIn("SUPABASE_SERVICE_ROLE_KEY", logs.output[0])


if __name__ == "__main__":
    unittest.main()
