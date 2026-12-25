from __future__ import annotations

import time
from collections import OrderedDict
from threading import Lock
from typing import Generic, Hashable, TypeVar

Value = TypeVar("Value")


class ExpiringCache(Generic[Value]):
    """Keeps a limited number of values in memory, each for a limited time. Safe to use from many threads."""

    def __init__(self, max_entries: int, lifetime_seconds: float) -> None:
        self._max_entries = max_entries
        self._lifetime_seconds = lifetime_seconds
        self._entries: OrderedDict[Hashable, tuple[float, Value]] = OrderedDict()
        self._lock = Lock()

    def get_many(self, keys: list[Hashable]) -> dict[Hashable, Value]:
        """Return the values that are in the cache."""
        now = time.monotonic()
        with self._lock:
            return {key: self._entries[key][1] for key in keys if key in self._entries and self._entries[key][0] > now}

    def set(self, key: Hashable, value: Value) -> None:
        with self._lock:
            self._entries.pop(key, None)
            while len(self._entries) >= self._max_entries:
                self._entries.popitem(last=False)
            self._entries[key] = (time.monotonic() + self._lifetime_seconds, value)
