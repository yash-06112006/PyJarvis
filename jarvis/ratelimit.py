"""Simple limits, so one visitor cannot use up the online demo for everybody."""
import threading
import time
from collections import deque


class RateLimiter:
    """Allows at most `limit` actions per `window_seconds` for each key (a visitor or an address)."""

    def __init__(self, limit, window_seconds, clock=time.monotonic, max_keys=10000):
        self.limit, self.window, self.clock, self.max_keys = limit, window_seconds, clock, max_keys
        self._hits = {}
        self._lock = threading.Lock()

    def allow(self, key):
        """True if this key may act now (and counts the action), False if it is over the limit."""
        with self._lock:
            now = self.clock()
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            if len(self._hits) > self.max_keys:
                self._forget_old_keys(now)
            return True

    def _forget_old_keys(self, now):
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] <= now - self.window]:
            del self._hits[key]
        if len(self._hits) > self.max_keys:   # still too many different visitors: start again
            self._hits.clear()


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime())


class DailyCap:
    """A limit for the whole site that starts again every day (UTC)."""

    def __init__(self, limit, today=_today):
        self.limit, self.today = limit, today
        self._day, self._count = today(), 0
        self._lock = threading.Lock()

    def take(self):
        """True if there is still room today (and uses one), False once the limit is reached."""
        with self._lock:
            day = self.today()
            if day != self._day:
                self._day, self._count = day, 0
            if self._count >= self.limit:
                return False
            self._count += 1
            return True
