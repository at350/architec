import dataclasses
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import limits, main
from backend.app.db import connect, init_db
from backend.app.repository import AuditRepository
from backend.app.storage import DocumentStorageService
from backend.tests.factories import make_building

PDF = b"%PDF-1.4 test"


class UploadLimitTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.uploads = Path(directory.name) / "uploads"
        conn = connect(Path(directory.name) / "test.db")
        self.addCleanup(conn.close)
        init_db(conn)
        self.storage = DocumentStorageService(upload_dir=self.uploads)
        repository = AuditRepository(conn, self.uploads, self.storage)
        small = dataclasses.replace(main.settings, max_files_per_audit=2, max_file_mb=1)
        for target, name, value in (
            (main, "repository", repository),
            (main, "settings", small),
            (limits, "settings", small),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(main.app)
        body = self.client.post("/audits", json={"building": make_building().model_dump()}).json()
        self.url = f"/audits/{body['audit_id']}/files"
        self.headers = {"Authorization": f"Bearer {body['access_token']}"}

    def upload(self, *contents: bytes):
        files = [("files", (f"bill-{index}.pdf", content, "application/pdf")) for index, content in enumerate(contents)]
        return self.client.post(self.url, headers=self.headers, files=files)

    def saved_files(self) -> int:
        return sum(path.is_file() for path in self.uploads.rglob("*"))

    def test_files_in_the_limits_are_saved(self) -> None:
        self.assertEqual(self.upload(PDF, PDF + b" " * (1024 * 1024 - len(PDF))).status_code, 200)
        self.assertEqual(self.saved_files(), 2)

    def test_one_large_file_refuses_the_full_upload(self) -> None:
        response = self.upload(PDF, PDF + b" " * 1024 * 1024)
        self.assertEqual(response.status_code, 413)
        self.assertIn("bill-1.pdf", response.json()["detail"])
        self.assertEqual(self.saved_files(), 0)

    def test_type_comes_from_the_content(self) -> None:
        for content, expected in (
            (PDF, "application/pdf"),
            (b"\x89PNG\r\n\x1a\n", "image/png"),
            (b"\xff\xd8\xff\xe0", "image/jpeg"),
            (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
            (b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic", "image/heic"),
            (b"\x00\x00\x00\x18ftypmif1\x00\x00\x00\x00mif1heic", "image/heif"),
        ):
            self.assertEqual(limits.detect_file_type(content), expected)
        document = self.upload(b"\xff\xd8\xff\xe0").json()["uploaded"][0]
        self.assertEqual(document["mime_type"], "image/jpeg")

    def test_other_files_are_refused(self) -> None:
        avif = b"\x00\x00\x00\x18ftypmif1\x00\x00\x00\x00mif1avif"
        video = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isomheic"
        for content in (b"", b"\x00" * 2000, b"<html></html>", avif, video):
            response = self.upload(PDF, content)
            self.assertEqual(response.status_code, 415)
            self.assertIn("bill-1.pdf", response.json()["detail"])
        self.assertEqual(self.saved_files(), 0)

    def test_slow_storage_does_not_stop_other_requests(self) -> None:
        started, finish = Event(), Event()
        store_bytes = self.storage.store_bytes

        def slow_store(**kwargs):
            started.set()
            finish.wait(10)
            return store_bytes(**kwargs)

        # The "with" block gives all requests one event loop, as on the server.
        with mock.patch.object(self.storage, "store_bytes", slow_store), self.client, ThreadPoolExecutor(3) as pool:
            try:
                first = pool.submit(self.upload, PDF)
                self.assertTrue(started.wait(5))
                self.assertEqual(pool.submit(self.client.get, "/health").result(timeout=5).status_code, 200)
                # Two parallel uploads could pass the file limit together.
                self.assertEqual(pool.submit(self.upload, PDF, PDF).result(timeout=5).status_code, 409)
                audit_url = self.url.removesuffix("/files")
                deletion = pool.submit(self.client.delete, audit_url, headers=self.headers)
                self.assertEqual(deletion.result(timeout=5).status_code, 409)
            finally:
                finish.set()
            self.assertEqual(first.result(timeout=5).status_code, 200)
        self.assertEqual(self.upload(PDF).status_code, 200)
        self.assertEqual(self.saved_files(), 2)

    def test_file_limit_counts_earlier_uploads(self) -> None:
        self.assertEqual(self.upload(PDF, PDF).status_code, 200)
        self.assertEqual(self.upload(PDF).status_code, 413)
        self.assertEqual(self.saved_files(), 2)

    def test_large_request_is_stopped(self) -> None:
        self.assertEqual(self.upload(PDF + b" " * 4 * 1024 * 1024).json()["detail"], "The request is too large.")

    def test_large_request_without_a_length_is_stopped(self) -> None:
        sent = 0

        def endless():
            nonlocal sent
            yield b'--x\r\nContent-Disposition: form-data; name="files"; filename="a.pdf"\r\n\r\n'
            for _ in range(8):
                sent += 1
                yield b" " * 1024 * 1024
            yield b"\r\n--x--\r\n"

        headers = {**self.headers, "Content-Type": "multipart/form-data; boundary=x"}
        response = self.client.post(self.url, headers=headers, content=endless())
        self.assertEqual(response.status_code, 413)

    def test_large_json_is_stopped(self) -> None:
        response = self.client.post("/audits", json={"building": "x" * 2 * 1024 * 1024})
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
