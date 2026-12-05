"""A UI server for tests: an ephemeral port, started only once it answers, and shut down deterministically.

Windows resets a connection that is closed with unread bytes on either side, which shows up as
``ConnectionAbortedError`` (WinError 10053). The server reads every request body before replying (``ui/server.py``);
this helper adds the client side: it waits until the server answers before a test runs, closes every response, and
joins the server thread on teardown so no socket outlives its test.
"""

from __future__ import annotations

import contextlib
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any


@contextlib.contextmanager
def running(*args: Any, **kw: Any) -> Iterator[Any]:
    """``make_server(0, ...)`` on a free port; yields the server once a TCP connect and a GET of ``/`` succeed."""
    from repoforge.ui.server import make_server

    srv = make_server(0, *args, **kw)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    host, port = srv.server_address[:2]
    deadline = time.monotonic() + 15
    while True:
        try:
            with socket.create_connection((host, port), timeout=1):
                pass
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                r.read()
            break
        except (OSError, urllib.error.URLError):
            if time.monotonic() > deadline:
                srv.server_close()
                raise
            time.sleep(0.05)
    try:
        yield srv
    finally:
        srv.shutdown()
        t.join(timeout=10)
        srv.server_close()


def status(req: urllib.request.Request | str, timeout: float = 30) -> int:
    """The response status of ``req``; the response (or the error response) is always read and closed."""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            return r.status
    except urllib.error.HTTPError as e:
        with contextlib.closing(e):
            e.read()
            return e.code
