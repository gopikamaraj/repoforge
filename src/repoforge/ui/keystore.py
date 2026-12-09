"""v2.0 Principle 6 / Stage 4b: visitors' API keys, kept only in this server process's memory.

* Keyed by the anonymous session id (the HttpOnly, SameSite=Strict session cookie); one key per provider.
* Cleared after ``TTL_S`` of inactivity, on ``forget``, or when the server restarts (nothing is ever written).
* Never serialised: pickling refuses, ``repr`` shows only provider and the last 4 characters, and nothing here
  logs. Callers get the key only through ``use()``, which hands it to a provider client or a child process's
  environment and nowhere else.
"""

from __future__ import annotations

import threading
import time
from typing import Any

TTL_S = 2 * 60 * 60
PROVIDERS = ("anthropic", "gemini")
MAX_KEY = 300


class _Entry:
    __slots__ = ("key", "used", "status")

    def __init__(self, key: str) -> None:
        self.key, self.used, self.status = key, time.monotonic(), "not tested"

    def __repr__(self) -> str:
        return f"<key …{self.key[-4:]}>"

    def __reduce__(self) -> Any:
        raise TypeError("visitor keys are never serialised")


class KeyStore:
    def __init__(self, ttl_s: float = TTL_S, clock: Any = time.monotonic) -> None:
        self._d: dict[str, dict[str, _Entry]] = {}
        self._lock = threading.Lock()
        self.ttl_s, self.clock = ttl_s, clock

    def __reduce__(self) -> Any:
        raise TypeError("visitor keys are never serialised")

    def __repr__(self) -> str:
        return f"<KeyStore sessions={len(self._d)}>"

    def _sweep(self) -> None:
        now = self.clock()
        for sid in list(self._d):
            for pv in list(self._d[sid]):
                if now - self._d[sid][pv].used > self.ttl_s:
                    del self._d[sid][pv]
            if not self._d[sid]:
                del self._d[sid]

    def save(self, sid: str, provider: str, key: str) -> dict[str, Any]:
        if provider not in PROVIDERS:
            raise ValueError("provider is anthropic or gemini")
        key = (key or "").strip()
        if not key or len(key) > MAX_KEY or any(c.isspace() for c in key):
            raise ValueError("that does not look like an API key")
        with self._lock:
            self._sweep()
            e = _Entry(key)
            e.used = self.clock()
            self._d.setdefault(sid, {})[provider] = e
        return self.public(sid)

    def forget(self, sid: str, provider: str | None = None) -> dict[str, Any]:
        with self._lock:
            if provider is None:
                self._d.pop(sid, None)
            else:
                self._d.get(sid, {}).pop(provider, None)
        return self.public(sid)

    def use(self, sid: str, provider: str) -> str | None:
        """The key itself, for a provider client or a child process only; refreshes the inactivity timer."""
        with self._lock:
            self._sweep()
            e = self._d.get(sid, {}).get(provider)
            if e is None:
                return None
            e.used = self.clock()
            return e.key

    def set_status(self, sid: str, provider: str, status: str) -> None:
        with self._lock:
            e = self._d.get(sid, {}).get(provider)
            if e is not None:
                e.status = status

    def public(self, sid: str) -> dict[str, Any]:
        """What the page may see: per provider, set or not, the last 4 characters and the test status."""
        with self._lock:
            self._sweep()
            have = self._d.get(sid, {})
            return {pv: ({"set": True, "last4": have[pv].key[-4:], "status": have[pv].status} if pv in have
                         else {"set": False, "status": "not set"}) for pv in PROVIDERS}


STORE = KeyStore()
