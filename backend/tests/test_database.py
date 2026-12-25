import os
import tempfile
import threading
import unittest
from pathlib import Path

from backend.app.ai_budget import AIBudget, AIBudgetReached
from backend.app.db import PostgresDatabase, connect, init_db
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.app.usage import DailyLimitReached, VisitorUsage
from backend.tests.factories import make_building, make_readings, make_weather

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")


class DatabaseTestCase(unittest.TestCase):
    """A repository on an empty database."""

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


class SqliteDatabaseTest(DatabaseTestCase):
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

    def test_second_start_keeps_the_audits(self) -> None:
        audit_id, _, token = self.repository.create_audit(make_building())
        other = self.open_database()
        init_db(other)
        reopened = AuditRepository(other, self.root / "uploads", self.repository.storage_service)
        self.assertTrue(reopened.verify_access(audit_id, token))
        self.assertFalse(reopened.verify_access(audit_id, "wrong"))
        self.assertEqual(reopened.get_building(audit_id), make_building())

    def test_status_is_updated(self) -> None:
        audit_id, _, _ = self.repository.create_audit(make_building())
        self.repository.update_status(
            audit_id, status="failed", stage="failed", progress=100, warnings=["Is 100% ok?"], error="It stopped?"
        )
        status = self.repository.get_status(audit_id)
        self.assertEqual((status.status, status.progress, status.error), ("failed", 100, "It stopped?"))
        self.assertEqual(status.warning_messages, ["Is 100% ok?"])

    def test_document_is_saved(self) -> None:
        audit_id, _, _ = self.repository.create_audit(make_building())
        document = self.repository.save_uploaded_bytes(audit_id, "bill.pdf", "application/pdf", b"%PDF")
        self.assertEqual(self.repository.list_documents(audit_id), [document])

    def test_calls_at_the_same_time_keep_the_ai_limit(self) -> None:
        budget = AIBudget(self.conn, monthly_limit_usd=5, input_usd_per_million=1, output_usd_per_million=1)

        def call() -> None:
            budget.reserve(model="m", input_tokens=1_000_000, max_output_tokens=0)

        errors = self.run_in_threads([call] * 8)
        self.assertEqual([type(error) for error in errors], [AIBudgetReached] * 3)
        self.assertEqual(budget.spent_this_month(), 5)

    def test_audits_at_the_same_time_keep_the_daily_limit(self) -> None:
        usage = VisitorUsage(self.conn)
        errors = self.run_in_threads([lambda: usage.record("audit_start", "8.8.8.8", 3)] * 8)
        self.assertEqual([type(error) for error in errors], [DailyLimitReached] * 5)
        self.assertEqual(usage.count("audit_start", "8.8.8.8"), 3)

    def test_lists_are_replaced_and_keep_their_order(self) -> None:
        audit_id, _, _ = self.repository.create_audit(make_building())
        weather = make_weather()
        readings = make_readings(weather)
        for order in (1, -1):
            self.repository.save_weather(audit_id, weather[::order])
            self.repository.save_normalized_readings(audit_id, readings[::order])
            self.assertEqual(self.repository.list_weather(audit_id), weather[::order])
            self.assertEqual(self.repository.list_normalized_readings(audit_id), readings[::order])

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
        with self.assertRaisesRegex(Exception, "(?i)unique"):
            self.conn.execute(insert, (audit_id, "{}", "x"))
        self.assertIsNone(self.conn.execute("SELECT * FROM audit_report").fetchone())

        def update() -> None:
            self.repository.update_status(audit_id, status="running", stage="ocr", progress=1)

        self.assertEqual(self.run_in_threads([update]), [])


class IndexTest(DatabaseTestCase):
    def test_no_request_reads_the_rows_of_all_audits(self) -> None:
        tables = [
            row["name"]
            for row in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
            if any(column["name"] == "audit_id" for column in self.conn.execute(f"PRAGMA table_info({row['name']})"))
        ]
        self.assertGreater(len(tables), 5)
        queries = [f"SELECT * FROM {table} WHERE audit_id = 'a'" for table in tables]
        queries += [
            "SELECT COUNT(*) FROM visitor_event WHERE kind = 'k' AND visitor = 'v' AND created_at > '2026'",
            "DELETE FROM visitor_event WHERE created_at <= '2026'",
            "SELECT SUM(cost_usd) FROM api_usage WHERE created_at >= '2026'",
        ]
        for query in queries:
            with self.subTest(query=query):
                plan = self.conn.execute(f"EXPLAIN QUERY PLAN {query}").fetchone()["detail"]
                self.assertTrue(plan.startswith("SEARCH"), plan)


@unittest.skipUnless(TEST_DATABASE_URL, "TEST_DATABASE_URL is not set")
class PostgresDatabaseTest(SqliteDatabaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(self.drop_schema)

    def open_database(self):
        conn = connect(TEST_DATABASE_URL)
        self.assertIsInstance(conn, PostgresDatabase)
        self.addCleanup(conn.close)
        return conn

    def drop_schema(self) -> None:
        self.conn.execute("DROP SCHEMA architec CASCADE")
        self.conn.commit()

    def test_tables_are_not_in_the_public_schema(self) -> None:
        rows = self.conn.execute(
            "SELECT DISTINCT table_schema AS name FROM information_schema.tables WHERE table_name = ?", ("audit_run",)
        ).fetchall()
        self.assertEqual([row["name"] for row in rows], ["architec"])


if __name__ == "__main__":
    unittest.main()
