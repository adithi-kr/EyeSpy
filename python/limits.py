"""Request limits, so nobody can use up the Gemini quota."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    """At most `limit` requests per key in any `seconds` long window."""

    def __init__(self, limit: int, seconds: float = 60, clock=time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self._times: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self.clock()
        with self._lock:
            times = self._times[key]
            while times and times[0] <= now - self.seconds:
                times.popleft()
            allowed = len(times) < self.limit
            if allowed:
                times.append(now)
            if len(self._times) > 10_000:  # forget visitors who left
                for old in [k for k, t in self._times.items() if not t or t[-1] <= now - self.seconds]:
                    del self._times[old]
            return allowed
