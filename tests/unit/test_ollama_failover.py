"""The Ollama backend's optional second server: used when the first is busy with another client's model,
or when the first fails with an infrastructure error. Records name the server, never its URL."""

from __future__ import annotations

from typing import Any

import pytest

from repoforge.drafting import backends, http
from repoforge.drafting.base import DraftRequest
from repoforge.drafting.redact import Redactor
from repoforge.drafting.settings import DraftingSettings

U1, U2 = "https://one.example-a.test", "https://two.example-b.test"


def _settings(**kw: Any) -> DraftingSettings:
    base: dict[str, Any] = {"ollama_base_url": U1, "repoforge_ollama_model": "gemma4:26b",
                            "ollama_base_url2": U2, "repoforge_ollama_model2": "gemma4:31b",
                            "ollama_cf_access_client_id": "id-one", "ollama_cf_access_client_secret": "secret-one"}
    base.update(kw)
    return DraftingSettings(_env_file=None, **base)


class FakeServers:
    def __init__(self, loaded1: list[str], fail1: bool = False) -> None:
        self.loaded1, self.fail1, self.chats, self.headers = loaded1, fail1, [], {}

    def request_json(self, method: str, url: str, *, headers: dict[str, str] | None = None, body: Any = None,
                     timeout: float = 0) -> http.Response:
        if url.endswith("/api/ps"):
            return http.Response(200, {"models": [{"name": n} for n in self.loaded1]}, 0.0)
        if url.endswith("/api/tags"):
            names = ["gemma4:26b"] if url.startswith(U1) else ["gemma4:31b", "gemma4:12b"]
            return http.Response(200, {"models": [{"name": n, "digest": f"d-{n}"} for n in names]}, 0.0)
        return http.Response(200, {"capabilities": ["completion", "thinking"]}, 0.0)

    def stream_json_lines(self, url: str, *, headers: dict[str, str] | None = None, body: Any = None,
                          timeout: float = 0) -> Any:
        self.chats.append((url.split("/api")[0], body["model"]))
        self.headers[url.split("/api")[0]] = dict(headers or {})
        if self.fail1 and url.startswith(U1):
            raise http.InfraError("HTTP 524 (Cloudflare tunnel error)")
        yield {"message": {"content": '{"ok": true}'}}
        yield {"done": True, "model": body["model"], "prompt_eval_count": 10, "eval_count": 5,
               "load_duration": 1_000_000_000}


@pytest.fixture
def servers(monkeypatch: pytest.MonkeyPatch) -> Any:
    def make(loaded1: list[str], fail1: bool = False) -> FakeServers:
        f = FakeServers(loaded1, fail1)
        monkeypatch.setattr(http, "request_json", f.request_json)
        monkeypatch.setattr(http, "stream_json_lines", f.stream_json_lines)
        return f
    return make


def _req() -> DraftRequest:
    return DraftRequest(role="C1-api", system="s", prompt="p", inputs={}, max_output_tokens=100)


def test_busy_primary_sends_the_call_to_the_second_server_with_its_model(servers: Any) -> None:
    f = servers(["qwen3-vl:latest"])
    comp = backends.OllamaBackend(_settings()).complete(_req(), seed=0)
    assert f.chats == [(U2, "gemma4:31b")]
    assert comp.meta["server"] == "secondary" and comp.model_requested == "gemma4:31b"
    assert "qwen3-vl" in comp.meta["failover_reason"] and U2 not in str(comp.meta)
    assert f.headers[U2] == {}  # different parent domain: the first server's Access token is not sent


def test_idle_or_ready_primary_keeps_the_call(servers: Any) -> None:
    for loaded in ([], ["gemma4:26b"]):
        f = servers(loaded)
        comp = backends.OllamaBackend(_settings()).complete(_req(), seed=0)
        assert f.chats == [(U1, "gemma4:26b")] and comp.meta["server"] == "primary"
        assert "failover_reason" not in comp.meta


def test_infrastructure_failure_on_the_primary_is_tried_on_the_second_server(servers: Any) -> None:
    f = servers([], fail1=True)
    comp = backends.OllamaBackend(_settings()).complete(_req(), seed=0)
    assert f.chats == [(U1, "gemma4:26b"), (U2, "gemma4:31b")] and comp.meta["server"] == "secondary"
    assert "primary failed" in comp.meta["failover_reason"]


def test_without_a_second_server_nothing_changes(servers: Any) -> None:
    f = servers(["qwen3-vl:latest"])
    comp = backends.OllamaBackend(_settings(ollama_base_url2=None)).complete(_req(), seed=0)
    assert f.chats == [(U1, "gemma4:26b")] and comp.meta["server"] == "primary"


def test_the_second_url_and_its_host_are_redacted() -> None:
    r = Redactor(_settings().secret_values())
    text = r(f"failed at {U2}/api/chat and two.example-b.test")
    assert "two.example-b.test" not in text and "example-b" not in text
