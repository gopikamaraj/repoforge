"""Step 3c Stage 4: bounded keep_alive on every request, the thinking cap, the thinking steps' first-try
temperature, per-request num_ctx, and unloading our models."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from repoforge.drafting import backends, http
from repoforge.drafting.base import DraftRequest
from repoforge.drafting.settings import DraftingSettings

U1 = "https://one.example-a.test"


def _s(**kw: Any) -> DraftingSettings:
    return DraftingSettings(_env_file=None, ollama_base_url=U1, repoforge_ollama_model="gemma4:26b", **kw)


class Fake:
    def __init__(self, thinking_chunks: int = 0, loaded: list[str] | None = None) -> None:
        self.bodies: list[dict[str, Any]] = []
        self.thinking_chunks, self.loaded, self.closed, self.posts = thinking_chunks, loaded or [], False, []

    def request_json(self, method: str, url: str, *, headers: Any = None, body: Any = None, timeout: float = 0) -> Any:
        if url.endswith("/api/ps"):
            return http.Response(200, {"models": [{"name": n} for n in self.loaded]}, 0.0)
        if url.endswith("/api/generate"):
            self.posts.append(body)
            return http.Response(200, {}, 0.0)
        if url.endswith("/api/tags"):
            return http.Response(200, {"models": [{"name": "gemma4:26b", "digest": "d"}]}, 0.0)
        return http.Response(200, {"capabilities": ["thinking"]}, 0.0)

    def stream_json_lines(self, url: str, *, headers: Any = None, body: Any = None, timeout: float = 0) -> Any:
        self.bodies.append(body)
        fake = self

        def gen() -> Any:
            try:
                for _ in range(self.thinking_chunks):
                    yield {"message": {"thinking": "x" * 100}}
                yield {"message": {"content": '{"ok": 1}'}}
                yield {"done": True, "prompt_eval_count": 10, "eval_count": 5}
            finally:
                fake.closed = True
        return gen()


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Any:
    def make(**kw: Any) -> Fake:
        f = Fake(**kw)
        monkeypatch.setattr(http, "request_json", f.request_json)
        monkeypatch.setattr(http, "stream_json_lines", f.stream_json_lines)
        return f
    return make


def _req(**kw: Any) -> DraftRequest:
    return DraftRequest(role="B-idea", system="s", prompt="p", inputs={}, max_output_tokens=100, **kw)


def test_keep_alive_is_sent_only_when_set(fake: Any) -> None:
    f = fake()
    backends.OllamaBackend(_s()).complete(_req(), seed=0)
    assert "keep_alive" not in f.bodies[-1]  # Step 3b behaviour
    backends.OllamaBackend(_s(repoforge_ollama_keep_alive="30m")).complete(_req(), seed=0)
    assert f.bodies[-1]["keep_alive"] == "30m"


def test_the_thinking_cap_stops_the_stream_and_marks_the_call(fake: Any) -> None:
    f = fake(thinking_chunks=50)  # 5000 thinking characters
    comp = backends.OllamaBackend(_s()).complete(_req(think=True, think_cap_tokens=200), seed=0)  # cap 660 chars
    assert comp.text == "" and comp.meta["think_capped"] and comp.meta["thinking_chars"] <= 800 + 100 and f.closed
    full = backends.OllamaBackend(_s()).complete(_req(think=True), seed=0)  # no cap: unchanged
    assert full.text == '{"ok": 1}' and "think_capped" not in full.meta


def test_per_request_num_ctx(fake: Any) -> None:
    f = fake()
    backends.OllamaBackend(_s()).complete(_req(num_ctx=32768), seed=0)
    assert f.bodies[-1]["options"]["num_ctx"] == 32768


def test_unload_sends_keep_alive_zero_for_our_loaded_models_only(fake: Any) -> None:
    f = fake(loaded=["gemma4:26b", "qwen3-vl:latest"])
    done = backends.OllamaBackend(_s()).unload()
    assert done == [{"server": "primary", "model": "gemma4:26b", "unloaded": True}]
    assert f.posts == [{"model": "gemma4:26b", "keep_alive": 0}]


def test_thinking_steps_use_the_tuned_first_temperature_and_a_capped_try_retries_without_thinking(tmp_path: Path) -> None:
    from repoforge.drafting.base import DraftingError, OutputInvalid, parse_output
    from repoforge.drafting.local_flow.models import SetupFix
    from repoforge.drafting.local_flow.step import StepRunner

    class D:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []
            self.requests: list[DraftRequest] = []

        def call(self, attempt_id: str, req: DraftRequest) -> Any:
            self.requests.append(req)
            if len(self.requests) == 1:
                self.calls.append({"role": req.role, "think_capped": True, "status": "invalid_output"})
                raise DraftingError("x", failures=["ollama try 1: output failed schema validation: empty response"])
            self.calls.append({"role": req.role, "status": "ok"})
            try:
                return type("R", (), {"parsed": parse_output(req, '{"setup": "x = 1"}')})()
            except OutputInvalid:
                raise

    d = D()
    runner = StepRunner(d, "a01", tmp_path / "steps.jsonl", think_temperature=0.2, think_cap_tokens=6000,  # type: ignore[arg-type]
                        think_steps=("E1-setup",))
    r = runner.run("E1-setup", {"case": {"id": "c"}, "failure": "f"}, SetupFix, lambda x: [])
    assert r.ok
    assert d.requests[0].temperature == 0.2 and d.requests[0].think is True and d.requests[0].think_cap_tokens == 6000
    assert d.requests[1].think is False and d.requests[1].think_cap_tokens is None  # retried without thinking
    log = [json.loads(x) for x in (tmp_path / "steps.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log[0]["think_runaway"] is True
