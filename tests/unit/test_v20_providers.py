"""v2.0 Stage 2: frontier providers with mocked HTTP only (no network, no paid call)."""

import json

import pytest

from repoforge.world import providers as PV

KEY = "sk-test-NEVER-LOGGED-1234"


def opener_for(status, payload, seen):
    def op(req, timeout):
        seen.append(req)
        return status, json.dumps(payload).encode()
    return op


def test_anthropic_forced_tool_json_and_usage():
    seen = []
    p = PV.Anthropic(KEY, "claude-haiku-5-5", opener=opener_for(200, {
        "model": "claude-haiku-5-5", "content": [{"type": "tool_use", "input": {"ok": True}}],
        "usage": {"input_tokens": 10, "output_tokens": 3}, "stop_reason": "tool_use"}, seen))
    r = p.complete("s", "p", {"type": "object"}, 16)
    assert json.loads(r.text) == {"ok": True} and r.tokens_in == 10 and r.credential == "house"
    body = json.loads(seen[0].data)
    assert body["tool_choice"]["name"] == "submit" and body["temperature"] == 0.0
    assert KEY not in json.dumps(p.describe()) and KEY not in repr(r)


def test_gemini_and_vertex_json_output():
    seen = []
    data = {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2, "thoughtsTokenCount": 1}}
    g = PV.Gemini(KEY, opener=opener_for(200, data, seen))
    r = g.complete("s", "p", {"type": "object"}, 16)
    assert r.text == '{"ok": true}' and r.tokens_out == 3
    assert json.loads(seen[0].data)["generationConfig"]["responseMimeType"] == "application/json"
    v = PV.Vertex(project="proj", region="us-central1", token=lambda: "tok", opener=opener_for(200, data, seen))
    assert v.complete("s", "p", {}, 8).credential == "vertex ADC"
    assert seen[-1].full_url.startswith("https://us-central1-aiplatform.googleapis.com/v1/projects/proj/")
    assert v.describe()["project"] == "proj"


@pytest.mark.parametrize("status,body,kind", [(401, b"{}", "invalid"), (429, b"{}", "rate-limited"),
                                              (400, b'{"error":"credit balance is too low"}', "no-credit"),
                                              (503, b"", "unavailable"), (400, b"{}", "bad-request")])
def test_errors_are_classified_and_never_hold_the_key(status, body, kind):
    p = PV.Anthropic(KEY, opener=lambda req, t: (status, body + KEY.encode()))
    with pytest.raises(PV.ProviderError) as e:
        p.complete("s", "p", {}, 8)
    assert e.value.kind == kind and KEY not in str(e.value)
    assert p.test() == kind


def test_model_lists_are_filtered():
    g = PV.Gemini(KEY, opener=opener_for(200, {"models": [
        {"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/text-embedding-1", "supportedGenerationMethods": ["embedContent"]},
        {"name": "models/gemini-x-image", "supportedGenerationMethods": ["generateContent"]}]}, []))
    assert g.models() == ["gemini-x"]
    a = PV.Anthropic(KEY, opener=opener_for(200, {"data": [{"id": "claude-a"}, {"id": "other"}]}, []))
    assert a.models() == ["claude-a"]


def test_world_model_logs_frontier_calls_and_replays_without_a_key(tmp_path):
    from repoforge.world.llm import WorldModel

    payload = {"model": "claude-haiku-5-5", "content": [{"type": "tool_use", "input": {"ok": True}}],
               "usage": {"input_tokens": 9, "output_tokens": 2}}
    pv = PV.Anthropic(KEY, opener=opener_for(200, payload, []), credential="visitor key")
    kw = dict(log_dir=tmp_path / "decisions", calls_log=tmp_path / "model-calls.jsonl")
    q = dict(stage="u1", purpose="p", system="s", prompt="say ok", schema={"type": "object"}, check=lambda d: None)
    live = WorldModel(mode="live", provider=pv, **kw)
    assert live.ask(**q).data == {"ok": True}
    rec = json.loads((tmp_path / "model-calls.jsonl").read_text(encoding="utf-8"))
    assert (rec["provider"], rec["credential"], rec["tokens_in"]) == ("anthropic", "visitor key", 9)
    replay = WorldModel(mode="replay", **kw)  # no provider, no key
    a = replay.ask(**q)
    assert a.data == {"ok": True} and a.calls == 0
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert KEY not in f.read_text(encoding="utf-8", errors="replace"), f


def test_world_model_frontier_outage_is_an_endpoint_error(tmp_path):
    from repoforge.drafting.base import EndpointError
    from repoforge.world.llm import WorldModel

    pv = PV.Gemini(KEY, opener=lambda req, t: (503, b""))
    m = WorldModel(mode="live", provider=pv, log_dir=tmp_path / "d", calls_log=tmp_path / "c.jsonl")
    with pytest.raises(EndpointError):
        m.ask(stage="u1", purpose="p", system="s", prompt="x", schema={}, check=lambda d: None)
