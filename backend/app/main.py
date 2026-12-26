from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import timedelta
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .ai_budget import AIBudget
from .analytics.peer import PeerClusterService
from .cleanup import start_cleanup
from .config import settings
from .db import connect, init_db
from .limits import MEGABYTE, BodyLimitMiddleware, detect_file_type
from .pipeline import AuditPipeline
from .queue import AuditJobQueue
from .repository import AuditNotFound, AuditRepository, ResultsNotReady
from .schemas import CreateAuditRequest, CreateAuditResponse, ReviewReadingsRequest
from .services.ocr import OCRService
from .services.reasoning import ReasoningService
from .storage import DocumentStorageService
from .services.weather import WeatherService
from .usage import DailyLimitReached, VisitorUsage, normalize_visitor


# Without this, Python drops all messages below the level WARNING.
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


logger = logging.getLogger("architec.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.keep_audits_days <= 0:
        yield
        return
    max_age = timedelta(days=settings.keep_audits_days)
    stop = start_cleanup(lambda: repository.delete_audits_older_than(max_age))
    yield
    stop.set()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(BodyLimitMiddleware)
settings.database_path.parent.mkdir(parents=True, exist_ok=True)
conn = connect(settings.database_url or settings.database_path)
init_db(conn)

storage_service = DocumentStorageService(
    upload_dir=settings.upload_dir,
    supabase_url=settings.supabase_url,
    supabase_service_role_key=settings.supabase_service_role_key,
    supabase_storage_bucket=settings.supabase_storage_bucket,
)
repository = AuditRepository(conn, settings.upload_dir, storage_service)
visitor_usage = VisitorUsage(conn)
queue = AuditJobQueue(settings.max_workers, on_heartbeat=repository.keep_alive)
peer_data_path = Path(__file__).resolve().parents[1] / "data" / "cbecs_2018_public_use_peers.csv"
if not peer_data_path.exists():
    peer_data_path = Path(__file__).resolve().parents[1] / "data" / "cbecs_clusters.json"

ai_budget = AIBudget(
    conn,
    monthly_limit_usd=settings.monthly_ai_limit_usd,
    input_usd_per_million=settings.ai_input_usd_per_million,
    output_usd_per_million=settings.ai_output_usd_per_million,
)
pipeline = AuditPipeline(
    repository=repository,
    ocr_service=OCRService(settings.anthropic_api_key, settings.ocr_model, ai_budget),
    weather_service=WeatherService(settings.noaa_api_token),
    reasoning_service=ReasoningService(settings.anthropic_api_key, settings.reasoning_model, ai_budget),
    peer_service=PeerClusterService(peer_data_path),
)


# Where a bill is stored is of no use to the caller.
INTERNAL_DOCUMENT_FIELDS = {"storage_path", "storage_bucket", "storage_object_path"}

bearer = HTTPBearer(auto_error=False)


def require_audit_access(
    audit_id: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> None:
    """Allow only the holder of the token that create_audit returned for this audit."""
    if credentials is None or not repository.verify_access(audit_id, credentials.credentials):
        # The same answer for an unknown audit and a wrong token, so that callers cannot find valid IDs.
        raise HTTPException(
            status_code=401,
            detail="You do not have access to this audit.",
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.exception_handler(AuditNotFound)
def audit_not_found(_: Request, __: AuditNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "This audit does not exist."})


@app.exception_handler(ResultsNotReady)
def results_not_ready(_: Request, __: ResultsNotReady) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "This audit has no results yet."})


def get_visitor(request: Request) -> str | None:
    # Only the website can reach the backend, so this header comes from the website and not from the visitor.
    address = request.headers.get("X-Visitor-Address") or (request.client.host if request.client else None)
    return normalize_visitor(address)


def count_audit_start(visitor: str | None) -> None:
    limit = settings.daily_audits_per_visitor
    try:
        visitor_usage.record("audit_start", visitor, limit)
    except DailyLimitReached as exc:
        raise HTTPException(status_code=429, detail=audit_limit_message(limit)) from exc


def audit_limit_message(limit: int) -> str:
    return f"You can start a maximum of {limit} audits in 24 hours. Try again tomorrow."


# Every route for an existing audit belongs on this router, which checks the access token.
audit_router = APIRouter(prefix="/audits/{audit_id}", dependencies=[Depends(require_audit_access)])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/audits", response_model=CreateAuditResponse)
def create_audit(payload: CreateAuditRequest, visitor: str | None = Depends(get_visitor)) -> CreateAuditResponse:
    limit = settings.daily_audits_per_visitor
    if visitor and limit > 0 and visitor_usage.count("audit_start", visitor) >= limit:
        # Tell the visitor now, before the upload of the bills.
        raise HTTPException(status_code=429, detail=audit_limit_message(limit))
    try:
        visitor_usage.record("audit_create", visitor, settings.daily_new_audits_per_visitor)
    except DailyLimitReached as exc:
        raise HTTPException(status_code=429, detail="You made too many audits today. Try again tomorrow.") from exc
    audit_id, created_at, access_token = repository.create_audit(payload.building)
    return CreateAuditResponse(
        audit_id=audit_id, status="pending", stage="created", created_at=created_at, access_token=access_token
    )


_uploading: set[str] = set()
_uploading_lock = Lock()


@contextmanager
def one_upload_at_a_time(audit_id: str) -> Iterator[None]:
    """Refuse a second upload for the same audit, so that parallel uploads cannot pass the file limit together."""
    with _uploading_lock:
        if audit_id in _uploading:
            raise HTTPException(
                status_code=409, detail="Your files are still uploading. Wait until the upload is complete."
            )
        _uploading.add(audit_id)
    try:
        yield
    finally:
        with _uploading_lock:
            _uploading.discard(audit_id)


# Not "async": the copy to Supabase can take a minute, and an async route would stop all other visitors for that time.
@audit_router.post("/files")
def upload_files(audit_id: str, files: list[UploadFile] = File(...)) -> dict[str, object]:
    with one_upload_at_a_time(audit_id):
        return save_uploads(audit_id, files)


def save_uploads(audit_id: str, files: list[UploadFile]) -> dict[str, object]:
    repository.get_building(audit_id)
    if len(repository.list_documents(audit_id)) + len(files) > settings.max_files_per_audit:
        raise HTTPException(
            status_code=413, detail=f"An audit can have a maximum of {settings.max_files_per_audit} files."
        )
    # Check all files before the first one is saved, so that a refused upload saves nothing.
    for upload in files:
        if (upload.size or 0) > settings.max_file_mb * MEGABYTE:
            raise HTTPException(
                status_code=413,
                detail=f"{upload.filename} is too large. The maximum for each file is {settings.max_file_mb} MB.",
            )
    file_types = []
    for upload in files:
        file_type = detect_file_type(upload.file.read(1024))
        upload.file.seek(0)
        if file_type is None:
            raise HTTPException(
                status_code=415,
                detail=f"{upload.filename} is not a PDF, PNG, JPEG, WebP or HEIC file. Upload your bills in one of these formats.",
            )
        file_types.append(file_type)
    uploaded = []
    for upload, file_type in zip(files, file_types):
        content = upload.file.read()
        uploaded.append(
            repository.save_uploaded_bytes(audit_id, upload.filename or "upload.bin", file_type, content)
        )
    repository.update_status(audit_id, status="pending", stage="created", progress=5)
    return {"audit_id": audit_id, "uploaded": [document.model_dump(exclude=INTERNAL_DOCUMENT_FIELDS) for document in uploaded]}


@audit_router.post("/run")
def run_audit(audit_id: str, visitor: str | None = Depends(get_visitor)) -> dict[str, object]:
    repository.get_building(audit_id)

    def prepare() -> None:
        count_audit_start(visitor)
        repository.update_status(audit_id, status="pending", stage="queued", progress=8)

    if not queue.enqueue(audit_id, lambda: pipeline.run(audit_id), prepare):
        return {"audit_id": audit_id, "status": "running"}
    return {"audit_id": audit_id, "status": "queued"}


@audit_router.get("/status")
def audit_status(audit_id: str):
    return repository.get_status(audit_id)


@audit_router.get("/results")
def audit_results(audit_id: str):
    return repository.get_results(audit_id)


@audit_router.delete("", status_code=204)
def delete_audit(audit_id: str) -> None:
    status = repository.get_status(audit_id)
    if queue.is_running(audit_id) or status.status == "running" or status.stage == "queued":
        raise HTTPException(status_code=409, detail="The audit still runs. Wait until it stops, then delete it.")
    try:
        # An upload that continues after the deletion would leave a bill that no audit owns.
        with one_upload_at_a_time(audit_id):
            repository.delete_audit(audit_id)
    except (OSError, RuntimeError) as exc:
        logger.exception("Audit %s could not be deleted", audit_id)
        raise HTTPException(status_code=503, detail="The audit could not be deleted. Try again in a few minutes.") from exc


@audit_router.post("/readings/review")
def review_readings(audit_id: str, payload: ReviewReadingsRequest, visitor: str | None = Depends(get_visitor)):
    repository.get_building(audit_id)

    def prepare() -> None:
        count_audit_start(visitor)
        repository.save_normalized_readings(audit_id, payload.readings)
        repository.update_status(audit_id, status="pending", stage="queued", progress=12)

    if not queue.enqueue(audit_id, lambda: pipeline.rerun_from_review(audit_id), prepare):
        raise HTTPException(status_code=409, detail="The audit still runs. Wait until it stops, then send the corrections.")
    return {"audit_id": audit_id, "status": "queued", "review_count": len(payload.readings)}


app.include_router(audit_router)
