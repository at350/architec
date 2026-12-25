from __future__ import annotations

import ipaddress
import uuid
from datetime import UTC, datetime, timedelta
from threading import Lock

from .db import Database

WINDOW = timedelta(hours=24)


class DailyLimitReached(Exception):
    pass


def normalize_visitor(address: str | None) -> str | None:
    """Get the key that a visitor is counted by. None means that the visitor is not known."""
    try:
        ip = ipaddress.ip_address((address or "").strip())
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if not ip.is_global:
        # This is the address of a developer or an internal proxy, not of one visitor.
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        # One visitor usually controls a full /64 network.
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


class VisitorUsage:
    """Counts what each visitor did in the last 24 hours. Older rows are deleted."""

    def __init__(self, conn: Database) -> None:
        self.conn = conn
        self._lock = Lock()

    def count(self, kind: str, visitor: str) -> int:
        since = (datetime.now(UTC) - WINDOW).isoformat()
        row = self.conn.execute(
            "SELECT COUNT(*) AS total FROM visitor_event WHERE kind = ? AND visitor = ? AND created_at > ?",
            (kind, visitor, since),
        ).fetchone()
        return row["total"]

    def record(self, kind: str, visitor: str | None, limit: int) -> None:
        """Count one event, or raise DailyLimitReached. A limit of 0 means no limit."""
        if visitor is None or limit <= 0:
            return
        with self._lock:
            if self.count(kind, visitor) >= limit:
                raise DailyLimitReached
            now = datetime.now(UTC)
            self.conn.execute("DELETE FROM visitor_event WHERE created_at <= ?", ((now - WINDOW).isoformat(),))
            self.conn.execute(
                "INSERT INTO visitor_event (event_id, kind, visitor, created_at) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), kind, visitor, now.isoformat()),
            )
            self.conn.commit()
