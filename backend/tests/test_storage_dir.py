import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class StorageDirectoryTests(unittest.TestCase):
    def _paths(self, storage_dir: str) -> list[str]:
        script = "from backend.app.config import settings as s; print(s.database_path); print(s.upload_dir)"
        env = {**os.environ, "ARCHITEC_STORAGE_DIR": storage_dir}
        result = subprocess.run([sys.executable, "-c", script], cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=True)
        return result.stdout.split("\n")[:2]

    def test_a_server_can_keep_audits_and_bills_on_a_volume(self):
        self.assertEqual(self._paths("/storage"), ["/storage/auditai.db", "/storage/uploads"])

    def test_the_default_is_the_data_directory(self):
        data = REPO_ROOT / "backend" / "data"
        self.assertEqual(self._paths(""), [str(data / "auditai.db"), str(data / "uploads")])
