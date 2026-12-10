"""``repoforge ui``: the trace viewer (read-only) and the step debugger, served on 127.0.0.1 only.

Standard library only (``http.server``). The trace views are GET-only over the trace index. The Debug tab adds
POST routes (``/api/debug/*``) that start and drive debug sessions; a POST is accepted only when

* it carries the per-launch random token embedded in the page (header ``X-RepoForge-Token``),
* its ``Origin`` is this server's own origin, and every request's ``Host`` is this server (DNS rebinding),
* its body is JSON under 8 MB.

Every other method gets 405. The page is plain HTML/CSS/JS from ``static/`` with no CDN and a strict
Content-Security-Policy; all data is put into the page as text by the client, never as markup.
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import secrets
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from repoforge.trace import index as tindex
from repoforge.trace.store import trace_root
from repoforge.ui import (api, create, debug_api, interp_api, lineage, package_api, product_api, runner, settings_api,
                          world_api)


def _sessions_dir() -> Path:
    from repoforge.stepper.entry import sessions_dir

    return sessions_dir()

STATIC = Path(__file__).resolve().parent / "static"
HOST = "127.0.0.1"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
MAX_BODY = 8 * 1024 * 1024
TOKEN_SLOT = "<!--RF-TOKEN-->"
SID_COOKIE = "rf_sid"
#: v2.0 public mode (``REPOFORGE_PUBLIC=1``): only these POST routes are accepted; everything else stays blocked
PUBLIC_POST = frozenset({*world_api.POST_ROUTES, *settings_api.POST_ROUTES, *create.POST_ROUTES})


def public_mode() -> bool:
    import os

    return os.environ.get("REPOFORGE_PUBLIC") == "1"


def session_of(cookie: str | None) -> tuple[str, bool]:
    """(session id, new?) from the Cookie header: an anonymous random id, never personal data."""
    import re
    from http.cookies import CookieError, SimpleCookie

    try:
        c = SimpleCookie(cookie or "")
        v = c[SID_COOKIE].value if SID_COOKIE in c else ""
    except CookieError:
        v = ""
    if re.fullmatch(r"s-[A-Za-z0-9_-]{20,40}", v):
        return v, False
    return "s-" + secrets.token_urlsafe(18), True


class App:
    def __init__(self, trace_dir: Path | str | None = None, db: Path | None = None, *,
                 sessions_dir: Path | str | None = None, data_dir: Path | str | None = None,
                 env_file: Path | str | None = None) -> None:
        self.root = trace_root(trace_dir).resolve()
        self.db = db or tindex.default_path(self.root)
        self.token = secrets.token_urlsafe(32)
        self.port = 0
        self.ctx: dict[str, Any] = {
            "trace_root": self.root, "repo_root": Path.cwd(),
            "debug": {"root": Path(sessions_dir) if sessions_dir else _sessions_dir(),
                      "data_dir": Path(data_dir) if data_dir else Path(".repoforge"), "trace_dir": self.root,
                      "env_file": Path(env_file) if env_file else None}}
        self._local = threading.local()

    def con(self) -> sqlite3.Connection:
        c = getattr(self._local, "con", None)
        if c is None:
            c = tindex.connect(self.db)
            self._local.con = c
        return c

    # -- checks ---------------------------------------------------------------------------------

    def host_ok(self, host: str | None) -> bool:
        return host in (f"{HOST}:{self.port}", f"localhost:{self.port}")

    def post_ok(self, token: str | None, origin: str | None) -> str | None:
        """None when the POST may proceed, else why not."""
        if not token or not hmac.compare_digest(token, self.token):
            return "missing or wrong token"
        if origin not in (f"http://{HOST}:{self.port}", f"http://localhost:{self.port}"):
            return "cross-origin request refused"
        return None

    # -- routing --------------------------------------------------------------------------------

    def handle(self, path: str, query: dict[str, str], session: str = "") -> tuple[int, str, bytes]:
        if path.startswith("/api/"):
            name = path[5:].strip("/")
            query = {k: v for k, v in query.items() if k != "_session"}
            if name.startswith(world_api.SESSION_PREFIXES):
                query["_session"] = session
            dfn = (debug_api.GET_ROUTES.get(name) or product_api.GET_ROUTES.get(name)
                   or package_api.GET_ROUTES.get(name) or runner.GET_ROUTES.get(name)
                   or create.GET_ROUTES.get(name) or lineage.GET_ROUTES.get(name) or interp_api.GET_ROUTES.get(name)
                   or world_api.GET_ROUTES.get(name) or settings_api.GET_ROUTES.get(name))
            fn = api.ROUTES.get(name)
            if dfn is None and fn is None:
                return 404, "application/json", b'{"error": "no such endpoint"}'
            try:
                data = dfn(query, self.ctx) if dfn is not None else fn(self.con(), query, self.ctx)  # type: ignore[misc]
            except (ValueError, KeyError, sqlite3.Error, FileNotFoundError) as exc:
                return 400, "application/json", json.dumps({"error": str(exc)}).encode()
            except Exception as exc:  # noqa: BLE001 - report, never drop the connection
                return 500, "application/json", json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode()
            return 200, "application/json", json.dumps(data, default=_default).encode("utf-8")
        rel = "index.html" if path in ("/", "") else path.lstrip("/").removeprefix("static/")
        f = (STATIC / rel).resolve()
        if STATIC not in f.parents or not f.is_file():
            return 404, "text/plain", b"not found"
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if f.suffix == ".js":
            ctype = "text/javascript"
        body = f.read_bytes()
        if f.name == "index.html":
            body = body.replace(TOKEN_SLOT.encode(), f'<meta name="rf-token" content="{self.token}">'.encode())
        return 200, ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""), body

    def handle_post(self, path: str, body: bytes, session: str = "") -> tuple[int, bytes]:
        name = path[5:].strip("/") if path.startswith("/api/") else ""
        if public_mode() and name not in PUBLIC_POST:
            return 403, b'{"error": "not available on the public server"}'
        fn = (debug_api.POST_ROUTES.get(name) or runner.POST_ROUTES.get(name) or create.POST_ROUTES.get(name)
              or lineage.POST_ROUTES.get(name)
              or world_api.POST_ROUTES.get(name) or settings_api.POST_ROUTES.get(name))
        if fn is None:
            return 404, b'{"error": "no such endpoint"}'
        try:
            data = json.loads(body.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError("the body must be a JSON object")
            data.pop("_session", None)  # never from the client
            if name.startswith(world_api.SESSION_PREFIXES):
                data["_session"] = session
            out = fn(data, self.ctx)
        except (ValueError, KeyError, FileNotFoundError, json.JSONDecodeError) as exc:
            return 400, json.dumps({"error": str(exc)}).encode()
        except Exception as exc:  # noqa: BLE001
            return 500, json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode()
        return 200, json.dumps(out, default=_default).encode("utf-8")


def _default(o: Any) -> Any:
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    return str(o)


def _warm() -> None:
    try:
        from repoforge.ui import factory_data, metrics

        metrics.compute()
        t = factory_data.tasks()
        for c in t["tasks"] + t["excluded"]:
            factory_data.task(c["id"])
    except Exception:  # noqa: BLE001 - warming is best effort; the page computes on demand
        pass


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "repoforge-ui"

        _sid: tuple[str, bool] = ("", False)

        def _session(self) -> str:
            self._sid = session_of(self.headers.get("Cookie"))
            return self._sid[0]

        def _cookie(self) -> None:
            sid, new = self._sid
            if new:
                secure = "; Secure" if (self.headers.get("X-Forwarded-Proto") == "https") else ""
                self.send_header("Set-Cookie", f"{SID_COOKIE}={sid}; Path=/; HttpOnly; SameSite=Strict{secure}")

        def _headers(self, code: int, ctype: str, length: int) -> None:
            self.send_response(code)
            self._cookie()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _deny(self, code: int, why: str) -> None:
            body = json.dumps({"error": why}).encode()
            self._headers(code, "application/json", len(body))
            self.wfile.write(body)

        def _send(self, head_only: bool) -> None:
            if not app.host_ok(self.headers.get("Host")):
                return self._deny(421, "wrong host")
            u = urlsplit(self.path)
            if u.path == "/api/runner/stream" and not head_only:
                return self._sse(dict(parse_qsl(u.query)))
            if u.path == "/api/create/stream" and not head_only:  # v1.9 Stage 8: a creation job's live steps
                return self._sse(dict(parse_qsl(u.query)), create_job=True)
            if u.path == "/api/world/stream" and not head_only:  # v2.0: a world job's live steps
                return self._sse(dict(parse_qsl(u.query)), world_job=True)
            if u.path == "/api/runner/file":
                try:
                    rel, raw = runner.read_file(dict(parse_qsl(u.query)))
                    code, ctype, body = 200, "text/plain; charset=utf-8", raw
                except (ValueError, FileNotFoundError, KeyError) as exc:
                    code, ctype, body = 404, "application/json", json.dumps({"error": str(exc)}).encode()
                self._headers(code, ctype, len(body))
                if not head_only:
                    self.wfile.write(body)
                return None
            code, ctype, body = app.handle(u.path, dict(parse_qsl(u.query)), self._session())
            self._headers(code, ctype, len(body))
            if not head_only:
                self.wfile.write(body)

        def _sse(self, q: dict[str, str], create_job: bool = False, world_job: bool = False) -> None:
            """Server-sent events of a live run or creation job (read-only). The connection ends with it."""
            try:
                frames = (create.stream(q.get("job", ""), int(q.get("from") or 0)) if create_job
                          else world_api.stream(q.get("job", ""), int(q.get("from") or 0)) if world_job
                          else runner.stream(q.get("run", ""), int(q.get("from") or 0)))
                first = next(frames, b"")
            except (FileNotFoundError, ValueError):
                return self._deny(404, "no such run")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            try:
                if first:
                    self.wfile.write(first)
                    self.wfile.flush()
                for frame in frames:
                    self.wfile.write(frame)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionError, OSError):
                return

        def do_GET(self) -> None:  # noqa: N802
            self._send(False)

        def do_HEAD(self) -> None:  # noqa: N802
            self._send(True)

        def _read_body(self) -> tuple[bytes | None, str | None]:
            """The request body, read *before* any refusal. A reply sent while request bytes are still unread makes
            Windows reset the connection when it closes, and the client then sees ConnectionAbortedError (WinError
            10053) instead of the status. A body that cannot be read safely (bad or oversized length) is not read,
            and the connection is closed after the reply."""
            try:
                n = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                self.close_connection = True
                return None, "bad length"
            if n < 0 or n > MAX_BODY:
                self.close_connection = True
                return None, "body too large"
            return (self.rfile.read(n) if n else b""), None

        def do_POST(self) -> None:  # noqa: N802
            data, bad = self._read_body()
            if not app.host_ok(self.headers.get("Host")):
                return self._deny(421, "wrong host")
            why = app.post_ok(self.headers.get("X-RepoForge-Token"), self.headers.get("Origin"))
            if why:
                return self._deny(403, why)
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                return self._deny(415, "JSON only")
            if bad == "bad length":
                return self._deny(400, bad)
            if bad:
                return self._deny(413, bad)
            code, body = app.handle_post(urlsplit(self.path).path, data or b"", self._session())
            self._headers(code, "application/json", len(body))
            self.wfile.write(body)

        def _refuse(self) -> None:
            self._read_body()  # drain the body first, as do_POST does
            self.send_response(405)
            self.send_header("Allow", "GET, HEAD, POST")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse  # noqa: N815

        def log_message(self, fmt: str, *args: Any) -> None:  # quiet
            pass

    return Handler


def make_server(port: int = 8765, trace_dir: Path | str | None = None, rebuild: bool = False, **kw: Any) -> ThreadingHTTPServer:
    app = App(trace_dir, **kw)
    if rebuild or not app.db.is_file():
        app.db.parent.mkdir(parents=True, exist_ok=True)  # a fresh clone has no trace folder yet
        tindex.rebuild(app.root, app.db)
    srv = ThreadingHTTPServer((HOST, port), make_handler(app))
    # warm the product pages' data (git reads of committed evidence) so the first page is quick
    threading.Thread(target=_warm, daemon=True).start()
    app.port = srv.server_address[1]
    srv.app = app  # type: ignore[attr-defined]
    return srv


def serve(port: int = 8765, trace_dir: Path | str | None = None, rebuild: bool = True, **kw: Any) -> None:
    srv = make_server(port, trace_dir, rebuild, **kw)
    print(f"RepoForge trace UI + step debugger: http://{HOST}:{srv.server_address[1]}/  (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
