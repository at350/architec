from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .ai_budget import AIBudget
from .analytics.peer import PeerClusterService
from .config import settings
from .db import connect, init_db
from .limits import MEGABYTE, BodyLimitMiddleware, detect_file_type
from .pipeline import AuditPipeline
from .queue import AuditJobQueue
from .repository import AuditRepository
from .schemas import CreateAuditRequest, CreateAuditResponse, ReviewReadingsRequest, ScenePayloadResponse
from .services.ocr import OCRService
from .services.reasoning import ReasoningService
from .storage import DocumentStorageService
from .services.weather import WeatherService
from .services.geometry import BuildingMeshBuilder
from .services.solar import SolarOverlayBuilder
from .services.thermal import ThermalModelService
from .usage import DailyLimitReached, VisitorUsage, normalize_visitor


app = FastAPI(title=settings.app_name)
app.add_middleware(BodyLimitMiddleware)
settings.database_path.parent.mkdir(parents=True, exist_ok=True)
conn = connect(settings.database_path)
init_db(conn)

storage_service = DocumentStorageService(
    upload_dir=settings.upload_dir,
    supabase_url=settings.supabase_url,
    supabase_service_role_key=settings.supabase_service_role_key,
    supabase_storage_bucket=settings.supabase_storage_bucket,
)
repository = AuditRepository(conn, settings.upload_dir, storage_service)
visitor_usage = VisitorUsage(conn)
queue = AuditJobQueue(settings.max_workers)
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
    ocr_service=OCRService(settings.gemini_api_key, settings.ocr_model, ai_budget),
    weather_service=WeatherService(settings.noaa_api_token),
    reasoning_service=ReasoningService(settings.gemini_api_key, settings.reasoning_model, ai_budget),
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


@audit_router.post("/files")
async def upload_files(audit_id: str, files: list[UploadFile] = File(...)) -> dict[str, object]:
    try:
        repository.get_building(audit_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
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
                detail=f"{upload.filename} is not a PDF, PNG, JPEG or WebP file. Upload your bills in one of these formats.",
            )
        file_types.append(file_type)
    uploaded = []
    for upload, file_type in zip(files, file_types):
        # No "await" from the check to the last save, so that parallel uploads cannot pass the check together.
        content = upload.file.read()
        uploaded.append(
            repository.save_uploaded_bytes(audit_id, upload.filename or "upload.bin", file_type, content)
        )
    repository.update_status(audit_id, status="pending", stage="created", progress=5)
    return {"audit_id": audit_id, "uploaded": [document.model_dump(exclude=INTERNAL_DOCUMENT_FIELDS) for document in uploaded]}


@audit_router.post("/run")
def run_audit(audit_id: str, visitor: str | None = Depends(get_visitor)) -> dict[str, object]:
    try:
        repository.get_building(audit_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if queue.is_running(audit_id):
        return {"audit_id": audit_id, "status": "running"}
    count_audit_start(visitor)
    repository.update_status(audit_id, status="pending", stage="queued", progress=8)
    queue.enqueue(audit_id, lambda: pipeline.run(audit_id))
    return {"audit_id": audit_id, "status": "queued"}


@audit_router.get("/status")
def audit_status(audit_id: str):
    try:
        return repository.get_status(audit_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@audit_router.get("/results")
def audit_results(audit_id: str):
    try:
        return repository.get_results(audit_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@audit_router.post("/readings/review")
def review_readings(audit_id: str, payload: ReviewReadingsRequest, visitor: str | None = Depends(get_visitor)):
    try:
        repository.get_building(audit_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    count_audit_start(visitor)
    repository.save_normalized_readings(audit_id, payload.readings)
    repository.update_status(audit_id, status="pending", stage="queued", progress=12)
    queue.enqueue(audit_id, lambda: pipeline.rerun_from_review(audit_id))
    return {"audit_id": audit_id, "status": "queued", "review_count": len(payload.readings)}


@audit_router.get("/scene", response_model=ScenePayloadResponse)
def audit_scene(audit_id: str):
    try:
        results = repository.get_results(audit_id)
        building = results.get("building")
        if not building:
            raise KeyError("Building not found")
            
        building_model = type("obj", (object,), building)()
        for k, v in building.items():
            setattr(building_model, k, v)
            
        scene_building = BuildingMeshBuilder.build(building_model)
        scene_solar = SolarOverlayBuilder.build(building_model)
        
        analysis = results.get("analysis", {})
        analysis_model = type("obj", (object,), analysis)()
        for k, v in analysis.items():
            setattr(analysis_model, k, v)
            
        weather = results.get("weather", [])
        weather_models = []
        for w in weather:
            wm = type("obj", (object,), w)()
            for k, v in w.items():
                setattr(wm, k, v)
            weather_models.append(wm)
            
        scene_thermal = ThermalModelService.build(building_model, analysis_model, weather_models, scene_building.footprint, scene_building.height_m)
        
        return ScenePayloadResponse(
            building=scene_building,
            solar=scene_solar,
            thermal=scene_thermal
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


app.include_router(audit_router)
