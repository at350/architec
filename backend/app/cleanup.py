from __future__ import annotations

import logging
from threading import Event, Thread
from typing import Callable

logger = logging.getLogger("architec.cleanup")

CLEANUP_SECONDS = 3600.0


def start_cleanup(delete_old: Callable[[], int], seconds: float = CLEANUP_SECONDS) -> Event:
    """Call delete_old now and then regularly, in a background thread, until the returned event is set."""
    stop = Event()

    def run() -> None:
        while True:
            try:
                deleted = delete_old()
                if deleted:
                    logger.info("Deleted %d old audits", deleted)
            except Exception:
                # A short database failure must not stop the cleanup.
                logger.exception("Cleanup of old audits failed")
            if stop.wait(seconds):
                return

    Thread(target=run, name="architec-cleanup", daemon=True).start()
    return stop
