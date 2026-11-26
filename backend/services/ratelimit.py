"""Small thread-safe sliding-window rate limiter (in memory, per process)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self):
        self._events: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, window: float, now: float) -> deque:
        q = self._events[key]
        while q and now - q[0] > window:
            q.popleft()
        if not q:
            self._events.pop(key, None)
            return deque()
        return q

    def count(self, key: str, window: float) -> int:
        with self._lock:
            return len(self._prune(key, window, time.monotonic()))

    def add(self, key: str) -> None:
        with self._lock:
            self._events[key].append(time.monotonic())

    def hit(self, key: str, limit: int, window: float) -> bool:
        """Record an event. Returns False (and records nothing) if the limit is already reached."""
        with self._lock:
            now = time.monotonic()
            if len(self._prune(key, window, now)) >= limit:
                return False
            self._events[key].append(now)
            return True

    def retry_after(self, key: str, window: float) -> int:
        with self._lock:
            now = time.monotonic()
            q = self._prune(key, window, now)
            return max(1, int(window - (now - q[0]))) if q else 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)
