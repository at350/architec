import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import main
from backend.app.db import connect, init_db
from backend.app.queue import AuditJobQueue
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.tests.factories import make_building, make_readings, make_weather


class OneRunTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        uploads = Path(directory.name) / "uploads"
        conn = connect(Path(directory.name) / "test.db")
        self.addCleanup(conn.close)
        init_db(conn)
        self.repository = AuditRepository(conn, uploads, DocumentStorageService(upload_dir=uploads))
        self.finish = threading.Event()
        self.pipeline = mock.Mock()
        self.pipeline.run.side_effect = lambda audit_id: self.finish.wait(10)
        self.queue = AuditJobQueue(2)
        self.addCleanup(self.queue.close)
        self.addCleanup(self.finish.set)
        for name, value in (("repository", self.repository), ("pipeline", self.pipeline), ("queue", self.queue)):
            patcher = mock.patch.object(main, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(main.app)
        audit = self.client.post("/audits", json={"building": make_building().model_dump()}).json()
        self.url = f"/audits/{audit['audit_id']}"
        self.headers = {"Authorization": f"Bearer {audit['access_token']}"}

    def run_audit(self, _: int = 0) -> str:
        return self.client.post(f"{self.url}/run", headers=self.headers).json()["status"]

    def test_requests_at_the_same_time_start_one_run(self) -> None:
        with ThreadPoolExecutor(8) as pool:
            answers = list(pool.map(self.run_audit, range(16)))
        self.assertEqual(sorted(answers), ["queued"] + ["running"] * 15)
        self.finish.set()
        self.queue.close()
        self.pipeline.run.assert_called_once()

    def test_corrections_wait_for_the_run(self) -> None:
        self.run_audit()
        body = {"readings": [reading.model_dump() for reading in make_readings(make_weather())]}
        response = self.client.post(f"{self.url}/readings/review", headers=self.headers, json=body)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.repository.list_normalized_readings(self.url.split("/")[-1]), [])

    def test_a_refused_start_does_not_block_the_audit(self) -> None:
        def refuse() -> None:
            raise RuntimeError("limit")

        with self.assertRaises(RuntimeError):
            self.queue.enqueue("a", self.fail, refuse)
        self.assertFalse(self.queue.is_running("a"))
        self.assertTrue(self.queue.enqueue("a", self.finish.wait))


if __name__ == "__main__":
    unittest.main()
