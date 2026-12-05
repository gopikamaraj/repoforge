"""A small stdlib HTTP client for the drafting backends, with infrastructure errors kept apart.

``InfraError`` means the backend could not answer (unreachable, timeout, HTTP 5xx, Cloudflare 52x).
The drafter chain may retry it and then fall back. ``ClientError`` (HTTP 4xx) is a configuration
problem, such as a bad key, a missing model, or Cloudflare Access refusing the request, so it is
not a reason to fall back silently. Error text is redacted by the caller before it is shown.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

USER_AGENT = "repoforge-drafting/0.1"


class HttpFailure(Exception):
    def __init__(self, message: str, status: int | None = None, body: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body = body[:2000]


class InfraError(HttpFailure):
    """Unreachable, timed out, 5xx or a tunnel error (Cloudflare 52x): retry once, then fall back."""


class ClientError(HttpFailure):
    """4xx: the request or the configuration is wrong. Not an infrastructure failure."""


@dataclass(frozen=True)
class Response:
    status: int
    data: Any
    seconds: float


def _request(method: str, url: str, headers: dict[str, str], body: Any) -> urllib.request.Request:
    data = None if body is None else json.dumps(body).encode()
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json", **headers}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    return urllib.request.Request(url, data=data, headers=hdrs, method=method)


def _classify(exc: BaseException) -> HttpFailure:
    if isinstance(exc, urllib.error.HTTPError):
        try:
            body = exc.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - the body is best effort
            body = ""
        cls = InfraError if exc.code >= 500 else ClientError
        tunnel = " (Cloudflare tunnel error)" if 520 <= exc.code <= 530 else ""
        return cls(f"HTTP {exc.code}{tunnel}", status=exc.code, body=body)
    if isinstance(exc, TimeoutError | socket.timeout):
        return InfraError("timed out")
    if isinstance(exc, urllib.error.URLError):
        return InfraError(f"unreachable: {exc.reason}")
    if isinstance(exc, ConnectionError | OSError):
        return InfraError(f"connection failed: {exc}")
    return InfraError(f"{type(exc).__name__}: {exc}")


def request_json(method: str, url: str, *, headers: dict[str, str] | None = None, body: Any = None,
                 timeout: float = 30.0) -> Response:
    started = time.monotonic()
    try:
        with urllib.request.urlopen(_request(method, url, headers or {}, body), timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except Exception as exc:  # noqa: BLE001 - classified below
        raise _classify(exc) from None
    try:
        data = json.loads(raw.decode("utf-8")) if raw else None
    except ValueError:
        raise InfraError("response is not JSON", status=status, body=raw[:2000].decode("utf-8", "replace")) from None
    return Response(status=status, data=data, seconds=round(time.monotonic() - started, 3))


def stream_json_lines(url: str, *, headers: dict[str, str] | None = None, body: Any = None,
                      timeout: float = 600.0) -> Iterator[dict[str, Any]]:
    """POST and yield one JSON object per response line (Ollama's streaming format).

    ``timeout`` is a socket read timeout: it bounds the silence between chunks, not the whole
    generation. Streaming keeps bytes flowing, so a Cloudflare tunnel does not cut the request at
    about 100 s of silence (HTTP 524).
    """
    try:
        resp = urllib.request.urlopen(_request("POST", url, headers or {}, body), timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        raise _classify(exc) from None
    with resp:
        try:
            for line in resp:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line.decode("utf-8"))
                except ValueError:
                    raise InfraError("stream line is not JSON", body=line[:500].decode("utf-8", "replace")) from None
        except HttpFailure:
            raise
        except Exception as exc:  # noqa: BLE001 - a read timeout or reset mid-stream
            raise _classify(exc) from None
