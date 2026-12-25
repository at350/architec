import threading
import unittest
from datetime import UTC, datetime, timedelta

from backend.app.queue import AuditJobQueue
from backend.app.repository import INTERRUPTED_AFTER, INTERRUPTED_MESSAGE
from backend.tests import test_database


class InterruptedAuditTest(test_database.DatabaseTestCase):
    def make_audit(self, *, status: str, stage: str, age: timedelta) -> str:
        audit_id, _, _ = self.repository.create_audit(test_database.make_building())
        self.repository.update_status(audit_id, status=status, stage=stage, progress=10)
        updated_at = (datetime.now(UTC) - age).isoformat()
        self.conn.execute("UPDATE audit_run SET updated_at = ? WHERE audit_id = ?", (updated_at, audit_id))
        self.conn.commit()
        return audit_id

    def test_audit_without_heartbeat_fails_with_a_clear_message(self) -> None:
        for status, stage in (("running", "ocr"), ("pending", "queued")):
            with self.subTest(stage=stage):
                audit_id = self.make_audit(status=status, stage=stage, age=INTERRUPTED_AFTER * 2)
                result = self.repository.get_status(audit_id)
                self.assertEqual((result.status, result.error), ("failed", INTERRUPTED_MESSAGE))

    def test_other_audits_do_not_change(self) -> None:
        old = INTERRUPTED_AFTER * 2
        for status, stage, age in (
            ("running", "ocr", timedelta()),
            ("pending", "created", old),
            ("completed", "completed", old),
            ("needs_review", "needs_review", old),
        ):
            with self.subTest(status=status, stage=stage):
                audit_id = self.make_audit(status=status, stage=stage, age=age)
                self.assertEqual(self.repository.get_status(audit_id).status, status)

    def test_heartbeat_keeps_a_slow_audit_alive(self) -> None:
        audit_id = self.make_audit(status="running", stage="ocr", age=INTERRUPTED_AFTER * 2)
        sent, finish = threading.Event(), threading.Event()

        def on_heartbeat(audit_ids: list[str]) -> None:
            self.repository.keep_alive(audit_ids)
            sent.set()

        queue = AuditJobQueue(1, on_heartbeat=on_heartbeat, heartbeat_seconds=0.01)
        self.addCleanup(queue.close)
        self.addCleanup(finish.set)
        queue.enqueue(audit_id, finish.wait)
        self.assertTrue(sent.wait(5))
        self.assertEqual(self.repository.get_status(audit_id).status, "running")

    def test_heartbeats_continue_after_a_failure(self) -> None:
        calls, second, finish = [], threading.Event(), threading.Event()

        def on_heartbeat(audit_ids: list[str]) -> None:
            calls.append(audit_ids)
            if len(calls) == 1:
                raise RuntimeError("no database")
            second.set()

        queue = AuditJobQueue(1, on_heartbeat=on_heartbeat, heartbeat_seconds=0.01)
        self.addCleanup(queue.close)
        self.addCleanup(finish.set)
        queue.enqueue("a", finish.wait)
        with self.assertLogs("architec.queue", "ERROR"):
            self.assertTrue(second.wait(5))


if __name__ == "__main__":
    unittest.main()
