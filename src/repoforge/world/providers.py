"""v2.0 Stage 2: frontier-model providers for the world engine (anthropic, gemini, vertex).

* One contract, the v1.8.5 cloud adapter's: ``complete(system, prompt, schema, max_tokens) -> Reply`` with JSON output
  (Anthropic: one forced tool whose ``input_schema`` is the schema; Gemini and Vertex: ``responseMimeType`` +
  ``responseJsonSchema``). Temperature 0.
* Credentials: ``anthropic`` and ``gemini`` take a key handed in by the caller (the settings loader for the house key,
  the in-memory session store for a visitor key). ``vertex`` uses Application Default Credentials: the VM's metadata
  server, or a token function passed in. No key is ever written: ``Reply`` and ``describe()`` carry the provider,
  model, region/project and the credential *kind* ("house", "visitor key", "vertex ADC"), never the value.
* Errors are classified (``invalid``, ``no-credit``, ``rate-limited``, ``unavailable``, ``bad-request``) and the
  message is scrubbed of the key before it is raised.
* HTTP goes through an injectable ``opener`` so unit tests mock every provider; no test makes a network call.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODELS_URL = "https://api.anthropic.com/v1/models"
ANTHROPIC_VERSION = "2023-06-01"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
METADATA_TOKEN = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
METADATA_PROJECT = "http://metadata.google.internal/computeMetadata/v1/project/project-id"
DEFAULT_MODELS = {"anthropic": "claude-haiku-5-5", "gemini": "gemini-flash-latest", "vertex": "gemini-flash-latest"}
PROVIDERS = ("anthropic", "gemini", "vertex")

Opener = Callable[[urllib.request.Request, float], tuple[int, bytes]]


def _urlopen(req: urllib.request.Request, timeout: float) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https endpoints only
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b""


class ProviderError(Exception):
    """``kind`` is one of invalid, no-credit, rate-limited, unavailable, bad-request; the message never holds a key."""

    def __init__(self, provider: str, kind: str, detail: str = "") -> None:
        self.provider, self.kind, self.detail = provider, kind, detail
        super().__init__(f"{provider}: {kind}" + (f" ({detail})" if detail else ""))


def classify(status: int, body: bytes) -> str:
    text = body.decode("utf-8", "replace").lower()
    if status in (401, 403) and ("credit" in text or "billing" in text):
        return "no-credit"
    if status in (401, 403):
        return "invalid"
    if status == 402 or "credit balance" in text or "billing" in text:
        return "no-credit"
    if status == 429 or "resource_exhausted" in text:
        return "rate-limited"
    if status >= 500 or status == 0:
        return "unavailable"
    if status == 400 and ("api key not valid" in text or "api_key_invalid" in text):
        return "invalid"
    return "bad-request"


def scrub(text: str, secret: str | None) -> str:
    if secret:
        text = text.replace(secret, "[key]")
    return text


@dataclass
class Reply:
    text: str
    provider: str
    model: str
    model_reported: str | None
    tokens_in: int | None
    tokens_out: int | None
    seconds: float
    credential: str  # "house", "visitor key" or "vertex ADC" - never the key
    meta: dict[str, Any] = field(default_factory=dict)


class _Base:
    name = ""

    def __init__(self, model: str | None, *, credential: str, opener: Opener | None = None,
                 timeout: float = 120.0) -> None:
        self.model = model or DEFAULT_MODELS[self.name]
        self.credential, self.opener, self.timeout = credential, opener or _urlopen, timeout

    def _secret(self) -> str | None:
        return None

    def _post(self, url: str, headers: dict[str, str], body: Any) -> tuple[Any, float]:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **headers})
        return self._send(req)

    def _get(self, url: str, headers: dict[str, str]) -> Any:
        return self._send(urllib.request.Request(url, method="GET", headers=headers))[0]

    def _send(self, req: urllib.request.Request) -> tuple[Any, float]:
        t0 = time.monotonic()
        try:
            status, raw = self.opener(req, self.timeout)
        except (OSError, TimeoutError) as e:
            raise ProviderError(self.name, "unavailable", scrub(type(e).__name__, self._secret())) from None
        secs = round(time.monotonic() - t0, 3)
        if status != 200:
            raise ProviderError(self.name, classify(status, raw), f"HTTP {status}")
        try:
            return json.loads(raw.decode("utf-8")), secs
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderError(self.name, "unavailable", "the reply was not JSON") from None

    def describe(self) -> dict[str, Any]:
        return {"provider": self.name, "model": self.model, "credential": self.credential}

    def test(self) -> str:
        """A minimal call: "working" or the error class (never the key)."""
        try:
            self.complete("Answer with JSON.", 'Reply {"ok": true}.', {"type": "object", "properties":
                          {"ok": {"type": "boolean"}}, "required": ["ok"]}, 16)
        except ProviderError as e:
            return e.kind
        return "working"


class Anthropic(_Base):
    name = "anthropic"

    def __init__(self, key: str, model: str | None = None, *, credential: str = "house", **kw: Any) -> None:
        if not key:
            raise ProviderError("anthropic", "invalid", "no key")
        super().__init__(model, credential=credential, **kw)
        self.__key = key

    def _secret(self) -> str | None:
        return self.__key

    def _h(self) -> dict[str, str]:
        return {"x-api-key": self.__key, "anthropic-version": ANTHROPIC_VERSION}

    def complete(self, system: str, prompt: str, schema: Any, max_tokens: int) -> Reply:
        body = {"model": self.model, "max_tokens": max_tokens, "temperature": 0.0, "system": system,
                "messages": [{"role": "user", "content": prompt}],
                "tools": [{"name": "submit", "description": "Submit the answer.", "input_schema": schema}],
                "tool_choice": {"type": "tool", "name": "submit"}}
        data, secs = self._post(ANTHROPIC_URL, self._h(), body)
        uses = [b for b in data.get("content") or [] if b.get("type") == "tool_use"]
        usage = data.get("usage") or {}
        return Reply(json.dumps(uses[0].get("input"), ensure_ascii=False) if uses else "", self.name, self.model,
                     data.get("model"), usage.get("input_tokens"), usage.get("output_tokens"), secs, self.credential,
                     {"stop_reason": data.get("stop_reason")})

    def models(self) -> list[str]:
        data = self._get(ANTHROPIC_MODELS_URL + "?limit=100", self._h())
        return sorted(m["id"] for m in data.get("data") or [] if m.get("id", "").startswith("claude"))


class _GeminiBody(_Base):
    def _body(self, system: str, prompt: str, schema: Any, max_tokens: int) -> dict[str, Any]:
        return {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.0, "maxOutputTokens": max_tokens,
                                     "responseMimeType": "application/json", "responseJsonSchema": schema}}

    def _reply(self, data: dict[str, Any], secs: float) -> Reply:
        cands = data.get("candidates") or []
        parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
        usage = data.get("usageMetadata") or {}
        tout = (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0)
        return Reply("".join(p.get("text", "") for p in parts), self.name, self.model, data.get("modelVersion"),
                     usage.get("promptTokenCount"), tout, secs, self.credential,
                     {"finish_reason": cands[0].get("finishReason") if cands else None})

    @staticmethod
    def _text_models(data: dict[str, Any]) -> list[str]:
        out = []
        for m in data.get("models") or []:
            name = (m.get("name") or "").split("/")[-1]
            if "generateContent" in (m.get("supportedGenerationMethods") or ["generateContent"]) and \
                    name.startswith("gemini") and not any(x in name for x in ("embedding", "image", "tts", "live")):
                out.append(name)
        return sorted(set(out))


class Gemini(_GeminiBody):
    name = "gemini"

    def __init__(self, key: str, model: str | None = None, *, credential: str = "house", **kw: Any) -> None:
        if not key:
            raise ProviderError("gemini", "invalid", "no key")
        super().__init__(model, credential=credential, **kw)
        self.__key = key

    def _secret(self) -> str | None:
        return self.__key

    def complete(self, system: str, prompt: str, schema: Any, max_tokens: int) -> Reply:
        data, secs = self._post(f"{GEMINI_BASE}/{self.model}:generateContent", {"x-goog-api-key": self.__key},
                                self._body(system, prompt, schema, max_tokens))
        return self._reply(data, secs)

    def models(self) -> list[str]:
        return self._text_models(self._get(GEMINI_BASE + "?pageSize=200", {"x-goog-api-key": self.__key}))


class Vertex(_GeminiBody):
    """Gemini on Vertex AI with Application Default Credentials (the VM's service account; no key on disk)."""

    name = "vertex"

    def __init__(self, model: str | None = None, *, project: str | None = None, region: str = "global",
                 token: Callable[[], str] | None = None, **kw: Any) -> None:
        super().__init__(model, credential="vertex ADC", **kw)
        self.region = region
        self._token_fn = token or self._metadata_token
        self.project = project or self._metadata_project()

    def _metadata_token(self) -> str:
        data = self._send(urllib.request.Request(METADATA_TOKEN, headers={"Metadata-Flavor": "Google"}))[0]
        return str(data["access_token"])

    def _metadata_project(self) -> str:
        try:
            status, raw = self.opener(urllib.request.Request(METADATA_PROJECT, headers={"Metadata-Flavor": "Google"}),
                                      5.0)
        except OSError:
            raise ProviderError("vertex", "unavailable", "no metadata server: not on the VM") from None
        if status != 200:
            raise ProviderError("vertex", "unavailable", f"metadata HTTP {status}")
        return raw.decode().strip()

    def _url(self, suffix: str) -> str:
        host = "aiplatform.googleapis.com" if self.region == "global" else f"{self.region}-aiplatform.googleapis.com"
        return (f"https://{host}/v1/projects/{self.project}/locations/{self.region}/publishers/google/models/"
                f"{self.model}{suffix}")

    def complete(self, system: str, prompt: str, schema: Any, max_tokens: int) -> Reply:
        data, secs = self._post(self._url(":generateContent"), {"Authorization": "Bearer " + self._token_fn()},
                                self._body(system, prompt, schema, max_tokens))
        return self._reply(data, secs)

    def describe(self) -> dict[str, Any]:
        return {**super().describe(), "project": self.project, "region": self.region}

    def models(self) -> list[str]:
        return [self.model]  # Vertex's publisher-model listing needs another role; the configured model is offered


def house_provider(provider: str, env_file: Any = None, model: str | None = None, **kw: Any) -> _Base:
    """The house credential for ``provider``, read only through the settings loader (never printed or stored)."""
    import os

    from repoforge.drafting.settings import load_settings

    if provider == "vertex":
        return Vertex(model or os.environ.get("REPOFORGE_VERTEX_MODEL"), project=os.environ.get("REPOFORGE_VERTEX_PROJECT"),
                      region=os.environ.get("REPOFORGE_VERTEX_REGION", "global"), **kw)
    st = load_settings(env_file=env_file).settings
    secret = st.anthropic_api_key if provider == "anthropic" else st.gemini_api_key if provider == "gemini" else None
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}")
    if secret is None:
        raise ProviderError(provider, "invalid", "no house key configured")
    return make(provider, key=secret.get_secret_value(), credential="house",
                model=model or (st.repoforge_anthropic_model if provider == "anthropic" else st.repoforge_gemini_model),
                **kw)


def make(provider: str, *, key: str | None = None, model: str | None = None, credential: str = "house",
         **kw: Any) -> _Base:
    if provider == "anthropic":
        return Anthropic(key or "", model, credential=credential, **kw)
    if provider == "gemini":
        return Gemini(key or "", model, credential=credential, **kw)
    if provider == "vertex":
        return Vertex(model, **kw)
    raise ValueError(f"unknown provider {provider!r}; use {', '.join(PROVIDERS)}")
