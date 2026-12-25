from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import settings

MEGABYTE = 1024 * 1024
MAX_JSON_BYTES = MEGABYTE


def detect_file_type(content: bytes) -> str | None:
    """Get the type from the content, because a browser or an attacker can send a wrong name or type."""
    # Some programs put a few bytes before the PDF header. PDF readers accept it in the first 1024 bytes.
    if b"%PDF-" in content[:1024]:
        return "application/pdf"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    # iPhone photos. The first brand can be general, so look also in the list of compatible brands.
    if content[4:8] == b"ftyp":
        brands = content[8 : min(int.from_bytes(content[:4], "big"), 256)]
        if content[8:12] in {b"heic", b"heix"}:
            return "image/heic"
        if content[8:12] == b"mif1" and (b"heic" in brands or b"heix" in brands):
            return "image/heif"
    return None


def max_body_bytes(path: str) -> int:
    if path.endswith("/files"):
        # One more megabyte for the text that a form puts around each file.
        return (settings.max_files_per_audit * settings.max_file_mb + 1) * MEGABYTE
    return MAX_JSON_BYTES


class BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Stop a request that is too large while it arrives, before it fills the memory or the disk."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = max_body_bytes(scope["path"])
        refusal = JSONResponse({"detail": "The request is too large."}, status_code=413)
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            await refusal(scope, receive, send)
            return

        received = 0
        too_large = False
        started = False

        async def limited_receive() -> Message:
            # A request without a content length is counted here.
            nonlocal received, too_large
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                too_large = True
                raise BodyTooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            # The framework can change BodyTooLarge into a different error answer. Send 413 instead.
            if too_large and not started:
                return
            started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except BodyTooLarge:
            pass
        if too_large and not started:
            await refusal(scope, receive, send)
