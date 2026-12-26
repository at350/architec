from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_ROOT / "data"


def _load_dotenv_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if not key:
            continue

        if value and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]

        os.environ.setdefault(key, value)


for dotenv_name in (".env", ".env.local"):
    _load_dotenv_file(REPO_ROOT / dotenv_name)


def _accept_old_names() -> None:
    """The settings started with AUDITAI_ before. The old names still have an effect."""
    for name, value in list(os.environ.items()):
        if name.startswith("AUDITAI_"):
            os.environ.setdefault(name.replace("AUDITAI_", "ARCHITEC_", 1), value)


_accept_old_names()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    app_name: str = "Architec backend"
    # A Postgres URL. Empty means the SQLite file at database_path.
    database_url: str = os.getenv("DATABASE_URL", "")
    # The old product name stays in the file name, so that local audits stay available.
    database_path: Path = Path(os.getenv("ARCHITEC_STORAGE_DIR") or DATA_DIR) / "auditai.db"
    upload_dir: Path = Path(os.getenv("ARCHITEC_STORAGE_DIR") or DATA_DIR) / "uploads"
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    # The site makes no more AI calls when their cost in a calendar month reaches this limit.
    monthly_ai_limit_usd: float = float(os.getenv("ARCHITEC_MONTHLY_AI_LIMIT_USD", "50"))
    # Price of gemini-3.8-flash from 1 January 2027. Before that date, Google charges half.
    ai_input_usd_per_million: float = float(os.getenv("ARCHITEC_AI_INPUT_USD_PER_MILLION", "1.50"))
    ai_output_usd_per_million: float = float(os.getenv("ARCHITEC_AI_OUTPUT_USD_PER_MILLION", "7.50"))
    noaa_api_token: str = os.getenv("NOAA_API_TOKEN", "")
    supabase_url: str = os.getenv("SUPABASE_URL", os.getenv("NEXT_PUBLIC_SUPABASE_URL", ""))
    supabase_service_role_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    supabase_storage_bucket: str = os.getenv("SUPABASE_STORAGE_BUCKET", "audit-documents")
    # Use exact model names. A "-latest" name can change its model and price without a release.
    ocr_model: str = os.getenv("ARCHITEC_OCR_MODEL", "gemini-3.8-flash")
    reasoning_model: str = os.getenv("ARCHITEC_REASONING_MODEL", "gemini-3.8-flash")
    max_workers: int = int(os.getenv("ARCHITEC_MAX_WORKERS", "2"))
    log_level: str = os.getenv("ARCHITEC_LOG_LEVEL", "INFO").upper()
    # The access cookie of the visitor lasts for the same time (src/lib/audit-access.ts). 0 keeps all audits.
    keep_audits_days: int = int(os.getenv("ARCHITEC_KEEP_AUDITS_DAYS", "30"))
    max_files_per_audit: int = int(os.getenv("ARCHITEC_MAX_FILES_PER_AUDIT", "24"))
    max_file_mb: int = int(os.getenv("ARCHITEC_MAX_FILE_MB", "10"))
    # Limits for each visitor in 24 hours. 0 means no limit.
    daily_audits_per_visitor: int = int(os.getenv("ARCHITEC_DAILY_AUDITS_PER_VISITOR", "3"))
    daily_new_audits_per_visitor: int = int(os.getenv("ARCHITEC_DAILY_NEW_AUDITS_PER_VISITOR", "10"))
    prod: bool = _env_bool("PROD", True)


settings = Settings()
