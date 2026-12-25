import re
import unittest

from backend.app.config import REPO_ROOT

# Not for contributors: values from the host, an old name, and a setting that has no effect.
NOT_LISTED = {"NODE_ENV", "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_ELEVENLABS_WIDGET_PLACEMENT"}
READ_SETTING = re.compile(r"""process\.env\.([A-Z_]+)|(?:getenv|_env_bool)\(\s*["']([A-Z_]+)["']""")


class SettingsFileTest(unittest.TestCase):
    def test_example_file_lists_each_setting_of_the_code(self) -> None:
        sources = [
            *(REPO_ROOT / "backend" / "app").rglob("*.py"),
            *(path for path in (REPO_ROOT / "src").rglob("*.ts*") if ".test." not in path.name),
        ]
        used = {a or b for path in sources for a, b in READ_SETTING.findall(path.read_text(encoding="utf-8"))}
        text = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        listed = set(re.findall(r"^#?([A-Z_]+)=", text, re.MULTILINE))
        self.assertEqual(sorted(used - NOT_LISTED - listed), [], "Add these settings to .env.example")
        self.assertEqual(sorted(listed - used), [], "Remove these settings from .env.example")


if __name__ == "__main__":
    unittest.main()
