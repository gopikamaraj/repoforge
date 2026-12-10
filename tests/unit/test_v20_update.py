"""v2.0 Stage 1: the update pipeline end to end, with mocked network, mocked fetch and a scripted model."""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
from pathlib import Path

import pytest

from repoforge.world import paths as P
from repoforge.world.llm import Answer
from repoforge.world.update import discover as D
from repoforge.world.update import pipeline as PL
from repoforge.world.update import sections as SC
from repoforge.world.update.net import Http, NotCached, Refused, robots_allows, robots_rules
from repoforge.world.versions import Store

DOC = """# Options

An option that is required must be given on the command line, otherwise the parser reports an error.
For example `--name` with `required=True` fails when it is missing: the error is "Missing option '--name'".
Values are converted to the declared type before the command runs; an int option given `x` is rejected.
""" * 3

BUILD = """# Building from source

Run cmake to configure the build directory, then make. Use -DCMAKE_BUILD_TYPE=Release with gcc or clang.
cmake --build . ; make install ; pip install -e . ; the compiler must support C++17 and cmake 3.15.
""" * 3

SEARCH = {"items": [
    {"full_name": "acme/argkit", "language": "Python", "description": "command line argument parsing options",
     "topics": ["cli", "command-line-parser"], "stargazers_count": 5000, "pushed_at": "2026-10-01T00:00:00Z",
     "fork": False, "archived": False},
    {"full_name": "acme/awesome-cli", "language": "Python", "description": "a list of command line things",
     "topics": [], "stargazers_count": 9000, "pushed_at": "2026-10-01T00:00:00Z", "fork": False, "archived": False},
    {"full_name": "pallets/click", "language": "Python", "description": "command line", "topics": [],
     "stargazers_count": 15000, "pushed_at": "2026-10-01T00:00:00Z", "fork": False, "archived": False}]}


def opener(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    assert "repoforge-world" in headers["User-Agent"] and "@" not in headers["User-Agent"]
    if url.endswith("/robots.txt"):
        return 404, b""
    if "api.github.com/search" in url:
        return 200, json.dumps(SEARCH).encode()
    if "registry.npmjs.org" in url:
        return 200, b'{"objects": []}'
    if "crates.io" in url:
        return 200, b'{"crates": []}'
    if "raw.githubusercontent.com/acme/argkit" in url and url.endswith("README.md"):
        return 200, b"argkit parses command line options and arguments, required options, types and errors"
    return 404, b""


class ScriptedModel:
    """Extraction: one capability quoting the section's first sentence; support: everything; grouping: nothing."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def ask(self, *, stage: str, purpose: str, system: str, prompt: str, schema, check, max_tokens: int = 0,
            tries: int = 2) -> Answer:
        self.asked.append(purpose)
        if purpose.startswith("extract:"):
            dom = schema["properties"]["capabilities"]["items"]["properties"]["domain"]["enum"][0]
            q = "An option that is required must be given on the command line, otherwise the parser reports an error."
            if q not in prompt:
                return Answer({"capabilities": []}, True, 1, 1)
            cap = {"name": "required option missing raises error", "description": "A required option must be given.",
                   "given": "an option marked required", "when": "the command line omits it",
                   "then": "parsing fails with a missing-option error",
                   "examples": [{"input": "`prog` (no --name)", "outcome": "error: Missing option '--name'"},
                                {"input": "`prog --name x`", "outcome": "name = 'x'"}],
                   "quotes": [q], "domain": dom, "effects": []}
            return Answer({"capabilities": [cap]}, True, 1, 1)
        if purpose.startswith("support:"):
            ids = schema["properties"]["supported"]["items"]["enum"]
            return Answer({"supported": ids}, True, 1, 1)
        if purpose.startswith("peers:"):
            return Answer({"repositories": ["acme/made-up-by-model"]}, True, 1, 1)
        if purpose.startswith("merge:"):
            return Answer({"groups": []}, True, 1, 1)
        raise AssertionError(purpose)


@pytest.fixture()
def world(tmp_path, monkeypatch):
    root = tmp_path / "world"
    store1 = Store(P.WORLD)
    for rel, sha in store1.manifest(1)["files"].items():
        t = root / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes((store1.objects / sha).read_bytes())
    s = Store(root)
    s.init()
    cache = tmp_path / "cache"
    monkeypatch.setattr(P, "CACHE", cache)

    def fake_check_app(a, cache_root, index, refused):
        dest = cache_root / "repos" / a.github.replace("/", "--")
        (dest / "docs").mkdir(parents=True, exist_ok=True)
        (dest / "docs" / "options.md").write_text(DOC, encoding="utf-8", newline="\n")
        (dest / "docs" / "building.md").write_text(BUILD, encoding="utf-8", newline="\n")
        (dest / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.15)\n" * 30, encoding="utf-8")
        (dest / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        app = "app:" + a.language + ":" + a.name
        for rel, kind in (("docs/options.md", "doc"), ("docs/building.md", "doc"), ("CMakeLists.txt", "doc"),
                          ("LICENSE", "licence")):
            index.add(f"{app}@abc123/{rel}", url=f"https://raw.githubusercontent.com/{a.github}/abc/{rel}",
                      local=dest / rel, app=app, path=rel, kind=kind, retrieved="2026-12-09")
        a.sha, a.ref, a.licence, a.licence_files = "abc123" * 6 + "abcd", "v1.0.0", "MIT", ["LICENSE"]
        a.docs, a.docs_bytes, a.kept = ["docs/options.md", "docs/building.md", "CMakeLists.txt"], 100, True
        return a

    monkeypatch.setattr(PL, "check_app", fake_check_app)
    monkeypatch.setattr(PL, "readme_profiles", lambda world, g: None)  # ranking data: tested separately below
    return s, tmp_path


def _run(s, tmp_path, mode="live", review="auto", **kw):
    settings = (PL.Settings(run_id="t1", domain="dom:command-line-parsing", targets=[], review=review, **kw)
                if mode == "live" else PL.Settings(**json.loads((tmp_path / "runs" / "t1" / "run.json")
                                                                .read_text(encoding="utf-8"))))
    http = Http(P.CACHE, mode=mode, opener=opener if mode == "live" else None)
    return PL.UpdateRun(settings, mode=mode, runs=tmp_path / "runs", store=s, http=http, model=ScriptedModel()).run()


def test_update_adds_a_peer_and_a_capability_and_replays_byte_identical(world):
    s, tmp = world
    res = _run(s, tmp)
    assert res["version"] == 2 and s.active() == 2, res
    steps = tmp / "runs" / "t1" / "steps"
    disc = json.loads((steps / "02-discovery.json").read_text(encoding="utf-8"))
    reasons = {c["full_name"]: c["reason"] for c in disc["candidates"]}
    assert disc["kept"] == ["acme/argkit"]
    assert reasons["acme/awesome-cli"] == "a list, not a library"
    assert reasons["pallets/click"] == "already in the world"
    fetch = json.loads((steps / "03-fetch.json").read_text(encoding="utf-8"))
    labels = {r["path"]: r["label"] for v in fetch["sections"].values() for r in v}
    assert labels["CMakeLists.txt"] == "not-docs" and labels["docs/building.md"] in ("build", "meta")
    ver = json.loads((steps / "07-version.json").read_text(encoding="utf-8"))
    assert ver["diff"]["applications_added"] == ["app:python:argkit"]
    assert len(ver["diff"]["capabilities_added"]) == 1
    prov = json.loads((s.root / "graph" / "provenance.json").read_text(encoding="utf-8"))
    cid = ver["diff"]["capabilities_added"][0]
    assert prov["capabilities"][cid]["proposed_by"] == "local model"
    assert prov["applications"]["app:python:argkit"]["proposed_by"] == "discovery code"
    assert (s.root / "updates" / "t1" / "REPORT.md").is_file()
    # version 1 is untouched and can be restored
    s.revert(1, reason="back to the start")
    assert not (s.root / "graph" / "provenance.json").exists()
    # replay: no network (no opener: only the HTTP cache answers). The scripted model stands in for the decision
    # log here; the real decision-log replay is checked on the live runs (docs/v20/PROGRESS.md).
    rep = _run(s, tmp, mode="replay")
    assert rep["identical"], rep["differences"]


def test_review_queue_mode_accepts_nothing(world):
    s, tmp = world
    res = _run(s, tmp, review="queue")
    queue = json.loads((tmp / "runs" / "t1" / "world" / "updates" / "t1" / "queue.json").read_text(encoding="utf-8"))
    assert queue and all(q["status"] == "pending" for q in queue)
    ver = json.loads((tmp / "runs" / "t1" / "steps" / "07-version.json").read_text(encoding="utf-8"))
    assert ver["diff"]["capabilities_added"] == []
    assert res["version"] == 2  # the version records the update (its queue and report), with no new capability


def test_frontier_needs_a_provider_and_is_recorded_not_run(world):
    s, tmp = world
    with pytest.raises(PL.UpdateError):
        PL.Settings(run_id="x", domain="d", sources=["frontier"]).check()
    _run(s, tmp, sources=["auto", "local", "frontier"], provider="vertex")
    disc = json.loads((tmp / "runs" / "t1" / "steps" / "02-discovery.json").read_text(encoding="utf-8"))
    assert disc["frontier"].startswith("not run")


def test_robots_wildcards_and_host_allowlist(tmp_path):
    rules = robots_rules("User-agent: *\nDisallow: /pypi/*/json\nDisallow: /search*\nAllow: /search/ok$\n")
    assert not robots_allows(rules, "/pypi/click/json") and robots_allows(rules, "/project/click/")
    assert robots_allows(rules, "/search/ok") and not robots_allows(rules, "/search/other")
    h = Http(tmp_path, opener=lambda u, h: (200, b"x"))
    with pytest.raises(Refused):
        h.get("https://example.com/page")
    r = Http(tmp_path, mode="replay")
    with pytest.raises(NotCached):
        r.get("https://api.github.com/search/repositories?q=x")


def test_rate_limit_answer_stops_the_host(tmp_path):
    h = Http(tmp_path, opener=lambda u, hd: (404, b"") if u.endswith("robots.txt") else (429, b""))
    with pytest.raises(Refused):
        h.get("https://api.github.com/search/repositories?q=a")
    with pytest.raises(Refused):
        h.get("https://api.github.com/search/repositories?q=b")
    assert sum(1 for e in h.log if e.get("stopped")) == 1


def test_section_classifier_drops_build_material():
    from repoforge.world import extract as X

    assert SC.classify_file("CMakeLists.txt").label == "not-docs"
    assert SC.classify_file("docs/CONTRIBUTING.md").label == "not-docs"
    assert SC.classify_file("docs/guide.md") is None
    s = X.Section("k", 0, len(BUILD), "Building from source", BUILD)
    assert not SC.classify(s, "docs/building.md").keep
    s2 = X.Section("k", 0, len(DOC), "Options", DOC)
    assert SC.classify(s2, "docs/options.md").keep


def test_topic_guesses_and_ranking_keep_people_first(tmp_path):
    assert D.topic_guesses("command-line parsing")[:2] == ["command-line-parsing", "command-line-parser"]
    a = D.Candidate("x/a", "python", description="parsing", stars=10)
    b = D.Candidate("x/b", "", proposed_by="person", description="unrelated")
    h = Http(tmp_path, opener=lambda u, hd: (404, b""))
    D.rank(h, [a, b], {"parsing"}, set(), top_n=0, readme_pool=0)
    assert b.kept and b.reason == "named by a person" and not a.kept


def test_no_user_agent_or_request_carries_personal_data():
    from repoforge.world.update import net

    assert re.fullmatch(r"[A-Za-z0-9 ./();,+-]+", net.USER_AGENT)
    assert "@" not in net.USER_AGENT and "github.com/" not in net.USER_AGENT
    shutil.rmtree(Path("nonexistent-dir-for-lint"), ignore_errors=True)


# --- Stage 1b ----------------------------------------------------------------------------------------------------

def _exp(s, tmp_path, run_id, sources, human=None, peers=()):
    from repoforge.world.update.net import Http as H

    st = PL.Settings(run_id=run_id, domain="dom:command-line-parsing", targets=[], sources=list(sources),
                     peers=list(peers), experiment=True, base=1, inputs=",".join(sources), human=human)
    return PL.UpdateRun(st, mode="live", runs=tmp_path / "runs", store=s, http=H(P.CACHE, opener=opener),
                        model=ScriptedModel()).run()


def test_experiments_never_move_active_and_adopt_does(world):
    from repoforge.world.update import stage1b as B

    s, tmp = world
    a = _exp(s, tmp, "ea", ["auto"])  # discovery only: libraries, no model, no capabilities
    b = _exp(s, tmp, "eb", ["auto", "local"])
    assert a["version"] is None and b["version"] is None and s.active() == 1 and s.numbers() == [1]
    da = json.loads((tmp / "runs" / "ea" / "steps" / "07-version.json").read_text(encoding="utf-8"))["diff"]
    assert da["applications_added"] == ["app:python:argkit"] and da["capabilities_added"] == []
    res = B.compare(["ea", "eb"], runs=tmp / "runs", out=tmp / "cmp")
    assert res["unique_contributions"]["ea"] == [] and len(res["unique_contributions"]["eb"]) == 1
    assert (tmp / "cmp" / "COMPARE.md").is_file()
    B.set_demo_base("dom:command-line-parsing", 1, st=s)
    out = B.adopt("eb", store=s, runs=tmp / "runs")
    assert out["version"] == 2 and s.active() == 2
    with pytest.raises(PL.UpdateError):
        B.adopt("eb", store=s, runs=tmp / "runs")
    r = B.reset_demo("dom:command-line-parsing", st=s, runs=tmp / "runs")
    assert r["hash_check"] and s.active() == 1 and r["discarded"] == ["ea"]  # eb was adopted: kept
    assert (tmp / "runs" / "ea" / "steps").is_dir()  # discarded means marked, never deleted
    assert [e["action"] for e in s.audit_log()][-1] == "reset-demo"


def test_human_capability_is_verified_by_code_like_model_output(world, tmp_path):
    s, tmp = world
    page = "https://raw.githubusercontent.com/acme/argkit/HEAD/docs/flags.md"
    good_q = "A flag given twice counts twice: -vv sets verbosity to 2."
    text = "# Flags\n\n" + good_q + "\n"

    def op(url, headers):
        if url == page:
            return 200, text.encode()
        return opener(url, headers)

    human = tmp_path / "human.json"
    human.write_text(json.dumps({"capabilities": [
        {"library": "acme/argkit", "name": "count repeated flags", "description": "Repeating a flag counts it.",
         "given": "a counting flag", "when": "it is given twice", "then": "its value is 2",
         "examples": [{"input": "`-vv`", "outcome": "verbosity = 2"}, {"input": "`-v`", "outcome": "verbosity = 1"}],
         "source_url": page, "quote": good_q},
        {"library": "acme/argkit", "name": "invented behaviour", "description": "x", "given": "a flag",
         "when": "always", "then": "something else happens",
         "examples": [{"input": "`-x`", "outcome": "1"}, {"input": "`-y`", "outcome": "2"}],
         "source_url": page, "quote": "This sentence is not in the page at all, anywhere."}]}), encoding="utf-8")
    from repoforge.world.update.net import Http as H

    st = PL.Settings(run_id="eh", domain="dom:command-line-parsing", targets=[], sources=["auto"],
                     experiment=True, base=1, inputs="discovery,human", human=str(human))
    PL.UpdateRun(st, mode="live", runs=tmp / "runs", store=s, http=H(P.CACHE, opener=op), model=ScriptedModel()).run()
    ext = json.loads((tmp / "runs" / "eh" / "steps" / "04-extraction.json").read_text(encoding="utf-8"))
    assert [e["name"] for e in ext["kept"]] == ["count repeated flags"]
    assert ext["kept"][0]["proposed_by"] == "person"
    assert any(d.get("dropped") == "QUOTE_NOT_FOUND" for d in ext["dropped"])


@pytest.mark.parametrize(("entered_by", "proposed", "verified"), [
    ("", "person", "code (verbatim quote) + person (entered with its source)"),  # runs recorded before C2: unchanged
    (PL.ENTERED_BY_SESSION, PL.ENTERED_BY_SESSION,
     "code (verbatim quote); entered by Claude Code session (at the owner's request)"),  # a command-line run
    ("person", "person", "code (verbatim quote); entered by person"),  # a UI session (it passes --entered-by person)
])
def test_human_capability_records_who_entered_it(world, tmp_path, entered_by, proposed, verified):
    s, tmp = world
    page = "https://raw.githubusercontent.com/acme/argkit/HEAD/docs/flags.md"
    q = "A flag given twice counts twice: -vv sets verbosity to 2."

    def op(url, headers):
        return (200, ("# Flags\n\n" + q + "\n").encode()) if url == page else opener(url, headers)

    human = tmp_path / "human.json"
    human.write_text(json.dumps({"capabilities": [
        {"library": "acme/argkit", "name": "count repeated flags", "description": "Repeating a flag counts it.",
         "given": "a counting flag", "when": "it is given twice", "then": "its value is 2",
         "examples": [{"input": "`-vv`", "outcome": "verbosity = 2"}, {"input": "`-v`", "outcome": "verbosity = 1"}],
         "source_url": page, "quote": q}]}), encoding="utf-8")
    from repoforge.world.update.net import Http as H

    st = PL.Settings(run_id="ew", domain="dom:command-line-parsing", targets=[], sources=["auto"], experiment=True,
                     base=1, inputs="discovery,human", human=str(human), entered_by=entered_by)
    PL.UpdateRun(st, mode="live", runs=tmp / "runs", store=s, http=H(P.CACHE, opener=op), model=ScriptedModel()).run()
    prov = json.loads((tmp / "runs" / "ew" / "world" / "graph" / "provenance.json").read_text(encoding="utf-8"))
    mine = [e for e in prov["capabilities"].values() if e.get("run") == "ew"]
    assert len(mine) == 1
    assert (mine[0]["proposed_by"], mine[0]["verified_by"]) == (proposed, verified)
    run = json.loads((tmp / "runs" / "ew" / "run.json").read_text(encoding="utf-8"))
    assert run.get("entered_by", "") == entered_by  # recorded, so a replay makes the same provenance


def test_experiment_command_records_the_session_unless_told_person(monkeypatch, tmp_path):
    from typer.testing import CliRunner

    from repoforge.world import cli as WC

    seen = []

    class Stop(Exception):
        pass

    def fake_run(self):
        seen.append(self.s.entered_by)
        raise Stop

    monkeypatch.setattr(PL.UpdateRun, "run", fake_run)
    human = tmp_path / "h.json"
    human.write_text('{"capabilities": []}', encoding="utf-8")
    runner = CliRunner()
    args = ["experiment", "--run-id", "x1", "--domain", "dom:command-line-parsing", "--inputs", "human",
            "--human", str(human)]
    runner.invoke(WC.world_app, args)
    runner.invoke(WC.world_app, [*args, "--entered-by", "person"])
    assert seen == [PL.ENTERED_BY_SESSION, "person"]
    bad = runner.invoke(WC.world_app, [*args, "--entered-by", "someone"])
    assert bad.exit_code == 1 and len(seen) == 2


def test_readme_profiles_put_a_candidate_in_the_closest_domain(tmp_path):
    docs = {"a1": ["option", "flag", "argument", "parse"] * 20, "a2": ["argument", "subcommand", "flag"] * 20,
            "b1": ["regex", "pattern", "match"] * 20, "b2": ["pattern", "engine", "match"] * 20}
    pr = D.Profiles(docs, {"a1": ["d:cli"], "a2": ["d:cli"], "b1": ["d:re"], "b2": ["d:re"]})
    sc = pr.scores(["flag", "argument", "option"] * 10)
    assert max(sc, key=sc.get) == "d:cli"
    tool = D.Candidate("x/grep-tool", "rust", description="search", stars=50000)
    lib = D.Candidate("x/argkit", "rust", description="argument parser", stars=10)
    texts = {"x/grep-tool": "regex pattern match engine " * 30, "x/argkit": "flag argument option subcommand " * 30}
    h = Http(tmp_path, opener=lambda u, hd: (404, b"") if u.endswith("robots.txt") else
             (200, texts[u.split("githubusercontent.com/")[1].split("/HEAD")[0]].encode()))
    D.rank(h, [tool, lib], {"argument"}, set(), top_n=5, readme_pool=5, profiles=pr, domain="d:cli")
    assert lib.kept and not tool.kept and "closer to d:re" in tool.reason


def test_github_languages_map_to_the_worlds_language_ids():
    from repoforge.world.schema import WorldGraph

    langs = {a.language for a in WorldGraph.load(P.WORLD / "graph").applications}
    assert langs <= set(D.GH_LANG), langs - set(D.GH_LANG)
    assert D.LANG_OF_GH["c++"] == "c++" and D.LANG_OF_GH["c#"] == "c#"


def test_a_stopped_live_run_resumes_with_its_saved_settings(world):
    s, tmp = world
    d = tmp / "runs" / "t1"
    d.mkdir(parents=True)
    saved = PL.Settings(run_id="t1", domain="dom:command-line-parsing", targets=[], base=1,
                        started="2026-12-09T00:00:00Z")
    (d / "run.json").write_text(json.dumps(dataclasses.asdict(saved)), encoding="utf-8")
    fresh = PL.Settings(run_id="t1", domain="dom:command-line-parsing", targets=[])
    http = Http(P.CACHE, mode="live", opener=opener)
    with pytest.raises(PL.UpdateError, match="--resume"):
        PL.UpdateRun(fresh, runs=tmp / "runs", store=s, http=http, model=ScriptedModel()).run()
    res = PL.UpdateRun(PL.Settings(**json.loads((d / "run.json").read_text(encoding="utf-8"))), runs=tmp / "runs",
                       store=s, http=http, model=ScriptedModel(), resume=True).run()
    assert res["version"] == 2
    assert json.loads((d / "run.json").read_text(encoding="utf-8"))["started"] == "2026-12-09T00:00:00Z"
    assert (d / "resumed.jsonl").is_file()
    with pytest.raises(PL.UpdateError, match="finished"):
        PL.UpdateRun(fresh, runs=tmp / "runs", store=s, http=http, model=ScriptedModel(), resume=True).run()


class FakeFrontier:
    name, model, credential = "anthropic", "claude-test", "visitor key"


def test_frontier_on_answers_alone_is_labelled_and_replays(world, monkeypatch):
    s, tmp = world
    monkeypatch.delenv("REPOFORGE_ALLOW_PAID", raising=False)
    st = PL.Settings(run_id="t1", domain="dom:command-line-parsing", targets=[], sources=["auto", "frontier"],
                     provider="anthropic")
    run = PL.UpdateRun(st, runs=tmp / "runs", store=s, http=Http(P.CACHE, opener=opener), model=ScriptedModel(),
                       frontier=FakeFrontier())
    assert run.model_on and run.frontier_note == "on: anthropic claude-test (visitor key)"
    res = run.run()
    ver = json.loads((tmp / "runs" / "t1" / "steps" / "07-version.json").read_text(encoding="utf-8"))
    cid = ver["diff"]["capabilities_added"][0]
    prov = json.loads((s.root / "graph" / "provenance.json").read_text(encoding="utf-8"))
    assert prov["capabilities"][cid]["proposed_by"] == "frontier model (anthropic claude-test)", res
    rep = _run(s, tmp, mode="replay")
    assert rep["identical"], rep["differences"]


def test_a_person_approves_a_queued_capability_through_a_review_run(world):
    from repoforge.world.update import stage1b as B

    s, tmp = world
    _run(s, tmp, review="queue")
    q = B.queue("t1", runs=tmp / "runs")
    caps = [x for x in q if x["kind"] == "capability" and x["decidable"]]
    assert caps and caps[0]["evidence"][0]["quotes"]
    with pytest.raises(PL.UpdateError):
        B.review("t1", approve=["q:nope"], store=s, runs=tmp / "runs")
    out = B.review("t1", approve=[caps[0]["id"]], session="s-anon1", store=s, runs=tmp / "runs",
                   model=ScriptedModel(), http=Http(P.CACHE, opener=opener))
    assert out["run"] == "t1-r1" and out["version"] == 3 and s.active() == 3, out
    ver = json.loads((tmp / "runs" / "t1-r1" / "steps" / "07-version.json").read_text(encoding="utf-8"))
    assert len(ver["diff"]["capabilities_added"]) == 1
    log = s.audit_log()
    assert any(e["action"] == "review" and e["target"] == caps[0]["id"] and e["session"] == "s-anon1" for e in log)
    s.revert(2, reason="undo the review")  # every action can be undone
    assert s.active() == 2


def test_absence_decisions_go_to_the_review_runs_human_input(world):
    from repoforge.world.update import stage1b as B

    s, tmp = world
    _run(s, tmp)
    f = tmp / "runs" / "t1" / "steps" / "08-refit.json"
    rec = json.loads(f.read_text(encoding="utf-8"))
    rec["absence_queue"] = [{"id": "q:aaaaaaaaaa", "kind": "absence", "target": "click", "capability": "cap:x:y",
                             "model": "full", "mechanical": "absent", "status": "pending", "run": "t1"},
                            {"id": "q:bbbbbbbbbb", "kind": "absence", "target": "click", "capability": "cap:x:z",
                             "model": "full", "mechanical": "absent", "status": "pending", "run": "t1"}]
    f.write_text(json.dumps(rec), encoding="utf-8")
    assert {q["id"] for q in B.queue("t1", runs=tmp / "runs") if q["kind"] == "absence"} == {"q:aaaaaaaaaa",
                                                                                              "q:bbbbbbbbbb"}
    B.review("t1", approve=["q:aaaaaaaaaa"], reject=["q:bbbbbbbbbb"], store=s, runs=tmp / "runs",
             model=ScriptedModel(), http=Http(P.CACHE, opener=opener))
    human = json.loads((tmp / "runs" / "t1-r1" / "human.json").read_text(encoding="utf-8"))
    assert human["absences"] == {"click": {"cap:x:y": "model", "cap:x:z": "mechanical"}}
    # V20-D31: when both sides are wrong a person states the verdict; only for absences, only a known status
    with pytest.raises(PL.UpdateError):
        B.review("t1", verdict={"q:aaaaaaaaaa": "maybe"}, store=s, runs=tmp / "runs")
    with pytest.raises(PL.UpdateError):
        B.review("t1", approve=["q:aaaaaaaaaa"], verdict={"q:aaaaaaaaaa": "full"}, store=s, runs=tmp / "runs")
    B.review("t1", verdict={"q:aaaaaaaaaa": "partial", "q:bbbbbbbbbb": "full"}, store=s, runs=tmp / "runs",
             model=ScriptedModel(), http=Http(P.CACHE, opener=opener))
    human = json.loads((tmp / "runs" / "t1-r2" / "human.json").read_text(encoding="utf-8"))
    assert human["absences"] == {"click": {"cap:x:y": "partial", "cap:x:z": "full"}}


def test_discovery_v2_terms_registry_confirmation_and_reason_kinds(tmp_path):
    assert D.search_terms("JSON parsing and serialisation") == ("json", ["json parsing serialization", "json parser",
                                                                         "json serialization"])
    assert "json-parser" in D.topic_guesses_v2("JSON parsing and serialisation")
    assert D.search_terms("command-line parsing")[1][0] == "command-line parsing"  # v1's query is still the first
    low = D.Candidate("x/tiny", "rust", confirmed_by="crates.io record")
    big = D.Candidate("x/big", "rust", confirmed_by="crates.io record")
    gone = D.Candidate("x/gone", "rust", confirmed_by="crates.io record")
    stars = {"x/tiny": 3, "x/big": 900}

    def op(u, hd):
        if u.endswith("robots.txt"):
            return 404, b""
        name = u.split("/repos/")[1]
        return (200, json.dumps({"stargazers_count": stars[name]}).encode()) if name in stars else (404, b"")
    log = []
    D.confirm_registry(Http(tmp_path, opener=op), [low, big, gone], 300, log)
    assert low.reason.startswith("fewer than 300 stars") and not big.reason and big.stars == 900
    assert gone.reason == "registry find not confirmed by a GitHub lookup"
    assert D.reason_kind("README closer to dom:x (0.2) than to this domain (0.1)") == "README closer to another domain"


def test_old_runs_keep_discovery_v1_and_new_runs_record_the_current_version(world):
    assert PL.Settings(run_id="old", domain="d").discovery_v == 1  # an old run.json has no field: v1 on replay
    s, tmp = world
    _run(s, tmp)
    assert json.loads((tmp / "runs" / "t1" / "run.json").read_text(encoding="utf-8"))["discovery_v"] == PL.DISCOVERY_V
    assert PL.DISCOVERY_V == 3


def test_a_new_domain_is_ranked_against_its_own_definition():
    """V20-D28: with no libraries a domain has no README centroid; v3 seeds one from its definition and ranks by it
    instead of dropping every candidate as "closer to another domain"."""
    docs = {f"app:{i}": D.words("command line options flags arguments parser subcommands help " * 20)
            for i in range(6)}
    docs.update({f"app:j{i}": D.words("json parse serialize objects arrays strings numbers " * 20) for i in range(6)})
    doms = {a: ["dom:cli"] if a.startswith("app:") and not a.startswith("app:j") else ["dom:json"] for a in docs}
    prof = D.Profiles(docs, doms)
    yaml_readme = D.words("yaml parser and emitter: load yaml documents, dump objects to yaml, anchors and tags " * 10)
    assert "dom:yaml" not in prof.scores(yaml_readme)
    prof.seed("dom:yaml", D.words("YAML parsing and serialisation " * 3 + "load yaml text into objects, dump yaml"))
    sc = prof.scores(yaml_readme)
    assert sc["dom:yaml"] > max(sc["dom:cli"], sc["dom:json"])
    prof.seed("dom:cli", ["other"])  # an existing centroid is never replaced
    assert prof.size["dom:cli"] == 6


def test_the_text_stop_list_is_the_full_one():
    # V20-D20 regression: a second, smaller STOP set once replaced this one and shifted every discovery score
    assert {"are", "be", "this", "from", "its"} <= D.STOP and "json" in D.words("the JSON is from this")


def test_a_persons_absence_decision_carries_forward_only_while_the_disagreement_is_unchanged():
    """V20-D32: an update after a review must not queue the same decided disagreement again."""
    from repoforge.world.update import pipeline as PL2
    from repoforge.world.update.refit import carried

    row = {"decided_by": "person (stated verdict: full)", "status": "full", "terms": ["readonly"],
           "model_status": "absent", "v1_status": "partial"}
    assert carried(row, ["readonly"], "absent", "partial") == ("full", "person (stated verdict: full)")
    assert carried(row, ["readonly"], "full", "partial") is None  # the model changed its verdict
    assert carried(row, ["readonly"], "absent", "absent") is None  # the mechanical check changed
    assert carried(row, ["readonly", "frozen"], "absent", "partial") is None  # the capability's terms changed
    assert carried({**row, "decided_by": None}, ["readonly"], "absent", "partial") is None  # nobody decided it
    assert carried(None, ["readonly"], "absent", "partial") is None
    assert PL2.Settings.__dataclass_fields__["refit_v"].default == 1 and PL2.REFIT_V == 2  # old runs replay as v1


@pytest.mark.parametrize(("entered_by", "proposed", "reason"), [
    ("", "person", "named by a person"),  # runs recorded before C3: unchanged
    (PL.ENTERED_BY_SESSION, PL.ENTERED_BY_SESSION, f"named by {PL.ENTERED_BY_SESSION}"),  # a command-line run
    ("person", "person", "named by a person"),  # the page passes --entered-by person
])
def test_a_named_peer_records_who_named_it(world, entered_by, proposed, reason):
    s, tmp = world
    repo = {"full_name": "acme/argkit", "language": "Python", "description": "command line argument parsing options",
            "topics": [], "stargazers_count": 10, "pushed_at": "2026-11-01T00:00:00Z", "fork": False, "archived": False}

    def op(url, headers):
        return (200, json.dumps(repo).encode()) if url.endswith("api.github.com/repos/acme/argkit") else opener(url, headers)

    from repoforge.world.update.net import Http as H

    st = PL.Settings(run_id="np", domain="dom:command-line-parsing", targets=[], sources=[], experiment=True, base=1,
                     inputs="peers", peers=["acme/argkit"], entered_by=entered_by)
    PL.UpdateRun(st, mode="live", runs=tmp / "runs", store=s, http=H(P.CACHE, opener=op), model=ScriptedModel()).run()
    disc = json.loads((tmp / "runs" / "np" / "steps" / "02-discovery.json").read_text(encoding="utf-8"))
    row = next(c for c in disc["candidates"] if c["full_name"] == "acme/argkit")
    assert row["kept"] and row["reason"] == reason and row["proposed_by"] == "person"  # the marker stays
    assert row.get("entered_by", "") == entered_by  # absent in old runs: their rows replay byte for byte
    prov = json.loads((tmp / "runs" / "np" / "world" / "graph" / "provenance.json").read_text(encoding="utf-8"))
    mine = [e for e in prov["applications"].values() if e.get("run") == "np"]
    assert [e["proposed_by"] for e in mine] == [proposed]
    assert mine[0]["found_by"] == [proposed]


def test_update_command_records_the_session_unless_told_person(monkeypatch):
    from typer.testing import CliRunner

    from repoforge.world import cli as WC

    seen = []

    class Stop(Exception):
        pass

    def fake_run(self):
        seen.append(self.s.entered_by)
        raise Stop

    monkeypatch.setattr(PL.UpdateRun, "run", fake_run)
    runner = CliRunner()
    args = ["update", "--run-id", "u1", "--domain", "dom:command-line-parsing", "--peers", "acme/argkit"]
    runner.invoke(WC.world_app, args)
    runner.invoke(WC.world_app, [*args, "--entered-by", "person"])
    assert seen == [PL.ENTERED_BY_SESSION, "person"]
    assert runner.invoke(WC.world_app, [*args, "--entered-by", "someone"]).exit_code == 1 and len(seen) == 2


def test_review_command_records_the_session_unless_told_person(monkeypatch):
    from typer.testing import CliRunner

    from repoforge.world import cli as WC
    from repoforge.world.update import stage1b

    seen = []
    monkeypatch.setattr(stage1b, "review", lambda run, **kw: seen.append(kw["by"]) or {"ok": True})
    runner = CliRunner()
    runner.invoke(WC.world_app, ["review", "--run", "r1", "--approve", "q:0123456789"])
    runner.invoke(WC.world_app, ["review", "--run", "r1", "--approve", "q:0123456789", "--by", "person"])
    assert seen == [PL.ENTERED_BY_SESSION, ""]  # "": recorded as "a person", as the page's reviews always were
    assert runner.invoke(WC.world_app, ["review", "--run", "r1", "--by", "someone"]).exit_code == 1 and len(seen) == 2
