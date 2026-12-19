"""A small in-memory sliding-window rate limiter. One server process, as the rest of the app assumes."""

from collections import defaultdict, deque
from threading import Lock
import time

# (path prefix, requests, per seconds, name). The first matching rule applies.
RULES = (
    ("/api/v1/auth/", 30, 60, "auth"),
    ("/api/v1/emails/review", 20, 60, "review"),
    ("/api/email/review", 20, 60, "review"),
    ("/api/", 300, 60, "api"),
)


class RateLimiter:
    def __init__(self, clock=time.monotonic) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._clock = clock

    @staticmethod
    def rule_for(path: str):
        return next((rule for rule in RULES if path.startswith(rule[0])), None)

    def check(self, client: str, path: str) -> int:
        """0 when allowed. Otherwise the whole seconds to wait."""
        rule = self.rule_for(path)
        if rule is None:
            return 0
        _, limit, window, name = rule
        now = self._clock()
        with self._lock:
            hits = self._hits[(name, client)]
            while hits and now - hits[0] >= window:
                hits.popleft()
            if len(hits) >= limit:
                return max(1, int(window - (now - hits[0])) + 1)
            hits.append(now)
            if len(self._hits) > 20000:  # drop idle clients so memory cannot grow without bound
                for key in [k for k, v in self._hits.items() if not v or now - v[-1] >= window]:
                    del self._hits[key]
        return 0


def client_address(peer: str | None, forwarded: str | None, trusted_proxies: int) -> str:
    """The caller's address. X-Forwarded-For is believed only for the proxies we run, counted from the right."""
    if trusted_proxies > 0 and forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= trusted_proxies:
            return parts[-trusted_proxies]
    return peer or "unknown"
