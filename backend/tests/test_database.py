import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from backend.app.db import connect, init_db
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.tests.factories import make_building


class SqliteDatabaseTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.conn = self.open_database()
        init_db(self.conn)
        uploads = self.root / "uploads"
        self.repository = AuditRepository(self.conn, uploads, DocumentStorageService(upload_dir=uploads))

    def open_database(self):
        conn = connect(self.root / "test.db")
        self.addCleanup(conn.close)
        return conn

    def run_in_threads(self, targets) -> list[Exception]:
        errors = []

        def run(target) -> None:
            try:
                target()
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=run, args=(target,)) for target in targets]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return errors

    def test_threads_can_use_the_database_at_the_same_time(self) -> None:
        audit_ids = [self.repository.create_audit(make_building())[0] for _ in range(4)]

        def write(audit_id: str) -> None:
            for progress in range(20):
                self.repository.update_status(audit_id, status="running", stage="ocr", progress=progress)
                self.repository.get_status(audit_id)

        errors = self.run_in_threads([lambda audit_id=audit_id: write(audit_id) for audit_id in audit_ids])
        self.assertEqual(errors, [])
        self.assertEqual({self.repository.get_status(audit_id).progress for audit_id in audit_ids}, {19})

    def test_failed_statement_is_undone_and_does_not_lock_the_database(self) -> None:
        audit_id, _, _ = self.repository.create_audit(make_building())
        insert = "INSERT INTO audit_report (audit_id, payload_json, created_at) VALUES (?, ?, ?)"
        self.conn.execute(insert, (audit_id, "{}", "x"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(insert, (audit_id, "{}", "x"))
        self.assertIsNone(self.conn.execute("SELECT * FROM audit_report").fetchone())
        update = lambda: self.repository.update_status(audit_id, status="running", stage="ocr", progress=1)
        self.assertEqual(self.run_in_threads([update]), [])


if __name__ == "__main__":
    unittest.main()
