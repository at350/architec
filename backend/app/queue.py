from __future__ import annotations

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, Lock, Thread
from typing import Callable

logger = logging.getLogger("architec.queue")

HEARTBEAT_SECONDS = 15.0


class AuditJobQueue:
    """Run audits in background threads.

    While an audit waits or runs, the queue regularly gives its ID to on_heartbeat. When the
    heartbeats of an audit stop, the server that had it is gone.
    """

    def __init__(
        self,
        max_workers: int = 2,
        on_heartbeat: Callable[[list[str]], None] | None = None,
        heartbeat_seconds: float = HEARTBEAT_SECONDS,
    ) -> None:
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="architec")
        self._futures: dict[str, Future] = {}
        self._lock = Lock()
        self._stop = Event()
        if on_heartbeat is not None:
            Thread(target=self._send_heartbeats, args=(on_heartbeat, heartbeat_seconds), daemon=True).start()

    def enqueue(self, audit_id: str, fn: Callable[[], None], prepare: Callable[[], None] | None = None) -> bool:
        """Start fn, or return False if this audit already waits or runs.

        prepare runs before fn, and only if the audit can start. If prepare raises, fn does not start.
        """
        with self._lock:
            if self._is_active(audit_id):
                return False
            if prepare is not None:
                prepare()
            self._futures[audit_id] = self.executor.submit(fn)
            return True

    def is_running(self, audit_id: str) -> bool:
        with self._lock:
            return self._is_active(audit_id)

    def _is_active(self, audit_id: str) -> bool:
        future = self._futures.get(audit_id)
        return future is not None and not future.done()

    def close(self) -> None:
        self._stop.set()
        self.executor.shutdown(wait=True)

    def _active_ids(self) -> list[str]:
        with self._lock:
            return [audit_id for audit_id, future in self._futures.items() if not future.done()]

    def _send_heartbeats(self, on_heartbeat: Callable[[list[str]], None], seconds: float) -> None:
        while not self._stop.wait(seconds):
            audit_ids = self._active_ids()
            if not audit_ids:
                continue
            try:
                on_heartbeat(audit_ids)
            except Exception:
                # A short database failure must not stop the heartbeats.
                logger.exception("Audit heartbeat failed")
