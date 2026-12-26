import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.app.services import ai_recordings


class RecordingTest(unittest.TestCase):
    def record(self, value: str) -> bool:
        with tempfile.TemporaryDirectory() as directory:
            with (
                mock.patch.object(ai_recordings, "RECORDINGS_DIR", Path(directory) / "recordings"),
                mock.patch.dict(os.environ, {"ARCHITEC_RECORD_AI": value}),
            ):
                ai_recordings.save_recording(
                    "reasoning.write_report", model="m", request_summary={"prompt": "1 Test St"}, response_text="ok"
                )
                saved = ai_recordings.fixture_path("reasoning.write_report").is_file()
                if saved:
                    self.assertEqual(ai_recordings.load_response_text("reasoning.write_report"), "ok")
                return saved

    def test_customer_data_is_not_saved_by_default(self) -> None:
        self.assertFalse(self.record(""))

    def test_developer_can_turn_recording_on(self) -> None:
        self.assertTrue(self.record("true"))


if __name__ == "__main__":
    unittest.main()
