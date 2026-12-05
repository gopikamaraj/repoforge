"""Drafting settings precedence, redaction and `config check` (STEP3_PROMPT §1.0)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from repoforge.drafting.check import check, render
from repoforge.drafting.redact import Redactor, host_hash, redact_url
from repoforge.drafting.settings import DraftingConfigError, load_settings, parse_chain

KEYS = ("REPOFORGE_DRAFTER", "OLLAMA_BASE_URL", "REPOFORGE_OLLAMA_MODEL", "OLLAMA_CF_ACCESS_CLIENT_ID",
        "OLLAMA_CF_ACCESS_CLIENT_SECRET", "GEMINI_API_KEY", "REPOFORGE_GEMINI_MODEL", "ANTHROPIC_API_KEY",
        "REPOFORGE_ANTHROPIC_MODEL", "REPOFORGE_BUDGET_TOTAL_USD", "REPOFORGE_BUDGET_PER_ATTEMPT_USD",
        "REPOFORGE_OLLAMA_TIMEOUT_S")


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


def _env(tmp_path: Path, text: str) -> Path:
    p = tmp_path / ".env"
    p.write_text(text, encoding="utf-8")
    return p


def test_defaults_without_env_file(tmp_path: Path) -> None:
    loaded = load_settings(env_file=tmp_path / "missing.env")
    assert loaded.settings.chain == ("ollama",)  # paid backends are opt-in only (Step 3 cost incident)
    assert loaded.settings.repoforge_allow_paid_backends is False
    assert loaded.settings.repoforge_budget_total_usd == 10
    assert loaded.settings.repoforge_budget_per_attempt_usd == 1
    assert not loaded.env_file_found
    assert loaded.sources["repoforge_drafter"] == "default"


def test_precedence_cli_over_env_over_dotenv_over_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _env(tmp_path, "REPOFORGE_DRAFTER=gemini\nREPOFORGE_OLLAMA_MODEL=from-file\nREPOFORGE_GEMINI_MODEL=g-file\n")
    monkeypatch.setenv("REPOFORGE_OLLAMA_MODEL", "from-env")
    loaded = load_settings({"drafter": "anthropic"}, env_file=env)
    s = loaded.settings
    assert s.chain == ("anthropic",)
    assert s.repoforge_ollama_model == "from-env"
    assert s.repoforge_gemini_model == "g-file"
    assert s.repoforge_anthropic_model is None
    assert loaded.sources["repoforge_drafter"] == "cli"
    assert loaded.sources["repoforge_ollama_model"] == "environment"
    assert loaded.sources["repoforge_gemini_model"] == ".env"
    assert loaded.sources["repoforge_anthropic_model"] == "default"


def test_empty_values_count_as_unset(tmp_path: Path) -> None:
    loaded = load_settings(env_file=_env(tmp_path, "GEMINI_API_KEY=\nREPOFORGE_GEMINI_MODEL=\n"))
    assert loaded.settings.gemini_api_key is None
    assert loaded.sources["gemini_api_key"] == "default"


def test_chain_parsing() -> None:
    assert parse_chain(" Ollama , gemini ") == ("ollama", "gemini")
    assert parse_chain("anthropic") == ("anthropic",)
    with pytest.raises(DraftingConfigError):
        parse_chain("ollama,openai")
    with pytest.raises(DraftingConfigError):
        parse_chain("ollama,ollama")
    with pytest.raises(DraftingConfigError):
        parse_chain(" , ")


def test_unknown_backend_in_env_file_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(DraftingConfigError):
        load_settings(env_file=_env(tmp_path, "REPOFORGE_DRAFTER=ollama,mystery\n"))


def test_secrets_are_masked_in_repr(tmp_path: Path) -> None:
    fake_key = "AIza" + "Q" * 35  # built at run time so the source holds no key-shaped literal
    loaded = load_settings(env_file=_env(tmp_path, f"GEMINI_API_KEY={fake_key}\n"))
    assert fake_key not in repr(loaded.settings)


def test_redact_url_and_values() -> None:
    url = "https://secret-tunnel.example.com/"
    assert redact_url(url) == f"https://host#{host_hash('secret-tunnel.example.com')}"
    r = Redactor({"OLLAMA_BASE_URL": url, "GEMINI_API_KEY": "AIzaSECRETVALUE123"})
    text = r("GET https://secret-tunnel.example.com/api/tags failed; host secret-tunnel.example.com; key AIzaSECRETVALUE123")
    assert "secret-tunnel" not in text and "SECRETVALUE" not in text
    assert "[redacted:GEMINI_API_KEY]" in text and "host#" in text
    assert r.obj({"a": ["AIzaSECRETVALUE123"]}) == {"a": ["[redacted:GEMINI_API_KEY]"]}


def test_offline_check_never_prints_secret_values(tmp_path: Path) -> None:
    env = _env(tmp_path, "\n".join([
        "REPOFORGE_DRAFTER=ollama,gemini,anthropic",
        "OLLAMA_BASE_URL=https://very-secret-host.trycloudflare.com",
        "REPOFORGE_OLLAMA_MODEL=qwen2.5-coder:14b",
        "OLLAMA_CF_ACCESS_CLIENT_ID=cfid0123456789abcdef.access",
        "OLLAMA_CF_ACCESS_CLIENT_SECRET=cfsecret0123456789abcdef",
        "GEMINI_API_KEY=AIzaSECRETSECRETSECRET",
        "ANTHROPIC_API_KEY=sk-ant-SECRETSECRETSECRET",
    ]) + "\n")
    loaded = load_settings(env_file=env)
    out = render(loaded, check(loaded, network=False), network=False)
    for secret in ("very-secret-host", "cfid0123", "cfsecret", "AIzaSECRET", "sk-ant-SECRET"):
        assert secret not in out
    assert "GEMINI_API_KEY                   set" in out
    assert "REPOFORGE_GEMINI_MODEL           missing" in out
    assert "ollama -> gemini -> anthropic" in out
    assert "chain ready: NO" in out


class _FakeOllama(BaseHTTPRequestHandler):
    seen_headers: list[dict[str, str]] = []

    def log_message(self, *args: object) -> None:  # keep test output quiet
        pass

    def _send(self, status: int, payload: object) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        type(self).seen_headers.append({k.lower(): v for k, v in self.headers.items()})
        if self.headers.get("CF-Access-Client-Secret") != "cf-secret-value":
            return self._send(403, {"error": "forbidden"})
        if self.path == "/api/version":
            return self._send(200, {"version": "9.9.9"})
        if self.path == "/api/tags":
            return self._send(200, {"models": [{"name": "tiny:7b", "digest": "abc123", "size": 42,
                                                "details": {"parameter_size": "7B", "quantization_level": "Q4_K_M"}}]})
        self._send(404, {})

    def do_POST(self) -> None:  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self._send(200, {"details": {"family": "tiny"}, "model_info": {"tiny.context_length": 32768},
                         "parameters": "num_ctx 8192\ntemperature 0.7"})


@pytest.fixture
def fake_ollama() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllama)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_ollama_check_sends_access_headers_and_reads_model(tmp_path: Path, fake_ollama: str) -> None:
    env = _env(tmp_path, f"REPOFORGE_DRAFTER=ollama\nOLLAMA_BASE_URL={fake_ollama}\nREPOFORGE_OLLAMA_MODEL=tiny:7b\n"
                         "OLLAMA_CF_ACCESS_CLIENT_ID=cf-id-value\nOLLAMA_CF_ACCESS_CLIENT_SECRET=cf-secret-value\n")
    loaded = load_settings(env_file=env)
    st = {s.name: s for s in check(loaded)}["ollama"]
    assert st.reachable and st.model_exists and st.ready
    assert st.model_detail["quantization"] == "Q4_K_M"
    assert st.model_detail["context_length"] == 32768
    assert st.model_detail["num_ctx_parameter"] == "8192"
    assert _FakeOllama.seen_headers[-1]["cf-access-client-id"] == "cf-id-value"
    out = render(loaded, list({s.name: s for s in check(loaded)}.values()), network=True)
    assert "127.0.0.1" not in out and "cf-secret-value" not in out and "chain ready: yes" in out


def test_ollama_check_reports_access_refusal_and_missing_model(tmp_path: Path, fake_ollama: str) -> None:
    env = _env(tmp_path, f"REPOFORGE_DRAFTER=ollama\nOLLAMA_BASE_URL={fake_ollama}\nREPOFORGE_OLLAMA_MODEL=tiny:7b\n")
    st = {s.name: s for s in check(load_settings(env_file=env))}["ollama"]
    assert st.reachable is False and "HTTP 403" in st.reach_detail and "Access" in st.reach_detail
    env = _env(tmp_path, f"REPOFORGE_DRAFTER=ollama\nOLLAMA_BASE_URL={fake_ollama}\nREPOFORGE_OLLAMA_MODEL=other\n"
                         "OLLAMA_CF_ACCESS_CLIENT_ID=x-id\nOLLAMA_CF_ACCESS_CLIENT_SECRET=cf-secret-value\n")
    st = {s.name: s for s in check(load_settings(env_file=env))}["ollama"]
    assert st.reachable and st.model_exists is False and st.model_detail["installed"] == ["tiny:7b"]


def test_unreachable_ollama_is_reported(tmp_path: Path) -> None:
    env = _env(tmp_path, "REPOFORGE_DRAFTER=ollama\nOLLAMA_BASE_URL=http://127.0.0.1:9\nREPOFORGE_OLLAMA_MODEL=m\n")
    st = {s.name: s for s in check(load_settings(env_file=env))}["ollama"]
    assert st.reachable is False and not st.ready
