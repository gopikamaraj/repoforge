"""v2.0 Stages 4 and 4b: the World engine routes, the one-job lock, rate limits, audit entries, the revert/adopt/
reset invariants, the daily frontier quota, the visitor-key path, the session key store, the Settings status checks
and the model-source selector. Every model and provider is mocked; the real world is only read."""

from __future__ import annotations

import json
import pickle
import shutil
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

import pytest

from repoforge.ui import keystore, settings_api, world_api
from repoforge.world.versions import Store

ROOT = Path(__file__).resolve().parents[2]
FAKE = ROOT / "tests" / "fixtures" / "v20ui" / "fake_world.py"
KEY = "sk" + "-visitor-TEST-KEY-must-never-appear-7781"
SID = "s-" + "a" * 24


@pytest.fixture()
def wapi(tmp_path, monkeypatch):
    world = tmp_path / "world"
    (world / "graph").mkdir(parents=True)
    (world / "graph" / "a.json").write_text('{"a": 1}\n', encoding="utf-8")
    st = Store(world)
    st.init()
    runs = tmp_path / "runs-world"
    runs.mkdir()
    monkeypatch.setattr(world_api, "WRUNS", runs)
    monkeypatch.setattr(world_api, "ORUNS", tmp_path / "runs-ops")
    monkeypatch.setattr(world_api, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(world_api, "LOCK", tmp_path / "jobs" / ".lock")
    monkeypatch.setattr(world_api, "QUOTA", tmp_path / "jobs" / "quota.json")
    monkeypatch.setattr(world_api, "_store", lambda: Store(world))
    monkeypatch.setattr(world_api.Jobs, "_jobs", {})
    monkeypatch.setattr(world_api, "_RATE", __import__("collections").defaultdict(__import__("collections").deque))
    monkeypatch.delenv("REPOFORGE_ALLOW_PAID", raising=False)
    monkeypatch.delenv("REPOFORGE_HOUSE_PROVIDER", raising=False)
    monkeypatch.setattr(keystore, "STORE", keystore.KeyStore())

    def mode(m: str) -> None:
        monkeypatch.setattr(world_api, "COMMAND_PREFIX", [sys.executable, str(FAKE), str(runs), m])
    mode("ok")
    return st, runs, mode


def wait(jid: str, seconds: float = 60) -> world_api.Job:
    job = world_api.Jobs._jobs[jid]
    end = time.monotonic() + seconds
    while job.status in ("starting", "running") and time.monotonic() < end:
        time.sleep(0.05)
    assert job.status not in ("starting", "running")
    return job


def body(**kw):
    return {"_session": SID, **kw}


# ---------------------------------------------------------------------------------------------- reads (real world)

def test_overview_counts_come_from_the_world_files_with_sources():
    ov = world_api.overview({})
    by = {c["key"]: c for c in ov["counts"]}
    assert set(by) == {"domains", "libraries", "languages", "capabilities", "quotes", "peers2", "fitted"}
    assert all(c["source"] for c in ov["counts"]) and by["domains"]["value"] >= 12
    assert [v["version"] for v in ov["timeline"]][:1] == [1]


def test_browse_lists_domains_then_libraries_and_capabilities_with_quotes():
    top = world_api.browse({})
    assert any(d["id"] == "dom:command-line-parsing" for d in top["domains"])
    b = world_api.browse({"domain": "dom:command-line-parsing", "q": "option"})
    assert b["libraries"] and all("option" in (c["name"] + c["description"]).lower() for c in b["capabilities"])
    assert any(c["quotes"] for c in b["capabilities"])
    with pytest.raises(ValueError):
        world_api.browse({"domain": "dom:nope"})


def test_gaps_follow_the_active_versions_refit_not_the_v1_files():
    """The page's gaps are the step-8 gaps of the update that made the active version (gaps/ holds v1's lists)."""
    st = world_api._store()  # noqa: SLF001
    n = st.active()
    src = (st.manifest(n).get("source") or {})
    while src.get("correction") and src.get("base"):  # a correction (V20-D33) re-fits nothing: its base's run did
        n = src["base"]
        src = (st.manifest(n).get("source") or {})
    run = src.get("run") or src.get("experiment")
    step = ROOT / "runs" / "world" / str(run) / "steps" / "08-refit.json"
    if not run or not step.is_file():
        pytest.skip("the run that made the active version is not in this checkout")
    rec = json.loads(step.read_text(encoding="utf-8"))["targets"]
    for repo in world_api.TARGETS:
        if not rec.get(repo, {}).get("fitted"):
            continue
        want = {r["capability"] for r in rec[repo]["gaps"]["new"] + rec[repo]["gaps"]["kept"]}
        got = {r["capability"] for r in world_api.gaps({"repo": repo})["gaps"]}
        assert got == want, repo


def test_gaps_per_repo_and_catalogue():
    g = world_api.gaps({"repo": "click"})
    assert g["fitted"] and all("covered_by" in r for r in g["gaps"])
    with pytest.raises(ValueError):
        world_api.gaps({"repo": "../etc"})
    assert world_api.catalogue({})["active"] >= 1


# ---------------------------------------------------------------------------------------------- jobs and the lock

def test_update_job_streams_steps_and_ends_with_its_result(wapi):
    st, runs, _ = wapi
    out = world_api.update_start(body(domain="dom:command-line-parsing", peers="acme/one, https://github.com/a/b"))
    assert out["command"].startswith("repoforge world update --run-id ui-u-") and "--peers acme/one,a/b" in out["command"]
    job = wait(out["job"])
    assert job.status == "done", job.events[-3:]
    steps = [e["step"] for e in job.events if e["type"] == "step"]
    assert steps[0] == "01-domain" and steps[-1] == "10-report"
    assert not any("://" in e.get("line", "") for e in job.events), "a URL line was streamed"
    frames = b"".join(world_api.stream(out["job"]))
    assert b"event: end" in frames
    assert any(e["action"] == "ui-update" and e["session"] == world_api.anon(SID) for e in st.audit_log())
    assert SID not in (st.root / "AUDIT.jsonl").read_text(encoding="utf-8")  # only the anonymous label


def test_human_input_from_the_page_is_recorded_as_entered_by_a_person(wapi):
    out = world_api.experiment_start(body(domain="dom:command-line-parsing", inputs=["human"], human_capabilities=[
        {"library": "a/b", "name": "n", "source_url": "https://example.org/x", "quote": "q"}]))
    assert "--entered-by person" in out["command"]
    wait(out["job"])


def test_a_rate_limited_step_is_shown_with_the_host_that_refused(wapi):
    _, _, mode = wapi
    mode("ratelimit")
    job = wait(world_api.update_start(body(domain="dom:command-line-parsing"))["job"])
    by = {e["step"]: e for e in job.events if e["type"] == "step"}
    assert by["02-discovery"]["rate_limited"] == ["api.github.com"]
    assert all(not e["rate_limited"] for k, e in by.items() if k != "02-discovery")
    assert world_api.rate_limited({"error": "not found by the GitHub API"}) == []
    assert world_api.rate_limited(["x.org asked us to stop (rate limit)"]) == ["x.org"]


def test_one_world_job_at_a_time_and_global_actions_refuse_while_it_runs(wapi):
    st, runs, mode = wapi
    mode("slow")
    a = world_api.update_start(body(domain="dom:command-line-parsing"))
    b = world_api.experiment_start(body(domain="dom:command-line-parsing", inputs=["discovery"]))
    assert b["busy"] and "world job is running" in b["why"]
    with pytest.raises(ValueError, match="refused while a world job runs"):
        world_api.revert(body(to=1))
    with pytest.raises(ValueError, match="only the page"):
        world_api.cancel(body(job=a["job"], cancel_key="wrong"))
    world_api.cancel(body(job=a["job"], cancel_key=a["cancel_key"]))
    assert wait(a["job"]).status == "cancelled"
    assert world_api.busy() is None


def test_endpoint_outage_is_reported_and_releases_the_lock(wapi):
    _, _, mode = wapi
    mode("endpoint")
    out = world_api.update_start(body(domain="dom:command-line-parsing"))
    job = wait(out["job"])
    assert job.status == "endpoint-unavailable" and world_api.busy() is None


def test_inputs_are_validated(wapi):
    for bad in ({"domain": "dom:nope"}, {"domain": "new:x"}, {"domain": "dom:command-line-parsing", "peers": "a b"},
                {"domain": "dom:command-line-parsing", "extra": 1},
                {"domain": "dom:command-line-parsing", "model_source": "anthropic-key"}):
        with pytest.raises(ValueError):
            world_api.update_start(body(**bad))
    with pytest.raises(ValueError, match="https"):
        world_api.experiment_start(body(domain="dom:command-line-parsing", inputs=["human"], human_capabilities=[
            {"library": "a/b", "name": "n", "source_url": "http://insecure.example/x", "quote": "q"}]))
    with pytest.raises(ValueError, match="no session"):
        world_api.update_start({"domain": "dom:command-line-parsing"})


def test_rate_limit_per_session_and_route():
    sid = "s-" + "r" * 24
    for i in range(world_api.RATE_PER_MIN):
        world_api.rate_check(sid, "x", now=1000.0 + i)
    with pytest.raises(ValueError, match="too many"):
        world_api.rate_check(sid, "x", now=1010.0)
    world_api.rate_check(sid, "x", now=1100.0)  # a minute later
    world_api.rate_check("s-" + "o" * 24, "x", now=1010.0)  # another session is not affected


# ---------------------------------------------------------------------------------------------- invariants

def test_revert_adopt_and_reset_lose_nothing_and_can_be_undone(wapi):
    from repoforge.world.update import stage1b as B

    st, runs, _ = wapi
    (st.root / "graph" / "a.json").write_text('{"a": 2}\n', encoding="utf-8")
    v2 = st.snapshot(by="test", reason="second", source={}, session="t")
    st.materialise(v2)
    st._set_active(v2)
    out = world_api.revert(body(to=1, reason="try"))
    assert out["active"] == 1 and out["undo"] == {"to": v2}
    assert world_api.revert(body(to=v2))["active"] == v2  # move forward again
    assert set(st.numbers()) == {1, v2}  # nothing lost
    B.set_demo_base("dom:command-line-parsing", 1, st=st, session="t")
    r = world_api.reset(body(domain="dom:command-line-parsing", confirm=True))
    assert r["hash_check"] and st.active() == 1 and r["undo"] == {"to": v2}
    with pytest.raises(ValueError, match="confirm"):
        world_api.reset(body(domain="dom:command-line-parsing"))
    actions = [e["action"] for e in st.audit_log()]
    assert "revert" in actions and "reset-demo" in actions


# ---------------------------------------------------------------------------------------------- quota and keys

def test_daily_frontier_quota_two_then_blocked_then_reset_next_day(wapi, monkeypatch):
    _, _, _ = wapi
    monkeypatch.setenv("REPOFORGE_ALLOW_PAID", "1")
    monkeypatch.setenv("REPOFORGE_HOUSE_PROVIDER", "vertex")
    day = [date(2026, 12, 9)]
    monkeypatch.setattr(world_api, "TODAY", lambda: day[0])
    for _ in range(2):
        out = world_api.update_start(body(domain="dom:command-line-parsing", model_source="vertex"))
        assert "--provider vertex --credential house" in out["command"]
        wait(out["job"])
    assert world_api.quota()["left"] == 0
    with pytest.raises(ValueError, match="free frontier runs are used up"):
        world_api.update_start(body(domain="dom:command-line-parsing", model_source="vertex"))
    # local and code runs do not use the quota
    loc = world_api.update_start(body(domain="dom:command-line-parsing", model_source="local"))
    wait(loc["job"])
    day[0] = date(2026, 12, 10)
    assert world_api.quota()["left"] == 2


def test_house_frontier_is_off_unless_the_owner_turns_it_on(wapi, monkeypatch):
    with pytest.raises(ValueError, match="not available"):
        world_api.update_start(body(domain="dom:command-line-parsing", model_source="vertex"))
    assert settings_api.vertex_status()["available"] is False
    # post-submission Step 0.5: with no house provider named, Vertex is hidden everywhere, not shown as "off"
    monkeypatch.setattr(settings_api, "PROBE", lambda: {"live": False, "models": [], "reason": "down"})
    monkeypatch.setattr(settings_api, "_CACHE", {})
    for paid in ("0", "1"):  # ALLOW_PAID=1 alone is not enough: the provider must be named too
        monkeypatch.setenv("REPOFORGE_ALLOW_PAID", paid)
        monkeypatch.delenv("REPOFORGE_HOUSE_PROVIDER", raising=False)
        assert world_api.house_frontier() is None
        assert "vertex" not in settings_api.status({"_session": SID})
        assert "vertex" not in {s["id"] for s in settings_api.sources({"_session": SID})["sources"]}
        assert world_api.state({})["house"] is False
    keys = [s for s in settings_api.sources({"_session": SID})["sources"] if s["id"].endswith("-key")]
    assert keys and all("tested with mocked providers only" in s["label"] for s in keys)


def test_visitor_key_reaches_the_child_only_and_is_written_nowhere(wapi, tmp_path):
    _, runs, _ = wapi
    keystore.STORE.save(SID, "anthropic", KEY)
    out = world_api.update_start(body(domain="dom:command-line-parsing", model_source="anthropic-key"))
    assert KEY not in json.dumps(out)
    job = wait(out["job"])
    assert job.status == "done"
    rj = json.loads((runs / out["run"] / "run.json").read_text(encoding="utf-8"))
    assert rj["visitor_key_received"] is True and rj["credential"] == "visitor"
    assert KEY not in json.dumps(job.events) and KEY not in job.info()["command"]
    assert job._env_extra == {}  # noqa: SLF001
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert KEY not in f.read_text(encoding="utf-8", errors="replace"), f


# ---------------------------------------------------------------------------------------------- the key store

def test_key_store_ttl_forget_and_never_serialised():
    now = [0.0]
    ks = keystore.KeyStore(ttl_s=100, clock=lambda: now[0])
    ks.save(SID, "gemini", KEY)
    pub = ks.public(SID)
    assert pub["gemini"] == {"set": True, "last4": KEY[-4:], "status": "not tested"} and KEY not in json.dumps(pub)
    assert KEY not in repr(ks) and KEY not in repr(ks._d)  # noqa: SLF001
    with pytest.raises(TypeError):
        pickle.dumps(ks)
    now[0] = 50
    assert ks.use(SID, "gemini") == KEY  # use refreshes the inactivity timer
    now[0] = 140
    assert ks.use(SID, "gemini") == KEY
    now[0] = 260
    assert ks.use(SID, "gemini") is None  # 2 h (here 100 s) of inactivity
    ks.save(SID, "anthropic", KEY)
    assert ks.forget(SID)["anthropic"]["set"] is False
    assert keystore.KeyStore().public(SID)["anthropic"]["set"] is False  # a restart starts empty
    with pytest.raises(ValueError):
        ks.save(SID, "anthropic", "has space")


class FakeProvider:
    def __init__(self, result="working", models=("claude-a",)):
        self.result, self._models = result, list(models)

    def test(self):
        return self.result

    def models(self):
        return self._models


def test_settings_status_selector_and_model_lists(monkeypatch, wapi):
    monkeypatch.setattr(settings_api, "PROBE", lambda: {"live": False, "models": [], "reason": "down (URLError)"})
    monkeypatch.setattr(settings_api, "_CACHE", {})
    monkeypatch.setattr(settings_api, "MAKE", lambda pv, key: FakeProvider())
    src = {s["id"]: s for s in settings_api.sources({"_session": SID})["sources"]}
    assert src["code"]["live"] and not src["local"]["live"] and "down" in src["local"]["reason"]
    assert "vertex" not in src and not src["anthropic-key"]["live"]
    settings_api.save(body(provider="anthropic", key=KEY))
    r = settings_api.test(body(provider="anthropic"))
    assert r["result"] == "working" and KEY not in json.dumps(r)
    src = {s["id"]: s for s in settings_api.sources({"_session": SID})["sources"]}
    assert src["anthropic-key"]["live"] and src["anthropic-key"]["models"] == ["claude-a"]
    assert src["local"]["tested"] == ["gemma4:26b", "gemma4:31b"]
    monkeypatch.setattr(settings_api, "MAKE", lambda pv, key: FakeProvider(result="no-credit"))
    assert settings_api.test(body(provider="anthropic"))["result"] == "no-credit"
    src = {s["id"]: s for s in settings_api.sources({"_session": SID})["sources"]}
    assert not src["anthropic-key"]["live"] and "no-credit" in src["anthropic-key"]["reason"]
    settings_api.forget(body(provider="anthropic"))
    assert settings_api.status({"_session": SID})["keys"]["anthropic"]["set"] is False
    assert "http" not in json.dumps(settings_api.status({"_session": SID})).lower()  # never an endpoint


# ---------------------------------------------------------------------------------------------- the HTTP server

def _req(port, path, data=None, token=None, cookie=None):
    h = {"Host": f"127.0.0.1:{port}"}
    if data is not None:
        h.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}",
                  "X-RepoForge-Token": token or ""})
    if cookie:
        h["Cookie"] = cookie
    return urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST" if data is not None else "GET",
                                  data=json.dumps(data).encode() if data is not None else None, headers=h)


def _open(req):
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, dict(e.headers), e.read()


def test_server_session_cookie_settings_and_public_allowlist(monkeypatch, wapi, tmp_path):
    from tests.unit._uiserver import running

    monkeypatch.setattr(settings_api, "PROBE", lambda: {"live": True, "models": ["gemma4:31b"], "reason": None})
    monkeypatch.setattr(settings_api, "_CACHE", {})
    monkeypatch.setattr(settings_api, "MAKE", lambda pv, key: FakeProvider())
    with running(tmp_path / "traces") as srv:
        port, token = srv.server_address[1], srv.app.token
        code, headers, _ = _open(_req(port, "/api/settings/status"))
        ck = headers.get("Set-Cookie", "")
        assert code == 200 and ck.startswith("rf_sid=s-") and "HttpOnly" in ck and "SameSite=Strict" in ck
        cookie = ck.split(";")[0]
        code, _, raw = _open(_req(port, "/api/settings/save", {"provider": "gemini", "key": KEY}, token, cookie))
        assert code == 200 and KEY not in raw.decode() and json.loads(raw)["keys"]["gemini"]["last4"] == KEY[-4:]
        code, _, raw = _open(_req(port, "/api/settings/sources", cookie=cookie))
        assert any(s["id"] == "gemini-key" and s["live"] for s in json.loads(raw)["sources"])
        code, _, raw = _open(_req(port, "/api/settings/status"))  # another visitor (no cookie) sees no key
        assert json.loads(raw)["keys"]["gemini"]["set"] is False
        assert _open(_req(port, "/api/settings/save", {"provider": "gemini", "key": KEY}, "bad", cookie))[0] == 403
        monkeypatch.setenv("REPOFORGE_PUBLIC", "1")
        assert _open(_req(port, "/api/debug/start", {}, token, cookie))[0] == 403
        assert _open(_req(port, "/api/settings/forget", {"provider": "gemini"}, token, cookie))[0] == 200
        code, _, raw = _open(_req(port, "/api/world/overview"))
        assert code == 200 and json.loads(raw)["counts"]
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert KEY not in f.read_text(encoding="utf-8", errors="replace"), f
