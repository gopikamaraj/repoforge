"""Drafting backends: ollama, gemini, anthropic, claude-cli, replay.

Every backend uses temperature 0 and a fixed seed where the API supports one. Errors are split
the same way everywhere: ``http.InfraError`` (unreachable, timeout, 5xx, Cloudflare 52x) may fall
back; ``http.ClientError`` (4xx) is a configuration problem and stops the chain.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from repoforge.drafting import http
from repoforge.drafting.base import Completion, ContextOverflowError, DraftRequest, DraftingError, EndpointError, estimate_tokens
from repoforge.drafting.check import ANTHROPIC_VERSION, ollama_headers, ollama_headers2
from repoforge.drafting.settings import PAID_BACKENDS, DraftingConfigError, DraftingSettings

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
ANTHROPIC_MESSAGES = "https://api.anthropic.com/v1/messages"


class OllamaBackend:
    """Native ``/api/chat`` with ``stream: true``. Streaming keeps the Cloudflare tunnel from cutting a
    long generation at about 100 s of silence (HTTP 524). The response is assembled from the chunks."""

    name = "ollama"
    paid = False
    local = True  # free and local: best-of-N applies

    def __init__(self, s: DraftingSettings) -> None:
        if not s.ollama_base_url or not s.repoforge_ollama_model:
            raise EndpointError.because("is not configured (ollama is not configured)")
        self.url = s.ollama_base_url.get_secret_value().rstrip("/")
        self.model = s.repoforge_ollama_model
        self.headers = ollama_headers(s)
        # optional second server: used when the first is busy with another model, or fails
        self.url2 = s.ollama_base_url2.get_secret_value().rstrip("/") if s.ollama_base_url2 else None
        self.model2 = s.repoforge_ollama_model2 or self.model
        self.headers2 = ollama_headers2(s)
        self._has_model2: bool | None = None
        self.timeout_s = s.repoforge_ollama_timeout_s
        self.max_call_s = s.repoforge_ollama_max_call_s
        self.num_ctx = s.repoforge_ollama_num_ctx
        self.think = s.repoforge_ollama_think
        self.keep_alive = s.repoforge_ollama_keep_alive
        self._digests: dict[str, str | None] = {}
        self._capabilities: dict[str, set[str]] = {}

    def _server(self, which: str) -> tuple[str, dict[str, str]]:
        return (self.url, self.headers) if which == "primary" else (self.url2 or "", self.headers2)

    def digest(self, model: str | None = None, which: str = "primary") -> str | None:
        model = model or self.model
        key = f"{which}:{model}"
        if key not in self._digests:
            url, headers = self._server(which)
            try:
                tags = http.request_json("GET", f"{url}/api/tags", headers=headers, timeout=30).data or {}
                for m in tags.get("models", []):
                    if m.get("name") in (model, f"{model}:latest"):
                        self._digests[key] = m.get("digest")
            except http.HttpFailure:
                return None
        return self._digests.get(key)

    def preflight(self) -> None:
        """Fail now, not after a run of retries: some configured server must answer and have its model. Metadata
        only (``/api/tags``), no generation. Messages carry no URL."""
        problems: list[str] = []
        for which, model in (("primary", self.model), ("secondary", self.model2)):
            url, headers = self._server(which)
            if not url:
                continue
            try:
                tags = http.request_json("GET", f"{url}/api/tags", headers=headers, timeout=30).data or {}
            except http.HttpFailure as exc:
                problems.append(f"{which} server: " + (f"HTTP {exc.status}" if exc.status else "unreachable"))
                continue
            if any(m.get("name") in (model, f"{model}:latest") for m in tags.get("models", [])):
                return
            problems.append(f"{which} server does not have the model {model}")
        raise EndpointError.because("is unreachable or unusable (" + "; ".join(problems) + ")")

    def _busy(self, model: str) -> str | None:
        """Why the primary server should not take this call now, or None. Busy means another client's
        model is loaded there and ours is not (the swap can outlast the tunnel's 100 s)."""
        try:
            ps = http.request_json("GET", f"{self.url}/api/ps", headers=self.headers, timeout=15).data or {}
        except http.HttpFailure as exc:
            return f"primary unreachable ({type(exc).__name__})"
        loaded = [m.get("name") for m in ps.get("models", [])]
        if model in loaded or f"{model}:latest" in loaded:
            return None
        return f"primary busy with {sorted(loaded)}" if loaded else None

    def unload(self, models: list[str] | None = None) -> list[dict[str, Any]]:
        """Send keep_alive 0 for our models that are loaded on each configured server (the GPU is shared).
        Returns what was done, per server and model (labels only, never URLs)."""
        mine = set(models or [m for m in (self.model, self.model2) if m])
        out: list[dict[str, Any]] = []
        for which in ("primary", "secondary"):
            url, headers = self._server(which)
            if not url:
                continue
            try:
                ps = http.request_json("GET", f"{url}/api/ps", headers=headers, timeout=30).data or {}
            except http.HttpFailure as exc:
                out.append({"server": which, "error": type(exc).__name__})
                continue
            for m in ps.get("models", []):
                name = m.get("name")
                if name in mine or (name or "").removesuffix(":latest") in mine:
                    try:
                        http.request_json("POST", f"{url}/api/generate", headers=headers, timeout=60,
                                          body={"model": name, "keep_alive": 0})
                        out.append({"server": which, "model": name, "unloaded": True})
                    except http.HttpFailure as exc:
                        out.append({"server": which, "model": name, "error": type(exc).__name__})
        return out

    def _second_ready(self) -> bool:
        if not self.url2:
            return False
        if self._has_model2 is None:
            self._has_model2 = self.digest(self.model2, "secondary") is not None
        return self._has_model2

    def capabilities(self, model: str, which: str = "primary") -> set[str]:
        """``/api/show`` capabilities (e.g. 'thinking'), so ``think`` is only sent to models that have it."""
        key = f"{which}:{model}"
        if key not in self._capabilities:
            url, headers = self._server(which)
            try:
                show = http.request_json("POST", f"{url}/api/show", headers=headers, body={"model": model},
                                         timeout=60).data or {}
                self._capabilities[key] = set(show.get("capabilities") or [])
            except http.HttpFailure:
                return set()
        return self._capabilities[key]

    def max_cost_usd(self, req: DraftRequest) -> float:
        return 0.0

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        """Primary server first, unless it is busy with another client's model and the second server is
        configured and has its model. An infrastructure failure on one server is tried once on the other.
        Records say which server ('primary'/'secondary') and model answered; never the URL."""
        order = ["primary"]
        reason = None
        if self._second_ready():
            reason = self._busy(req.model or self.model)
            order = ["secondary", "primary"] if reason else ["primary", "secondary"]
        last: http.InfraError | None = None
        for which in order:
            try:
                comp = self._complete_on(which, req, seed=seed)
            except http.InfraError as exc:
                last = exc
                reason = f"{which} failed: {exc}"[:200]
                continue
            comp.meta["server"] = which
            if which == "secondary" or reason:
                comp.meta["failover_reason"] = reason
            return comp
        assert last is not None
        raise last

    def _complete_on(self, which: str, req: DraftRequest, *, seed: int) -> Completion:
        url, headers = self._server(which)
        # Fail loudly rather than let Ollama truncate the prompt to fit num_ctx. The estimate is
        # conservative (about 3 characters per token); the exact count is checked after the call.
        est_prompt = estimate_tokens(req.system + req.prompt)
        num_ctx = req.num_ctx or self.num_ctx
        if est_prompt + req.max_output_tokens > num_ctx:
            raise ContextOverflowError("prompt plus output budget may not fit Ollama's num_ctx; refusing to let the "
                                       "server truncate it", estimated_prompt_tokens=est_prompt,
                                       max_output_tokens=req.max_output_tokens, num_ctx=num_ctx, role=req.role)
        options = {"temperature": req.temperature, "seed": seed + req.candidate, "num_ctx": num_ctx,
                   "num_predict": req.max_output_tokens}
        model = (req.model or self.model) if which == "primary" else self.model2
        think = req.think if req.think is not None else self.think
        body: dict[str, Any] = {
            "model": model, "stream": True, "options": options,
            "messages": [{"role": "system", "content": req.system}, {"role": "user", "content": req.prompt}],
        }
        if self.keep_alive:
            body["keep_alive"] = self.keep_alive
        if think is not None and (think or "thinking" in self.capabilities(model, which)):
            body["think"] = think
        sent_think = body.get("think")
        schema = req.json_schema()
        if schema is not None:
            body["format"] = schema
        started = time.monotonic()
        parts: list[str] = []
        thinking: list[str] = []
        final: dict[str, Any] = {}
        chunks = 0
        last = started
        max_gap = 0.0
        first_token_s: float | None = None
        capped = False
        # thinking is counted in characters while it streams: about 3.3 per gemma4 token (Step 3b counted
        # run: 38,742 thinking characters for 11,372 output tokens)
        cap_chars = int((req.think_cap_tokens or 0) * 3.3) if sent_think else 0
        stream = http.stream_json_lines(f"{url}/api/chat", headers=headers, body=body, timeout=self.timeout_s)
        for chunk in stream:
            now = time.monotonic()
            max_gap = max(max_gap, now - last)
            last = now
            chunks += 1
            if "error" in chunk:
                raise http.InfraError(f"ollama stream error: {chunk['error']}")
            msg = chunk.get("message") or {}
            if msg.get("content"):
                if first_token_s is None:
                    first_token_s = now - started
                parts.append(msg["content"])
            if msg.get("thinking"):
                thinking.append(msg["thinking"])
                if cap_chars and not parts and sum(len(t) for t in thinking) > cap_chars:
                    capped = True  # past the thinking cap with no answer yet: stop, so a retry can answer
                    close = getattr(stream, "close", None)
                    if close:
                        close()
                    break
            if chunk.get("done"):
                final = chunk
                break
            if now - started > self.max_call_s:
                raise http.InfraError(f"ollama call exceeded {self.max_call_s:g} s")
        if capped:
            seconds = round(time.monotonic() - started, 3)
            return Completion(
                text="", backend=self.name, model_requested=model, model_reported=model,
                model_digest=self.digest(model, which), tokens_in=None, tokens_out=None, seconds=seconds,
                options={**options, "format": "json-schema" if schema is not None else None, "stream": True,
                         "think": sent_think, "think_cap_tokens": req.think_cap_tokens},
                meta={"think_capped": True, "chunks": chunks, "thinking_chars": sum(len(t) for t in thinking),
                      "thinking": "".join(thinking),
                      "context": {"num_ctx": num_ctx, "estimated_prompt_tokens": est_prompt}})
        if not final:
            raise http.InfraError("ollama stream ended without a final chunk")
        seconds = round(time.monotonic() - started, 3)
        tin, tout = final.get("prompt_eval_count"), final.get("eval_count")
        context = {"num_ctx": num_ctx, "prompt_tokens": tin, "output_tokens": tout,
                   "estimated_prompt_tokens": est_prompt, "prompt_chars": len(req.system) + len(req.prompt),
                   "used_fraction": round(((tin or 0) + (tout or 0)) / num_ctx, 4)}
        if (tin or 0) + (tout or 0) >= num_ctx:
            # the window filled up: the prompt was truncated or the answer cut off by the context
            raise ContextOverflowError("Ollama's context window filled during the call (prompt truncated or answer "
                                       "cut off)", **context, role=req.role)
        return Completion(
            text="".join(parts), backend=self.name, model_requested=model,
            model_reported=final.get("model"), model_digest=self.digest(model, which),
            tokens_in=tin, tokens_out=tout, seconds=seconds,
            options={**options, "format": "json-schema" if schema is not None else None, "stream": True,
                     "think": sent_think,
                     "read_timeout_s": self.timeout_s, "max_call_s": self.max_call_s},
            meta={"context": context, "chunks": chunks, "max_gap_between_chunks_s": round(max_gap, 3),
                  "first_token_s": round(first_token_s, 3) if first_token_s is not None else None,
                  "done_reason": final.get("done_reason"),
                  "total_duration_ns": final.get("total_duration"), "load_duration_ns": final.get("load_duration"),
                  "eval_duration_ns": final.get("eval_duration"),
                  "thinking_chars": sum(len(t) for t in thinking), "thinking": "".join(thinking)},
        )


class _PricedBackend:
    name = ""
    paid = True
    local = False

    def __init__(self, s: DraftingSettings) -> None:
        price = s.price_for(self.name)
        if price is None:
            raise DraftingError(f"{self.name}: no price configured, so the budget cannot be enforced; set "
                                f"REPOFORGE_{self.name.upper()}_PRICE_IN_PER_MTOK / _OUT_PER_MTOK / _PRICE_SOURCE")
        self.price_in, self.price_out, self.price_source = price
        self.timeout_s = s.timeout_for(self.name)

    def _cost(self, tin: int | None, tout: int | None) -> tuple[float, str]:
        cost = ((tin or 0) * self.price_in + (tout or 0) * self.price_out) / 1_000_000
        return round(cost, 6), (f"estimated from tokens at ${self.price_in}/${self.price_out} per Mtok "
                                f"in/out ({self.price_source})")

    def max_cost_usd(self, req: DraftRequest) -> float:
        tin = estimate_tokens(req.system + req.prompt + json.dumps(req.json_schema() or {}))
        return (tin * self.price_in + req.max_output_tokens * self.price_out) / 1_000_000


class GeminiBackend(_PricedBackend):
    """``models/{model}:generateContent`` with JSON output (``responseMimeType`` + ``responseJsonSchema``)."""

    name = "gemini"

    def __init__(self, s: DraftingSettings) -> None:
        if not s.gemini_api_key or not s.repoforge_gemini_model:
            raise DraftingError("gemini is not configured (GEMINI_API_KEY, REPOFORGE_GEMINI_MODEL)")
        super().__init__(s)
        self.key = s.gemini_api_key.get_secret_value()
        self.model = s.repoforge_gemini_model.removeprefix("models/")
        self.thinking_allowance = s.repoforge_gemini_thinking_allowance_tokens

    def _max_out(self, req: DraftRequest) -> int:
        return min(req.max_output_tokens + self.thinking_allowance, 65536)

    def max_cost_usd(self, req: DraftRequest) -> float:
        tin = estimate_tokens(req.system + req.prompt + json.dumps(req.json_schema() or {}))
        return (tin * self.price_in + self._max_out(req) * self.price_out) / 1_000_000

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        gen: dict[str, Any] = {"temperature": req.temperature, "seed": seed + req.candidate,
                               "maxOutputTokens": self._max_out(req)}
        schema = req.json_schema()
        if schema is not None:
            gen["responseMimeType"] = "application/json"
            gen["responseJsonSchema"] = schema
        body = {"systemInstruction": {"parts": [{"text": req.system}]},
                "contents": [{"role": "user", "parts": [{"text": req.prompt}]}], "generationConfig": gen}
        r = http.request_json("POST", f"{GEMINI_BASE}/{self.model}:generateContent",
                              headers={"x-goog-api-key": self.key}, body=body, timeout=self.timeout_s)
        data = r.data or {}
        cands = data.get("candidates") or []
        text = "".join(p.get("text", "") for p in ((cands[0].get("content") or {}).get("parts") or [])) if cands else ""
        usage = data.get("usageMetadata") or {}
        tin = usage.get("promptTokenCount")
        # thinking tokens are billed as output (Gemini pricing page), so they count as output here
        tout = (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0)
        cost, basis = self._cost(tin, tout)
        return Completion(text=text, backend=self.name, model_requested=self.model,
                          model_reported=data.get("modelVersion"), tokens_in=tin, tokens_out=tout,
                          seconds=r.seconds, cost_usd=cost, cost_basis=basis,
                          options={k: v for k, v in gen.items() if k != "responseJsonSchema"},
                          meta={"finish_reason": cands[0].get("finishReason") if cands else None,
                                "thoughts_tokens": usage.get("thoughtsTokenCount")})


class AnthropicBackend(_PricedBackend):
    """Messages API. JSON roles use one forced tool whose ``input_schema`` is the role's schema."""

    name = "anthropic"

    def __init__(self, s: DraftingSettings) -> None:
        if not s.anthropic_api_key or not s.repoforge_anthropic_model:
            raise DraftingError("anthropic is not configured (ANTHROPIC_API_KEY, REPOFORGE_ANTHROPIC_MODEL)")
        super().__init__(s)
        self.key = s.anthropic_api_key.get_secret_value()
        self.model = s.repoforge_anthropic_model

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        body: dict[str, Any] = {"model": self.model, "max_tokens": req.max_output_tokens, "temperature": req.temperature,
                                "system": req.system, "messages": [{"role": "user", "content": req.prompt}]}
        schema = req.json_schema()
        if schema is not None:
            body["tools"] = [{"name": "submit", "description": f"Submit the {req.role} output.",
                              "input_schema": schema}]
            body["tool_choice"] = {"type": "tool", "name": "submit"}
        r = http.request_json("POST", ANTHROPIC_MESSAGES, body=body, timeout=self.timeout_s,
                              headers={"x-api-key": self.key, "anthropic-version": ANTHROPIC_VERSION})
        data = r.data or {}
        blocks = data.get("content") or []
        if schema is not None:
            uses = [b for b in blocks if b.get("type") == "tool_use"]
            text = json.dumps(uses[0].get("input"), ensure_ascii=False) if uses else ""
        else:
            text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage") or {}
        tin, tout = usage.get("input_tokens"), usage.get("output_tokens")
        cost, basis = self._cost(tin, tout)
        return Completion(text=text, backend=self.name, model_requested=self.model,
                          model_reported=data.get("model"), tokens_in=tin, tokens_out=tout, seconds=r.seconds,
                          cost_usd=cost, cost_basis=basis, options={"temperature": req.temperature, "seed": "not supported"},
                          meta={"stop_reason": data.get("stop_reason")})


class ClaudeCliBackend:
    """Headless Claude Code: ``claude -p --output-format json`` on the user's subscription.

    Isolation, so a role sees exactly its allowlisted prompt and nothing else:
      * the working directory is a fresh empty temporary directory (no repository, no tests);
      * ``--safe-mode`` (no CLAUDE.md, skills, hooks, MCP servers or plugins; the login still works);
      * ``--tools ""`` (no tools at all), ``--no-session-persistence``;
      * ``--system-prompt`` replaces Claude Code's own system prompt with the role's;
      * ``--json-schema`` asks for structured output matching the role's schema.
    The prompt goes in on stdin. Usage and ``total_cost_usd`` are recorded as **notional**: the
    subscription is not billed per token, so nothing is added to the paid budget.
    """

    name = "claude-cli"
    paid = False
    local = False

    def __init__(self, s: DraftingSettings) -> None:
        self.exe = s.repoforge_claude_cli_path
        self.model = s.repoforge_claude_cli_model
        self.timeout_s = s.repoforge_claude_cli_timeout_s
        self.effort = s.repoforge_claude_cli_effort

    def max_cost_usd(self, req: DraftRequest) -> float:
        return 0.0

    def command(self, req: DraftRequest) -> list[str]:
        cmd = [self.exe, "-p", "--output-format", "json", "--model", self.model, "--safe-mode", "--tools", "",
               "--no-session-persistence", "--system-prompt", req.system]
        schema = req.json_schema()
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema, separators=(",", ":"))]
        if self.effort:
            cmd += ["--effort", self.effort]
        return cmd

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="repoforge-claude-cli-") as cwd:
            try:
                proc = subprocess.run(self.command(req), input=req.prompt, capture_output=True, text=True,  # noqa: S603
                                      encoding="utf-8", errors="replace", cwd=cwd, env=env, timeout=self.timeout_s,
                                      check=False)
            except subprocess.TimeoutExpired:
                raise http.InfraError(f"claude-cli timed out after {self.timeout_s:g} s") from None
            except FileNotFoundError:
                raise DraftingConfigError("claude-cli: executable not found", path=self.exe) from None
        seconds = round(time.monotonic() - started, 3)
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise http.InfraError(f"claude-cli exit {proc.returncode}: no JSON result: "
                                  f"{(proc.stderr or proc.stdout)[-400:]}") from None
        if data.get("is_error") or proc.returncode != 0:
            raise http.InfraError(f"claude-cli error ({data.get('subtype')}): {str(data.get('result'))[:400]}")
        structured = data.get("structured_output")
        text = json.dumps(structured, ensure_ascii=False) if structured is not None else (data.get("result") or "")
        usage = data.get("usage") or {}
        tin = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        models = sorted((data.get("modelUsage") or {}).keys())
        return Completion(text=text, backend=self.name, model_requested=self.model,
                          model_reported=",".join(models) or None, tokens_in=tin or None,
                          tokens_out=usage.get("output_tokens"), seconds=seconds, cost_usd=0.0,
                          cost_basis="subscription (claude-cli): not billed per token; reported cost is notional",
                          options={"model": self.model, "effort": self.effort, "safe_mode": True, "tools": "none",
                                   "json_schema": req.json_schema() is not None, "seed": "not supported",
                                   "temperature": "not settable"},
                          meta={"notional_cost_usd": data.get("total_cost_usd"), "usage": usage,
                                "model_usage": data.get("modelUsage"), "duration_ms": data.get("duration_ms"),
                                "num_turns": data.get("num_turns"), "subtype": data.get("subtype"),
                                "structured": structured is not None})


class ReplayBackend:
    """Return recorded responses in order, matched by role, call number and prompt SHA-256. No network."""

    name = "replay"
    paid = False
    local = True
    timeout_s = 0.0

    def __init__(self, source: Path) -> None:
        self.source = Path(source)
        if not self.source.is_dir():
            raise DraftingError("replay source directory not found", source=str(self.source))

    def max_cost_usd(self, req: DraftRequest) -> float:
        return 0.0

    def load(self, attempt_id: str, role: str, n: int) -> dict[str, Any]:
        path = self.source / attempt_id / f"{role}-{n}.json"
        if not path.is_file():
            raise DraftingError("no recorded response for this call", path=str(path))
        return json.loads(path.read_text(encoding="utf-8"))

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:  # pragma: no cover - chain uses replay()
        raise DraftingError("ReplayBackend is driven by the chain (replay of a recorded call)")


def make_backend(name: str, s: DraftingSettings, replay_from: Path | None = None) -> Any:
    if name in PAID_BACKENDS and not s.repoforge_allow_paid_backends:
        raise DraftingConfigError(f"{name} is billed per token and paid backends are switched off; it may only be "
                                  "used with the user's explicit approval (REPOFORGE_ALLOW_PAID_BACKENDS=true)",
                                  backend=name)
    if name == "claude-cli":
        return ClaudeCliBackend(s)
    if name == "ollama":
        return OllamaBackend(s)
    if name == "gemini":
        return GeminiBackend(s)
    if name == "anthropic":
        return AnthropicBackend(s)
    if name == "replay":
        if replay_from is None:
            raise DraftingError("--drafter replay needs --replay-from <drafts/run-id>")
        return ReplayBackend(replay_from)
    raise DraftingError("unknown backend", backend=name)
