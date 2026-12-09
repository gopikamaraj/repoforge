"""v2.0 Stage 4b: the Settings page and the model-source selector.

* ``settings/status``: the local model (live or down, from a server-side check of the configured endpoint; the URL
  is never sent), Gemini via Vertex (house credits; available only when the owner turned paid calls on) with the
  free runs left today, and this session's keys (provider, last 4 characters, status; never the key).
* ``settings/sources``: the selector's list, every source with a live flag and, when dead, the reason.
* ``settings/save | test | forget`` (POST): a visitor key into or out of the in-memory store; ``test`` makes a
  minimal provider call and returns "working" or the provider's error class.
* The server never fetches a visitor-supplied URL for inference: there is no field for one (SSRF; the metadata
  server holds the Vertex credentials).
"""

from __future__ import annotations

import threading
import time
from typing import Any

from repoforge.ui import keystore, world_api

KEYS_NOTE = "tested with mocked providers only"
TESTED = {"local": {"gemma4:31b", "gemma4:26b"}, "vertex": set(), "anthropic-key": set(), "gemini-key": set()}
DEFAULTS = {"local": "gemma4:31b"}
_CACHE: dict[str, tuple[float, Any]] = {}
_CLOCK = threading.Lock()
PROBE = None  # tests: a function returning the local status dict
MAKE = None  # tests: a provider factory (provider, key) -> client


def _cached(key: str, ttl: float, fn: Any) -> Any:
    with _CLOCK:
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < ttl:
            return hit[1]
    val = fn()
    with _CLOCK:
        _CACHE[key] = (time.monotonic(), val)
    return val


def _probe_local() -> dict[str, Any]:
    if PROBE is not None:
        return PROBE()
    try:
        from repoforge.drafting import http
        from repoforge.drafting.backends import OllamaBackend
        from repoforge.drafting.settings import load_settings
        from repoforge.world.update.pipeline import _env_file

        from repoforge.drafting.base import EndpointError

        try:
            b = OllamaBackend(load_settings(env_file=_env_file()).settings)
        except EndpointError:  # no request was sent: say so, rather than blame the server
            return {"live": False, "models": [], "reason": "no local model is configured on this server"}
        tags = http.request_json("GET", f"{b.url}/api/tags", headers=b.headers, timeout=8).data or {}
        models = sorted(m.get("name", "") for m in tags.get("models", []) if m.get("name"))
        return {"live": True, "models": models, "reason": None}
    except Exception as exc:  # noqa: BLE001 - the reason is a class name, never the URL
        return {"live": False, "models": [], "reason": f"the local model server did not answer ({type(exc).__name__})"}


def local_status() -> dict[str, Any]:
    return _cached("local", 30.0, _probe_local)


def vertex_status() -> dict[str, Any]:
    q = world_api.quota()
    if world_api.house_frontier() is None:
        return {"available": False, "reason": "paid frontier calls are off on this server (the owner's choice)",
                "free_left": q["left"], "free_per_day": q["free_per_day"]}
    return {"available": q["left"] > 0, "reason": None if q["left"] > 0 else "today's free frontier runs are used up",
            "free_left": q["left"], "free_per_day": q["free_per_day"]}


def status(q: dict[str, Any]) -> dict[str, Any]:
    sid = str(q.get("_session", ""))
    out = {"local": local_status(), "keys": keystore.STORE.public(sid), "keys_note": KEYS_NOTE}
    if world_api.house_frontier() is not None:  # hidden entirely unless the owner configured it
        out["vertex"] = vertex_status()
    return out


def _make(provider: str, key: str) -> Any:
    if MAKE is not None:
        return MAKE(provider, key)
    from repoforge.world.providers import make

    return make(provider, key=key, credential="visitor key")


def _models(sid: str, provider: str) -> list[str]:
    key = keystore.STORE.use(sid, provider)
    if not key:
        return []

    def fetch() -> list[str]:
        try:
            return _make(provider, key).models()
        except Exception:  # noqa: BLE001
            return []

    return _cached(f"models:{world_api.anon(sid)}:{provider}", 300.0, fetch)


def sources(q: dict[str, Any]) -> dict[str, Any]:
    sid = str(q.get("_session", ""))
    loc, keys = local_status(), keystore.STORE.public(sid)
    out = [{"id": "code", "label": "code (no model)", "live": True, "reason": None, "models": [], "default": None}]
    out.append({"id": "local", "label": "local model (Ollama)", "live": loc["live"], "reason": loc["reason"],
                "models": loc["models"], "default": DEFAULTS["local"]})
    if world_api.house_frontier() is not None:
        vx = vertex_status()
        out.append({"id": "vertex", "label": f"Gemini via Vertex (free runs left today: {vx['free_left']} of "
                    f"{vx['free_per_day']})", "live": vx["available"], "reason": vx["reason"], "models": [],
                    "default": None})
    for pv in keystore.PROVIDERS:
        k = keys[pv]
        live = k["set"] and k["status"] in ("working", "not tested")
        out.append({"id": f"{pv}-key", "label": f"your {pv.capitalize()} key" + (f" (…{k['last4']})" if k["set"]
                                                                                 else "") + f" ({KEYS_NOTE})",
                    "live": live, "reason": None if live else ("not set: add it on the Settings page" if not k["set"]
                                                              else f"failing: {k['status']}"),
                    "models": _models(sid, pv) if live else [], "default": None})
    for s in out:
        s["tested"] = sorted(TESTED.get(s["id"], set()))
    return {"sources": out}


def save(body: dict[str, Any]) -> dict[str, Any]:
    sid = world_api._session(body)  # noqa: SLF001
    world_api.rate_check(sid, "settings/save")
    if set(body) - {"provider", "key"}:
        raise ValueError("only provider and key are accepted")
    pub = keystore.STORE.save(sid, str(body.get("provider", "")), str(body.get("key", "")))
    body.pop("key", None)
    return {"keys": pub}


def test(body: dict[str, Any]) -> dict[str, Any]:
    sid = world_api._session(body)  # noqa: SLF001
    world_api.rate_check(sid, "settings/test")
    pv = str(body.get("provider", ""))
    key = keystore.STORE.use(sid, pv)
    if not key:
        raise ValueError("no key saved for that provider in this session")
    try:
        result = _make(pv, key).test()
    except Exception as exc:  # noqa: BLE001
        result = getattr(exc, "kind", None) or "unavailable"
    keystore.STORE.set_status(sid, pv, result)
    _CACHE.pop(f"models:{world_api.anon(sid)}:{pv}", None)
    return {"provider": pv, "result": result, "keys": keystore.STORE.public(sid)}


def forget(body: dict[str, Any]) -> dict[str, Any]:
    sid = world_api._session(body)  # noqa: SLF001
    world_api.rate_check(sid, "settings/forget")
    pv = body.get("provider")
    if pv is not None and pv not in keystore.PROVIDERS:
        raise ValueError("provider is anthropic or gemini")
    return {"keys": keystore.STORE.forget(sid, pv)}


GET_ROUTES = {"settings/status": lambda q, ctx: status(q), "settings/sources": lambda q, ctx: sources(q)}
POST_ROUTES = {"settings/save": lambda b, ctx: save(b), "settings/test": lambda b, ctx: test(b),
               "settings/forget": lambda b, ctx: forget(b)}
