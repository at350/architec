import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from backend.app.db import connect, init_db
from backend.app.pipeline import AuditInputError, AuditPipeline
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.tests.factories import make_building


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


class RestoreFileTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.uploads = Path(directory.name) / "uploads"
        conn = connect(Path(directory.name) / "test.db")
        self.addCleanup(conn.close)
        init_db(conn)
        service = DocumentStorageService(
            upload_dir=self.uploads, supabase_url="https://storage.example", supabase_service_role_key="key"
        )
        self.repository = AuditRepository(conn, self.uploads, service)

    def upload_and_release(self):
        """Upload a bill, then delete the local files as a new release does."""
        audit_id, _, _ = self.repository.create_audit(make_building())
        with patch.object(DocumentStorageService, "_upload_to_supabase"):
            document = self.repository.save_uploaded_bytes(audit_id, "my bill.pdf", "application/pdf", b"%PDF-1.4")
        shutil.rmtree(self.uploads)
        return document

    def test_file_comes_back_from_supabase(self) -> None:
        document = self.upload_and_release()
        with patch("backend.app.storage.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"%PDF-1.4"
            restored = self.repository.storage_service.restore_file(document)
            self.assertEqual(Path(restored.storage_path).read_bytes(), b"%PDF-1.4")
            self.repository.storage_service.restore_file(restored)
        # The second call uses the file on the disk.
        urlopen.assert_called_once()
        sent = urlopen.call_args.args[0]
        self.assertEqual((sent.get_method(), sent.get_header("Authorization")), ("GET", "Bearer key"))
        self.assertTrue(sent.full_url.endswith(f"/object/audit-documents/{document.storage_object_path}"))

    def test_lost_file_gives_the_visitor_a_clear_message(self) -> None:
        document = self.upload_and_release()
        pipeline = AuditPipeline(self.repository, None, None, None, None)
        missing = HTTPError("url", 400, "", {}, io.BytesIO(b'{"statusCode":"404","error":"not_found"}'))
        with patch("backend.app.storage.request.urlopen", side_effect=missing):
            with self.assertRaisesRegex(AuditInputError, "no longer has the file my bill.pdf"):
                pipeline.run(document.audit_id)
        self.assertIn("my bill.pdf", self.repository.get_status(document.audit_id).error)

    def test_other_storage_errors_are_not_called_a_lost_file(self) -> None:
        document = self.upload_and_release()
        failure = HTTPError("url", 503, "", {}, io.BytesIO(b"busy"))
        with patch("backend.app.storage.request.urlopen", side_effect=failure):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                self.repository.storage_service.restore_file(document)


if __name__ == "__main__":
    unittest.main()
