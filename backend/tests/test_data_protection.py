import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import main
from backend.app.db import connect, init_db
from backend.app.repository import AuditNotFound, AuditRepository
from backend.app.storage import DocumentStorageService

BUILDING = {
    "address": "1 Test St",
    "lat": 42.0,
    "lng": -87.6,
    "buildingType": "Office",
    "squareFeet": 10000,
    "yearBuilt": 1990,
    "floors": 2,
    "operatingHours": 50,
    "hvacType": "Gas furnace",
    "lightingType": "LED",
}
AUDIT_ROUTES = [
    ("DELETE", ""),
    ("POST", "files"),
    ("POST", "run"),
    ("GET", "status"),
    ("GET", "results"),
    ("POST", "readings/review"),
]


class AuditApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        conn = connect(self.root / "test.db")
        self.addCleanup(conn.close)
        init_db(conn)
        repository = AuditRepository(
            conn, self.root / "uploads", DocumentStorageService(upload_dir=self.root / "uploads")
        )
        patcher = mock.patch.object(main, "repository", repository)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.repository = repository
        self.client = TestClient(main.app)

    def create(self) -> tuple[str, dict[str, str]]:
        body = self.client.post("/audits", json={"building": BUILDING}).json()
        return body["audit_id"], {"Authorization": f"Bearer {body['access_token']}"}


class AuditAccessTest(AuditApiTestCase):
    def test_owner_has_access(self) -> None:
        audit_id, headers = self.create()
        self.assertEqual(self.client.get(f"/audits/{audit_id}/status", headers=headers).status_code, 200)

    def test_every_route_refuses_other_callers(self) -> None:
        audit_id, _ = self.create()
        _, other_headers = self.create()
        for method, route in AUDIT_ROUTES:
            for headers in ({}, other_headers, {"Authorization": "Bearer wrong"}):
                with self.subTest(route=route, headers=headers):
                    response = self.client.request(method, f"/audits/{audit_id}/{route}".rstrip("/"), headers=headers)
                    self.assertEqual(response.status_code, 401)

    def test_no_audit_route_is_missing_from_the_list(self) -> None:
        paths = main.app.openapi()["paths"]
        found = {
            (method.upper(), path.removeprefix("/audits/{audit_id}").lstrip("/"))
            for path, methods in paths.items()
            if path.startswith("/audits/{audit_id}")
            for method in methods
        }
        self.assertEqual(found, set(AUDIT_ROUTES))

    def test_unknown_audit_and_wrong_token_look_the_same(self) -> None:
        audit_id, _ = self.create()
        headers = {"Authorization": "Bearer wrong"}
        known = self.client.get(f"/audits/{audit_id}/status", headers=headers)
        unknown = self.client.get(f"/audits/{uuid.uuid4()}/status", headers=headers)
        self.assertEqual((known.status_code, known.json()), (unknown.status_code, unknown.json()))

    def test_errors_do_not_show_internal_text(self) -> None:
        audit_id, headers = self.create()
        response = self.client.get(f"/audits/{audit_id}/results", headers=headers)
        self.assertEqual((response.status_code, response.json()), (404, {"detail": "This audit has no results yet."}))
        # The audit can disappear after the access check.
        with mock.patch.object(self.repository, "get_status", side_effect=AuditNotFound(audit_id)):
            response = self.client.get(f"/audits/{audit_id}/status", headers=headers)
        self.assertEqual((response.status_code, response.json()), (404, {"detail": "This audit does not exist."}))

    def test_token_is_not_stored_in_clear_text(self) -> None:
        _, headers = self.create()
        token = headers["Authorization"].removeprefix("Bearer ")
        self.assertNotIn(token.encode(), (self.root / "test.db").read_bytes())

    def test_upload_stays_in_the_audit_directory_and_hides_its_location(self) -> None:
        audit_id, headers = self.create()
        response = self.client.post(
            f"/audits/{audit_id}/files", headers=headers, files={"files": ("../../my bill.pdf", b"%PDF-1.4", "application/pdf")}
        )
        self.assertEqual(response.status_code, 200)
        document = response.json()["uploaded"][0]
        self.assertFalse({"storage_path", "storage_url", "storage_object_path"} & document.keys())
        stored = [path for path in self.root.rglob("*") if path.is_file() and path.suffix == ".pdf"]
        self.assertEqual([path.parent for path in stored], [self.root / "uploads" / audit_id])

    def test_old_database_is_upgraded_and_old_audits_stay_closed(self) -> None:
        conn = connect(self.root / "old.db")
        self.addCleanup(conn.close)
        init_db(conn)
        conn.execute("ALTER TABLE audit_run DROP COLUMN access_token_hash")
        conn.execute("INSERT INTO audit_run VALUES ('old', 'b', 'completed', 'completed', 100, '[]', NULL, '{}', 'x', 'x')")
        init_db(conn)
        repository = AuditRepository(conn, self.root / "uploads", self.repository.storage_service)
        self.assertFalse(repository.verify_access("old", ""))


class SupabaseUploadTest(unittest.TestCase):
    def store(self, key: str):
        with tempfile.TemporaryDirectory() as directory:
            service = DocumentStorageService(
                upload_dir=Path(directory), supabase_url="https://example.invalid", supabase_service_role_key=key
            )
            with mock.patch("backend.app.storage.request.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.status = 200
                stored = service.store_bytes(
                    audit_id="a", document_id="d", filename="bill.pdf", mime_type="application/pdf", content=b"x"
                )
            return stored, urlopen

    def test_no_upload_without_the_service_role_key(self) -> None:
        stored, urlopen = self.store("")
        urlopen.assert_not_called()
        self.assertEqual(stored.storage_provider, "local")
        self.assertTrue(stored.warnings)

    def test_upload_does_not_replace_files(self) -> None:
        stored, urlopen = self.store("service-key")
        sent = urlopen.call_args.args[0]
        self.assertEqual(stored.storage_provider, "supabase")
        self.assertEqual(sent.get_header("Authorization"), "Bearer service-key")
        self.assertIsNone(sent.get_header("X-upsert"))


if __name__ == "__main__":
    unittest.main()
