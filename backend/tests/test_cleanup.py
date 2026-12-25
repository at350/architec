import json
import threading
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from backend.app.cleanup import start_cleanup
from backend.app.repository import AUDIT_TABLES
from backend.app.storage import DocumentStorageService
from backend.tests import test_database

MONTH = timedelta(days=30)


class DeleteOldAuditsTest(test_database.DatabaseTestCase):
    def make_audit(self, *, age: timedelta, status: str = "completed", stage: str = "completed") -> str:
        audit_id, _, _ = self.repository.create_audit(test_database.make_building())
        self.repository.save_uploaded_bytes(audit_id, "bill.pdf", "application/pdf", b"%PDF")
        self.repository.save_weather(audit_id, test_database.make_weather())
        self.repository.update_status(audit_id, status=status, stage=stage, progress=50)
        created_at = (datetime.now(UTC) - age).isoformat()
        self.conn.execute("UPDATE audit_run SET created_at = ? WHERE audit_id = ?", (created_at, audit_id))
        self.conn.commit()
        return audit_id

    def rows(self, table: str) -> int:
        return self.conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]

    def use_supabase(self) -> None:
        self.repository.storage_service = DocumentStorageService(
            upload_dir=self.root / "uploads", supabase_url="https://storage.example", supabase_service_role_key="key"
        )

    def test_old_audit_leaves_no_data(self) -> None:
        audit_id = self.make_audit(age=MONTH + timedelta(hours=1))
        self.assertEqual(self.repository.delete_audits_older_than(MONTH), 1)
        self.assertFalse((self.root / "uploads" / audit_id).exists())
        for table in (*AUDIT_TABLES, "building_profile"):
            self.assertEqual(self.rows(table), 0, table)

    def test_newer_audit_stays_complete(self) -> None:
        self.make_audit(age=MONTH + timedelta(hours=1))
        audit_id = self.make_audit(age=MONTH - timedelta(hours=1))
        self.assertEqual(self.repository.delete_audits_older_than(MONTH), 1)
        self.assertEqual(self.repository.get_building(audit_id), test_database.make_building())
        self.assertEqual(self.repository.list_weather(audit_id), test_database.make_weather())
        [document] = self.repository.list_documents(audit_id)
        self.assertEqual((self.root / "uploads" / audit_id / document.storage_path.split("/")[-1]).read_bytes(), b"%PDF")

    def test_audit_in_progress_stays(self) -> None:
        for status, stage in (("running", "ocr"), ("pending", "queued")):
            self.make_audit(age=MONTH * 2, status=status, stage=stage)
        self.assertEqual(self.repository.delete_audits_older_than(MONTH), 0)
        old = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        self.conn.execute("UPDATE audit_run SET updated_at = ?", (old,))
        self.conn.commit()
        self.assertEqual(self.repository.delete_audits_older_than(MONTH), 2)

    def test_supabase_copies_are_deleted(self) -> None:
        self.use_supabase()
        with patch("backend.app.storage.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.status = 200
            audit_id = self.make_audit(age=MONTH * 2)
            [document] = self.repository.list_documents(audit_id)
            urlopen.reset_mock()
            self.assertEqual(self.repository.delete_audits_older_than(MONTH), 1)
        [call] = urlopen.call_args_list
        sent = call.args[0]
        self.assertEqual((sent.method, sent.full_url), ("DELETE", "https://storage.example/storage/v1/object/audit-documents"))
        self.assertEqual(json.loads(sent.data), {"prefixes": [document.storage_object_path]})

    def test_failed_file_deletion_is_tried_again(self) -> None:
        self.use_supabase()
        with patch.object(DocumentStorageService, "_upload_to_supabase"):
            broken, good = self.make_audit(age=MONTH * 2), self.make_audit(age=MONTH * 2)

        def fail_for_one(*, bucket: str, object_paths: list[str]) -> None:
            if object_paths[0].startswith(broken):
                raise RuntimeError("no connection")

        with (
            patch.object(self.repository.storage_service, "_delete_from_supabase", side_effect=fail_for_one),
            self.assertLogs("architec.repository", "ERROR"),
        ):
            self.assertEqual(self.repository.delete_audits_older_than(MONTH), 1)
        self.assertEqual(len(self.repository.list_documents(broken)), 1)
        self.assertEqual(self.repository.list_documents(good), [])
        with patch.object(self.repository.storage_service, "_delete_from_supabase"):
            self.assertEqual(self.repository.delete_audits_older_than(MONTH), 1)

    def test_all_tables_with_audit_data_are_known(self) -> None:
        if isinstance(self.conn, test_database.PostgresDatabase):
            self.skipTest("The tables are the same as in SQLite")
        tables = [row["name"] for row in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        with_audit_id = {
            table
            for table in tables
            if "audit_id" in {row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})")}
        }
        self.assertEqual(with_audit_id, set(AUDIT_TABLES))


@unittest.skipUnless(test_database.TEST_DATABASE_URL, "TEST_DATABASE_URL is not set")
class PostgresDeleteOldAuditsTest(DeleteOldAuditsTest):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(self.drop_schema)

    open_database = test_database.PostgresDatabaseTest.open_database
    drop_schema = test_database.PostgresDatabaseTest.drop_schema


class CleanupThreadTest(unittest.TestCase):
    def test_cleanup_continues_after_a_failure(self) -> None:
        calls, second = [], threading.Event()

        def delete_old() -> int:
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("database is away")
            second.set()
            return 0

        with self.assertLogs("architec.cleanup", "ERROR"):
            stop = start_cleanup(delete_old, seconds=0.01)
            self.addCleanup(stop.set)
            self.assertTrue(second.wait(5))


if __name__ == "__main__":
    unittest.main()
