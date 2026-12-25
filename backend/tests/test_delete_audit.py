import json
import unittest
from unittest import mock
from urllib.error import URLError

from backend.app import main
from backend.app.repository import AUDIT_DATA_TABLES
from backend.app.storage import DocumentStorageService
from backend.tests.test_data_protection import AuditApiTestCase


class DeleteAuditTest(AuditApiTestCase):
    def upload(self, audit_id: str, headers: dict[str, str]) -> None:
        response = self.client.post(
            f"/audits/{audit_id}/files", headers=headers, files={"files": ("bill.pdf", b"%PDF-1.4 bill", "application/pdf")}
        )
        self.assertEqual(response.status_code, 200)

    def rows(self, table: str) -> int:
        return self.repository.conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]

    def test_deletes_all_data_of_this_audit_only(self) -> None:
        audit_id, headers = self.create()
        other_id, other_headers = self.create()
        self.upload(audit_id, headers)
        self.upload(other_id, other_headers)

        self.assertEqual(self.client.delete(f"/audits/{audit_id}", headers=headers).status_code, 204)

        self.assertFalse((self.root / "uploads" / audit_id).exists())
        self.assertTrue(any((self.root / "uploads" / other_id).iterdir()))
        self.assertEqual([self.rows(t) for t in ("audit_run", "building_profile", "uploaded_document")], [1, 1, 1])
        self.assertEqual(self.client.get(f"/audits/{audit_id}/status", headers=headers).status_code, 401)
        self.assertEqual(self.client.get(f"/audits/{other_id}/status", headers=other_headers).status_code, 200)

    def test_the_list_has_every_table_with_audit_data(self) -> None:
        tables = [
            row["name"]
            for row in self.repository.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        ]
        with_audit_id = {
            table
            for table in tables
            if "audit_id" in {row["name"] for row in self.repository.conn.execute(f"PRAGMA table_info({table})").fetchall()}
        }
        self.assertEqual(with_audit_id, {"audit_run", *AUDIT_DATA_TABLES})

    def test_does_not_delete_an_audit_that_runs(self) -> None:
        audit_id, headers = self.create()
        self.repository.update_status(audit_id, status="pending", stage="queued", progress=8)
        self.assertEqual(self.client.delete(f"/audits/{audit_id}", headers=headers).status_code, 409)
        self.assertEqual(self.rows("audit_run"), 1)

    def test_keeps_the_audit_if_the_stored_copies_cannot_be_deleted(self) -> None:
        audit_id, headers = self.create()
        storage = DocumentStorageService(
            upload_dir=self.root / "uploads", supabase_url="https://storage.example", supabase_service_role_key="test"
        )
        self.repository.storage_service = storage
        with mock.patch.object(storage, "_upload_to_supabase"):
            self.upload(audit_id, headers)

        with mock.patch("backend.app.storage.request.urlopen", side_effect=URLError("offline")):
            with self.assertLogs(main.logger, "ERROR"):
                response = self.client.delete(f"/audits/{audit_id}", headers=headers)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.rows("uploaded_document"), 1)

        with mock.patch("backend.app.storage.request.urlopen") as urlopen:
            self.assertEqual(self.client.delete(f"/audits/{audit_id}", headers=headers).status_code, 204)
        sent = urlopen.call_args.args[0]
        self.assertEqual((sent.method, sent.full_url), ("DELETE", "https://storage.example/storage/v1/object/audit-documents"))
        self.assertTrue(json.loads(sent.data)["prefixes"][0].startswith(f"{audit_id}/"))


if __name__ == "__main__":
    unittest.main()
