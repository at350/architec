from __future__ import annotations

import json
import logging
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from urllib import error, parse, request

from .schemas import UploadedDocument

logger = logging.getLogger(__name__)

# The visitor gets this text. The details, which name the storage service, go only to the server log.
NO_BACKUP_WARNING = "The backup copy of this file could not be saved. The audit can continue."


def _safe_filename(filename: str) -> str:
    """Drop directories and unusual characters, so that an upload stays in its audit directory."""
    name = re.split(r"[/\\]", filename)[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[-100:] or "upload.bin"


@dataclass(frozen=True)
class StoredUpload:
    local_path: Path
    storage_provider: str
    storage_bucket: str | None = None
    storage_object_path: str | None = None
    warnings: list[str] = field(default_factory=list)


class DocumentStorageService:
    def __init__(
        self,
        *,
        upload_dir: Path,
        supabase_url: str = "",
        supabase_service_role_key: str = "",
        supabase_storage_bucket: str = "audit-documents",
    ) -> None:
        self.upload_dir = upload_dir
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.supabase_url = supabase_url.rstrip("/")
        self.supabase_service_role_key = supabase_service_role_key
        self.supabase_storage_bucket = supabase_storage_bucket

    def store_bytes(self, *, audit_id: str, document_id: str, filename: str, mime_type: str, content: bytes) -> StoredUpload:
        destination_dir = self.upload_dir / audit_id
        destination_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{document_id}-{_safe_filename(filename)}"
        local_path = destination_dir / stored_name
        local_path.write_bytes(content)

        if not self.supabase_url:
            return StoredUpload(local_path=local_path, storage_provider="local")
        if not self.supabase_service_role_key:
            logger.warning("Supabase upload skipped; SUPABASE_SERVICE_ROLE_KEY is not set. Local copy retained.")
            return StoredUpload(
                local_path=local_path,
                storage_provider="local",
                warnings=[NO_BACKUP_WARNING],
            )

        object_path = f"{audit_id}/{stored_name}"
        warnings: list[str] = []
        try:
            self._upload_to_supabase(object_path=object_path, mime_type=mime_type, content=content)
            return StoredUpload(
                local_path=local_path,
                storage_provider="supabase",
                storage_bucket=self.supabase_storage_bucket,
                storage_object_path=object_path,
            )
        except Exception:
            logger.exception("Supabase upload failed for document %s; local copy retained", document_id)
            warnings.append(NO_BACKUP_WARNING)
            return StoredUpload(
                local_path=local_path,
                storage_provider="local",
                storage_bucket=self.supabase_storage_bucket,
                storage_object_path=object_path,
                warnings=warnings,
            )

    def delete_audit_files(self, audit_id: str, documents: list[UploadedDocument]) -> None:
        """Delete all copies of the files of an audit. Raise an error if a copy can still exist."""
        objects: dict[str, list[str]] = {}
        for document in documents:
            # An upload that failed for us can still have stored the file.
            if document.storage_object_path and (self.supabase_service_role_key or document.storage_provider == "supabase"):
                bucket = document.storage_bucket or self.supabase_storage_bucket
                objects.setdefault(bucket, []).append(document.storage_object_path)
        for bucket, object_paths in objects.items():
            self._delete_from_supabase(bucket=bucket, object_paths=object_paths)

        directory = self.upload_dir / audit_id
        if directory.exists():
            shutil.rmtree(directory)

    def _delete_from_supabase(self, *, bucket: str, object_paths: list[str]) -> None:
        if not self.supabase_url or not self.supabase_service_role_key:
            raise RuntimeError("Supabase is not set up, so its copies of the files cannot be deleted")
        req = request.Request(
            f"{self.supabase_url}/storage/v1/object/{bucket}",
            method="DELETE",
            data=json.dumps({"prefixes": object_paths}).encode("utf-8"),
            headers={
                "apikey": self.supabase_service_role_key,
                "Authorization": f"Bearer {self.supabase_service_role_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with request.urlopen(req, timeout=60):
                pass
        except error.HTTPError as exc:
            raise RuntimeError(exc.read().decode("utf-8")) from exc

    def _upload_to_supabase(self, *, object_path: str, mime_type: str, content: bytes) -> None:
        encoded_path = "/".join(parse.quote(part, safe="") for part in object_path.split("/"))
        upload_url = f"{self.supabase_url}/storage/v1/object/{self.supabase_storage_bucket}/{encoded_path}"
        headers = {
            "apikey": self.supabase_service_role_key,
            "Authorization": f"Bearer {self.supabase_service_role_key}",
            "Content-Type": mime_type or "application/octet-stream",
        }
        req = request.Request(upload_url, method="POST", data=content, headers=headers)
        try:
            with request.urlopen(req, timeout=60) as response:
                if response.status not in {200, 201}:
                    raise RuntimeError(f"Unexpected Supabase Storage response: {response.status}")
        except error.HTTPError as exc:
            raise RuntimeError(exc.read().decode("utf-8")) from exc

    def restore_file(self, document: UploadedDocument) -> UploadedDocument:
        """Make sure that the file is on the disk. A host can delete local files at each release.

        Raises FileNotFoundError if no copy of the file exists.
        """
        if Path(document.storage_path).is_file():
            return document
        if document.storage_provider != "supabase" or not document.storage_object_path:
            raise FileNotFoundError(document.document_id)
        content = self._download_from_supabase(
            bucket=document.storage_bucket or self.supabase_storage_bucket, object_path=document.storage_object_path
        )
        # Not the old path, because the new release can use a different directory.
        local_path = self.upload_dir / document.audit_id / Path(document.storage_object_path).name
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(content)
        return document.model_copy(update={"storage_path": str(local_path)})

    def _download_from_supabase(self, *, bucket: str, object_path: str) -> bytes:
        if not self.supabase_url or not self.supabase_service_role_key:
            raise RuntimeError("Supabase is not set up, so the copy of this file cannot be read")
        encoded_path = "/".join(parse.quote(part, safe="") for part in object_path.split("/"))
        req = request.Request(
            f"{self.supabase_url}/storage/v1/object/{bucket}/{encoded_path}",
            headers={
                "apikey": self.supabase_service_role_key,
                "Authorization": f"Bearer {self.supabase_service_role_key}",
            },
        )
        try:
            with request.urlopen(req, timeout=60) as response:
                return response.read()
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            # Supabase also uses status 400 for a file that does not exist.
            if exc.code == 404 or (exc.code == 400 and "not_found" in body):
                raise FileNotFoundError(object_path) from exc
            raise RuntimeError(body) from exc
