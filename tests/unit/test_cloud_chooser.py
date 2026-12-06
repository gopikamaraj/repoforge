"""The cloud chooser (Anthropic or Gemini), with the HTTP layer mocked: no network, no key of the owner's."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from repoforge.drafting import http
from repoforge.intent import chooser as CH
from repoforge.intent import cloud, setb
from repoforge.irloop import llm

SCHEMA = {"type": "object", "properties": {"gap": {"enum": ["g1", "g2"]}, "target": {"enum": ["type-opt"]},
                                           "rules": {"type": "array", "minItems": 1, "maxItems": 3,
                                                     "items": {"type": "object", "properties": {"rule": {"enum": ["one-of"]}},
                                                               "required": ["rule"], "additionalProperties": False}}},
          "required": ["gap", "rules", "target"], "additionalProperties": False}
GOOD = {"gap": "g1", "target": "type-opt", "rules": [{"rule": "one-of"}]}


@pytest.fixture
def env(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "REPOFORGE_ANTHROPIC_MODEL", "REPOFORGE_GEMINI_MODEL",
              "REPOFORGE_ENV_FILE"):
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def fake_http(monkeypatch, payload):
    seen = []

    def request_json(method, url, *, headers=None, body=None, timeout=30.0):
        seen.append({"method": method, "url": url, "headers": headers, "body": body})
        return SimpleNamespace(data=payload, seconds=0.1, status=200)

    monkeypatch.setattr(http, "request_json", request_json)
    return seen


ANTHROPIC_REPLY = {"model": "claude-haiku-5-5-20260101", "usage": {"input_tokens": 120, "output_tokens": 30},
                   "content": [{"type": "tool_use", "name": "submit", "input": GOOD}]}
GEMINI_REPLY = {"modelVersion": "gemini-3.8-flash-001", "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 20,
                                                                          "thoughtsTokenCount": 10},
                "candidates": [{"content": {"parts": [{"text": json.dumps(GOOD)}]}}]}


def test_anthropic_call_is_temperature_zero_schema_forced_logged_and_replayable(env, tmp_path):
    env.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    seen = fake_http(env, ANTHROPIC_REPLY)
    assert cloud.ask(tmp_path, "r1", CH.SYSTEM, "choose", SCHEMA) == GOOD
    body = seen[0]["body"]
    assert seen[0]["url"] == cloud.ANTHROPIC_URL and body["temperature"] == 0 and body["model"] == "claude-haiku-5-5"
    assert body["tools"][0]["input_schema"] == SCHEMA and body["tool_choice"]["name"] == "submit"
    assert "test-key-not-real" not in json.dumps(body) and seen[0]["headers"]["x-api-key"] == "test-key-not-real"
    row = json.loads((tmp_path / "cloud-calls.jsonl").read_text(encoding="utf-8"))
    assert (row["provider"], row["model"], row["temperature"], row["invalid"]) == ("anthropic", "claude-haiku-5-5-20260101", 0, [])
    assert len(row["sha"]) == 64 and json.loads(row["text"]) == GOOD and "test-key-not-real" not in json.dumps(row)
    # replay: the logged answer, no key, no HTTP call
    env.delenv("ANTHROPIC_API_KEY")
    seen.clear()
    assert cloud.ask(tmp_path, "r1", CH.SYSTEM, "choose", SCHEMA, replay=True) == GOOD and not seen
    with pytest.raises(llm.NotInLog):
        cloud.ask(tmp_path, "r2", CH.SYSTEM, "a different prompt", SCHEMA, replay=True)


def test_gemini_call_defaults_to_the_documented_model_and_honours_the_env_override(env, tmp_path):
    env.setenv("GEMINI_API_KEY", "test-key-not-real")
    seen = fake_http(env, GEMINI_REPLY)
    assert cloud.ask(tmp_path, "r1", CH.SYSTEM, "choose", SCHEMA) == GOOD
    gen = seen[0]["body"]["generationConfig"]
    assert seen[0]["url"].endswith("/gemini-3.8-flash:generateContent")
    assert gen["temperature"] == 0 and gen["responseMimeType"] == "application/json" and gen["responseJsonSchema"] == SCHEMA
    assert seen[0]["headers"] == {"x-goog-api-key": "test-key-not-real"}
    row = json.loads((tmp_path / "cloud-calls.jsonl").read_text(encoding="utf-8"))
    assert (row["provider"], row["model"], row["tokens_out"]) == ("gemini", "gemini-3.8-flash-001", 30)
    env.setenv("REPOFORGE_GEMINI_MODEL", "models/gemini-other")
    cloud.ask(tmp_path, "r2", CH.SYSTEM, "choose again", SCHEMA)
    assert seen[1]["url"].endswith("/gemini-other:generateContent")


def test_anthropic_model_can_be_set_by_env(env, tmp_path):
    env.setenv("ANTHROPIC_API_KEY", "k")
    env.setenv("REPOFORGE_ANTHROPIC_MODEL", "claude-sonnet-5-5")
    seen = fake_http(env, ANTHROPIC_REPLY)
    cloud.ask(tmp_path, "r", CH.SYSTEM, "p", SCHEMA)
    assert seen[0]["body"]["model"] == "claude-sonnet-5-5"


@pytest.mark.parametrize("answer", [{"gap": "not-offered", "target": "type-opt", "rules": [{"rule": "one-of"}]},
                                    {"gap": "g1", "target": "type-opt", "rules": [{"rule": "invented"}]},
                                    {"gap": "g1", "target": "type-opt", "rules": [], "extra": 1}])
def test_an_answer_outside_the_schema_is_rejected_and_logged(env, tmp_path, answer):
    env.setenv("ANTHROPIC_API_KEY", "k")
    fake_http(env, {"content": [{"type": "tool_use", "input": answer}]})
    assert cloud.ask(tmp_path, "r", CH.SYSTEM, "p", SCHEMA) is None
    row = json.loads((tmp_path / "cloud-calls.jsonl").read_text(encoding="utf-8"))
    assert row["invalid"], "the rejection is recorded in the decision log"
    assert cloud.ask(tmp_path, "r", CH.SYSTEM, "p", SCHEMA, replay=True) is None   # and replays as rejected


def test_text_that_is_not_json_is_rejected(env, tmp_path):
    env.setenv("GEMINI_API_KEY", "k")
    fake_http(env, {"candidates": [{"content": {"parts": [{"text": "I would pick g1"}]}}]})
    assert cloud.ask(tmp_path, "r", CH.SYSTEM, "p", SCHEMA) is None
    assert json.loads((tmp_path / "cloud-calls.jsonl").read_text(encoding="utf-8"))["invalid"] == ["not valid JSON"]


def test_provider_choice(env):
    assert cloud.provider()[0] is None and not cloud.available()
    env.setenv("GEMINI_API_KEY", "k")
    assert cloud.provider()[0] == "gemini"
    env.setenv("ANTHROPIC_API_KEY", "k")
    assert cloud.provider()[0] == "anthropic"                       # first keyed, in the documented order
    assert cloud.provider("gemini")[0] == "gemini"
    env.delenv("GEMINI_API_KEY")
    assert cloud.provider("gemini")[0] is None                      # asked for, but no key
    with pytest.raises(SystemExit):
        cloud.provider("openai")


def test_chooser_cloud_without_a_key_stops_before_anything_runs(env, tmp_path):
    env.setenv("REPOFORGE_DATA_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as e:
        setb.run("click", 1, "nokey", chooser="cloud", provider="gemini")
    assert "GEMINI_API_KEY" in str(e.value)


def test_auto_order_is_local_model_then_cloud_key_then_code(env, monkeypatch):
    order = []
    f = object.__new__(setb.Factory)
    f.run_id, f.out = "x", None
    monkeypatch.setattr(setb.Factory, "model_trials", lambda self, pid, who, trail: order.append(who))
    monkeypatch.setattr(setb.Factory, "heuristic_trials", lambda self, pid, trail, tried: order.append("heuristic"))
    monkeypatch.setattr(setb.K, "write", lambda *a, **k: None)
    f.out = __import__("pathlib").Path(".")
    for allow, expect in ((True, ["model", "cloud", "heuristic"]), (False, ["model", "heuristic"])):
        order.clear()
        f.settings = {"chooser": "auto", "allow_cloud": allow}
        f.idea("p", [])
        assert order == expect
    order.clear()
    f.settings = {"chooser": "cloud", "allow_cloud": True}
    f.idea("p", [])
    assert order == ["cloud"]
