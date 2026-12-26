import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.app.services import weather_fixtures


class WeatherRecordingTests(unittest.TestCase):
    def _recorded_with(self, value: str) -> bool:
        with tempfile.TemporaryDirectory() as directory:
            recordings = Path(directory) / "recordings"
            with (
                mock.patch.object(weather_fixtures, "RECORDINGS_DIR", recordings),
                mock.patch.object(weather_fixtures, "FIXTURE_PATH", recordings / "monthly_features.json"),
                mock.patch.dict("os.environ", {"ARCHITEC_RECORD_WEATHER": value}),
            ):
                weather_fixtures.save_fixture(["2025-01"], [])
            return recordings.exists()

    def test_an_audit_does_not_write_a_recording(self):
        # In the Docker image, the backend cannot write to this directory, and each audit failed.
        self.assertFalse(self._recorded_with(""))

    def test_a_developer_can_record(self):
        self.assertTrue(self._recorded_with("true"))
