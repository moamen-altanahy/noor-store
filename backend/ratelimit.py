"""A small fixed-window rate limiter for the write endpoints.

The app runs as a single process, so an in-memory window is enough here; a
multi-worker deployment would swap this for Redis without touching callers.
"""
import threading
import time
from collections import defaultdict, deque

from flask import jsonify, request


class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key, limit, window_seconds):
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            while bucket and now - bucket[0] > window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = int(window_seconds - (now - bucket[0])) + 1
                return False, retry_after
            bucket.append(now)
            return True, 0


limiter = RateLimiter()


def client_key():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def rate_limit(scope, limit, window_seconds):
    """Decorator for write routes. Answers 429 with a Retry-After header."""

    def decorator(view):
        from functools import wraps

        @wraps(view)
        def wrapped(*args, **kwargs):
            ok, retry_after = limiter.allow(
                "%s:%s" % (scope, client_key()), limit, window_seconds
            )
            if not ok:
                response = jsonify(
                    {
                        "error": "عدد المحاولات كبير — استنى %d ثانية وحاول تاني" % retry_after,
                        "code": "rate_limited",
                    }
                )
                response.status_code = 429
                response.headers["Retry-After"] = str(retry_after)
                return response
            return view(*args, **kwargs)

        return wrapped

    return decorator
