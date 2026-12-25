import dataclasses
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import main, usage
from backend.app.db import connect, init_db
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.tests.factories import make_building


class DailyLimitTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        uploads = Path(directory.name) / "uploads"
        self.conn = connect(Path(directory.name) / "test.db")
        self.addCleanup(self.conn.close)
        init_db(self.conn)
        self.usage = usage.VisitorUsage(self.conn)
        self.queue = mock.Mock()
        self.queue.enqueue.side_effect = lambda audit_id, fn, prepare: prepare() or True
        self.patch("repository", AuditRepository(self.conn, uploads, DocumentStorageService(upload_dir=uploads)))
        self.patch("visitor_usage", self.usage)
        self.patch("queue", self.queue)
        self.patch(
            "settings",
            dataclasses.replace(main.settings, daily_audits_per_visitor=3, daily_new_audits_per_visitor=5),
        )
        self.client = TestClient(main.app)

    def patch(self, name: str, value: object) -> None:
        patcher = mock.patch.object(main, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def create(self, address: str):
        return self.client.post(
            "/audits", json={"building": make_building().model_dump()}, headers={"X-Visitor-Address": address}
        )

    def start(self, audit, address: str, route: str = "run", **kwargs):
        body = audit.json()
        headers = {"Authorization": f"Bearer {body['access_token']}", "X-Visitor-Address": address}
        return self.client.post(f"/audits/{body['audit_id']}/{route}", headers=headers, **kwargs)

    def test_a_visitor_can_start_three_audits(self) -> None:
        audits = [self.create("8.8.8.8") for _ in range(4)]
        codes = [self.start(audit, "8.8.8.8").status_code for audit in audits]
        self.assertEqual(codes, [200, 200, 200, 429])
        self.assertIn("maximum of 3 audits", self.create("8.8.8.8").json()["detail"])
        self.assertEqual(self.start(self.create("9.9.9.9"), "9.9.9.9").status_code, 200)

    def test_new_runs_of_one_audit_are_counted(self) -> None:
        audit = self.create("8.8.8.8")
        self.assertEqual([self.start(audit, "8.8.8.8").status_code for _ in range(4)], [200, 200, 200, 429])
        self.assertEqual(
            self.start(audit, "8.8.8.8", "readings/review", json={"readings": []}).status_code, 429
        )

    def test_a_running_audit_is_not_counted_again(self) -> None:
        self.queue.enqueue.side_effect = None
        self.queue.enqueue.return_value = False
        self.start(self.create("8.8.8.8"), "8.8.8.8")
        self.assertEqual(self.usage.count("audit_start", "8.8.8.8"), 0)

    def test_new_audits_have_a_limit(self) -> None:
        self.assertEqual([self.create("8.8.8.8").status_code for _ in range(6)], [200] * 5 + [429])

    def test_unknown_and_local_visitors_have_no_limit(self) -> None:
        for address in ("", "127.0.0.1", "10.0.0.5", "wrong"):
            self.assertEqual({self.create(address).status_code for _ in range(6)}, {200})

    def test_old_events_are_deleted(self) -> None:
        old = (datetime.now(UTC) - timedelta(hours=25)).isoformat()
        for index in range(3):
            self.conn.execute(
                "INSERT INTO visitor_event (event_id, kind, visitor, created_at) VALUES (?, 'audit_start', '8.8.8.8', ?)",
                (str(index), old),
            )
        self.usage.record("audit_start", "8.8.8.8", 3)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) AS total FROM visitor_event").fetchone()["total"], 1)

    def test_parallel_starts_cannot_pass_the_limit(self) -> None:
        def attempt(_: int) -> bool:
            try:
                self.usage.record("audit_start", "8.8.8.8", 3)
                return True
            except usage.DailyLimitReached:
                return False

        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(40))), 3)


class VisitorAddressTest(unittest.TestCase):
    def test_addresses(self) -> None:
        for address, expected in (
            ("8.8.8.8", "8.8.8.8"),
            ("::ffff:8.8.8.8", "8.8.8.8"),
            ("2600:1700:1:2:3:4:5:6", "2600:1700:1:2::/64"),
            ("192.168.1.1", None),
            ("::1", None),
            (None, None),
        ):
            with self.subTest(address=address):
                self.assertEqual(usage.normalize_visitor(address), expected)


if __name__ == "__main__":
    unittest.main()
