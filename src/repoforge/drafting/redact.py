"""Redaction shared by ``config check``, logs and draft records.

* API keys and the Cloudflare Access pair are replaced by ``[redacted:<NAME>]``.
* The Ollama tunnel URL is effectively a credential, so it is shown only as its scheme plus a short
  hash of the host: ``https://host#1a2b3c4d``. The same hash is used everywhere, so records can be
  correlated without revealing the host.
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlsplit


def host_hash(host: str) -> str:
    return hashlib.sha256(host.lower().encode()).hexdigest()[:8]


def redact_url(url: str) -> str:
    parts = urlsplit(url)
    if not parts.scheme or not parts.hostname:
        return "<unparseable url>"
    return f"{parts.scheme}://host#{host_hash(parts.hostname)}"


class Redactor:
    """Replace every known secret in a string. Built from ``DraftingSettings.secret_values()``."""

    MIN_LEN = 4

    def __init__(self, secrets: dict[str, str]) -> None:
        self._pairs: list[tuple[str, str]] = []
        for name, value in secrets.items():
            if len(value) < self.MIN_LEN:
                continue
            if name in ("OLLAMA_BASE_URL", "OLLAMA_BASE_URL2"):
                shown = redact_url(value)
                self._pairs.append((value.rstrip("/"), shown))
                host = urlsplit(value).hostname
                if host:
                    self._pairs.append((host, f"host#{host_hash(host)}"))
            else:
                self._pairs.append((value, f"[redacted:{name}]"))
        self._pairs.sort(key=lambda p: len(p[0]), reverse=True)  # longest first: the URL before its host

    def __call__(self, text: str) -> str:
        for secret, shown in self._pairs:
            text = text.replace(secret, shown)
        return text

    def obj(self, value: object) -> object:
        """Redact every string inside a JSON-like structure."""
        if isinstance(value, str):
            return self(value)
        if isinstance(value, dict):
            return {self(str(k)): self.obj(v) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [self.obj(v) for v in value]
        return value
