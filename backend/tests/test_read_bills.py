import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from backend.app.ai_budget import AIBudgetReached
from backend.app.pipeline import MAX_BILLS_AT_THE_SAME_TIME, AuditPipeline


def read_bills(extract, count: int) -> list:
    pipeline = AuditPipeline(MagicMock(), SimpleNamespace(extract=extract), MagicMock(), MagicMock(), MagicMock())
    try:
        return pipeline._read_bills(list(range(count)))
    finally:
        pipeline._bill_readers.shutdown()


class ReadBillsTests(unittest.TestCase):
    def test_reads_bills_at_the_same_time_and_keeps_their_sequence(self) -> None:
        # Each group continues only when all its bills are open. One after the other, the wait fails.
        group = threading.Barrier(MAX_BILLS_AT_THE_SAME_TIME)

        def extract(document: int) -> int:
            group.wait(5)
            return document

        count = MAX_BILLS_AT_THE_SAME_TIME * 2
        self.assertEqual(read_bills(extract, count), list(range(count)))

    def test_does_not_read_more_bills_after_a_failure(self) -> None:
        calls = []
        release = threading.Event()

        def extract(document: int) -> None:
            calls.append(document)
            if document == 0:
                raise AIBudgetReached
            release.wait(0.5)

        with self.assertRaises(AIBudgetReached):
            read_bills(extract, 20)
        self.assertLessEqual(len(calls), MAX_BILLS_AT_THE_SAME_TIME + 1)


if __name__ == "__main__":
    unittest.main()
