"""The product pages' data layer: content files, metric placeholders, submission counters, the export's secret scan,
path safety, and the routes. Offline: reads committed files only (other branches through git when present)."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

import pytest

from repoforge.ui import content, export, metrics, product_api, sources

ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- content

def test_yaml_subset_matches_pyyaml_on_every_content_file():
    yaml = pytest.importorskip("yaml")
    for name in ("glossary.yaml", "submission.yaml", "tour.yaml"):
        text = (content.CONTENT / name).read_text(encoding="utf-8")
        assert content.parse_yaml(text) == yaml.safe_load(text), name


def test_yaml_subset_handles_blocks_lists_and_inline_maps():
    doc = "a: 1\nb: >\n  folded\n  text\nc:\n  - x: [1, two]\n    y: {k: v, n: [3]}\n  - plain\nd: \"q: uoted\"\n"
    assert content.parse_yaml(doc) == {"a": 1, "b": "folded text\n", "c": [{"x": [1, "two"], "y": {"k": "v", "n": [3]}},
                                                                         "plain"], "d": "q: uoted"}


def test_every_content_file_is_a_draft_and_loads():
    c = content.load_all()
    assert c["factory"]["meta"]["status"] == "draft" and c["research"]["meta"]["status"] == "draft"
    for f in ("glossary", "submission", "tour"):
        assert c[f]["status"] == "draft"
    assert {s["id"] for s in c["factory"]["sections"]} >= {"problem", "idea", "opportunity", "process", "architecture"}
    assert 10 <= len(c["tour"]["stops"]) <= 12
    assert all(t["term"] and t["short"] for t in c["glossary"]["terms"])


def test_no_numbers_typed_into_narrative_claims():
    """Evidence numbers come from {{metric:...}} placeholders: no "N/M" or percentages in the Markdown content."""
    for name in ("factory.md", "research.md"):
        text = (content.CONTENT / name).read_text(encoding="utf-8")
        prose = re.sub(r"\{\{metric:[^}]+\}\}|<!--.*?-->|`[^`]*`", "", text, flags=re.S)
        assert not re.search(r"\b\d+\s*/\s*\d+\b|\b\d+(\.\d+)?\s*%", prose), name


# ---------------------------------------------------------------- metrics

def test_every_placeholder_in_content_has_a_metric():
    missing = content.metric_ids() - set(metrics.REGISTRY)
    assert not missing, missing


def test_metrics_carry_source_and_how_and_resolve_in_text():
    ms = metrics.compute()
    for mid, m in ms.items():
        assert "how" in m and m["how"], mid
        if m["value"] is not None:
            assert m["display"] and m["source"], mid
    # the committed evidence on this branch is always there
    assert ms["calibration.oracle"]["display"] == "172/172"
    assert ms["replay.phase4"]["display"] == "21/21"
    text = product_api._resolve("x {{metric:calibration.oracle}} y {{metric:no.such}}", ms)  # noqa: SLF001
    assert text == "x 172/172 y not measured yet"


def test_unknown_metric_is_not_measured_yet():
    out = metrics.compute(["no.such.metric"])
    assert out["no.such.metric"]["value"] is None


# ---------------------------------------------------------------- submission counters

def test_submission_counters_match_the_resolved_text_and_limits():
    s = product_api.submission({}, {})
    by = {f["id"]: f for f in s["fields"]}
    for f in s["fields"]:
        assert f["chars"] == len(f["resolved"])
        assert f["over"] == (f["chars"] > int(f["limit"]))
        assert "{{metric:" not in f["resolved"]
    assert by["brief"]["limit"] == 1024 and not by["brief"]["over"]
    assert by["stack"]["limit"] == 1024 and not by["stack"]["over"]


def test_deliverable_checks_read_the_repository():
    s = product_api.submission({}, {})
    d = {x["id"]: x for x in s["deliverables"]}
    assert d["source"]["ok"] and d["disclosure"]["ok"]
    # the video and deck links are the owner's (content/submission.yaml); set, they are http(s) URLs
    assert d["explanation"]["ok"] is True
    assert all(s["links"][k].startswith("https://") for k in ("repository", "video", "deck", "release"))
    by = {f["id"]: f for f in s["fields"]}
    assert by["video"]["resolved"] == s["links"]["video"] and by["deck"]["resolved"] == s["links"]["deck"]


def test_submission_links_render_as_links():
    js = (ROOT / "src/repoforge/ui/static/factory.js").read_text(encoding="utf-8")
    body = js[js.index("// ---------- submission"):js.index("// ---------- limitations")]
    assert 'rel: "noopener noreferrer"' in body and "isUrl(f.resolved)" in body and "extLink(s.links[x.link]" in body


# ---------------------------------------------------------------- export: key encoding and secret scan

def test_api_key_matches_urlsearchparams():
    # what the browser's URLSearchParams produces for the same query, sorted by key
    assert export.api_key("p/file", {"src": "research/phase5:docs/a b.md"}) == "p/file?src=research%2Fphase5%3Adocs%2Fa+b.md"
    assert export.api_key("p/doc", {"section": "^Next phase", "src": "x~y*z"}) == "p/doc?section=%5ENext+phase&src=x%7Ey*z"
    assert export.api_key("p/tasks", {}) == "p/tasks?"


@pytest.mark.parametrize("planted", [
    "Authorization: Bearer abcdefghijklmnop123",
    "GEMINI_API_KEY=AIza" + "x" * 35,
    "ANTHROPIC_API_KEY=sk-ant-" + "a1" * 12,
    "https://abc-def.trycloudflare.com/v1",
    "client_secret = 'k9s8d7f6g5h4'",
])
def test_scan_finds_planted_secrets(planted):
    assert export.scan("text before\n" + planted + "\nafter")


def test_scan_ignores_code_and_counters():
    code = 'headers = {"x-goog-api-key": self.key}\nTOKEN_SLOT = "<!--RF-TOKEN-->"\n"tokens_in": 9395\npassword=None\n'
    assert export.scan_code(code) == 0
    assert export.scan_data({"a": "password=None\nE   next line", "b": ["tokens_in: 120"]}) == []


def test_export_fails_and_writes_nothing_on_a_planted_secret(tmp_path, monkeypatch):
    monkeypatch.setattr(export, "collect", lambda include_secrets_check=True: {
        "p/content?": {"x": "ANTHROPIC_API_KEY=sk-ant-" + "b2" * 12}, "__meta__": {"files": 0}})
    out = tmp_path / "site"
    with pytest.raises(export.ExportError, match="secret scan failed"):
        export.export(out)
    assert not out.exists()


def test_export_replaces_home_paths():
    assert export._home_paths({"p": "C:\\Users\\someone\\repo\\x.txt", "q": ["C:/Users/a b"]}) == {  # noqa: SLF001
        "p": "~/repo/x.txt", "q": ["~ b"]}


# ---------------------------------------------------------------- path safety

@pytest.mark.parametrize("bad", [".env", "sub/.env", ".env.local", "../x", "/etc/passwd", "C:/x", ".git/config",
                                 "workspace/click/x.py", "repoforge-data/x", "a/../../b", ""])
def test_sources_refuse_unsafe_paths(bad):
    with pytest.raises(ValueError):
        sources.split(bad)


def test_sources_allow_example_env_and_branch_refs():
    assert sources.split(".env.example") == (None, ".env.example")
    assert sources.split("research/phase5:PITCH_NUMBERS.md") == ("research/phase5", "PITCH_NUMBERS.md")
    with pytest.raises(ValueError):
        sources.split("bad ref:PITCH_NUMBERS.md")


def test_file_route_never_serves_env(tmp_path):
    with pytest.raises(ValueError):
        product_api.file({"src": ".env"}, {})


# ---------------------------------------------------------------- kill matrix rule tags

def test_parametrised_tests_carry_their_functions_rule_tags():
    from repoforge.ui import factory_data

    src = "@rule('*', 'differential', 'diff')\n@pytest.mark.parametrize('row', range(3))\ndef test_diff(row):\n    pass\n"
    tags = factory_data.rule_tags(src)
    assert factory_data.tags_for(tags, "test_diff[2]") == [{"op": "*", "kind": "differential", "case": "diff"}]
    assert factory_data.tags_for(tags, "test_other") == []


# ---------------------------------------------------------------- the shipped scripts parse

def test_static_scripts_parse():
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    for f in sorted((ROOT / "src" / "repoforge" / "ui" / "static").glob("*.js")):
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True, check=False)
        assert r.returncode == 0, f"{f.name}: {r.stderr[:300]}"


# ---------------------------------------------------------------- the routes through the server

@pytest.fixture()
def server(tmp_path):
    from tests.unit._uiserver import running

    with running(tmp_path / "traces", rebuild=True, sessions_dir=tmp_path / "sessions",
                 data_dir=tmp_path / "data") as srv:
        yield f"http://127.0.0.1:{srv.server_address[1]}"


def _get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def test_product_routes_on_a_fresh_trace_folder(server):
    assert _get(server + "/api/p/tasks")["tasks"]
    assert _get(server + "/api/p/journey")["phases"][0]["targets"]
    v = _get(server + "/api/p/validation")
    assert v["n"] >= 1 and v["wrong_total"] >= v["killed"]
    t = _get(server + "/api/p/task?id=click-max-uses")
    assert t["kill_matrix"]["columns"] and t["cases"]["rows"]
    from tests.unit._uiserver import status

    assert status(urllib.request.Request(server + "/api/p/file?src=.env")) == 400


def test_recorded_run_has_a_state_for_every_step_of_its_flow_including_lean():
    opts = product_api.run_options({"static": "1"}, {})
    assert "certify" in [s["id"] for s in opts["flows"]["spec_compiled"]]
    for spec in opts["specs"]:
        r = product_api.recorded({"id": spec["id"]}, {})
        assert r["flow"] == spec["flow"], spec["id"]
        ids = [s["id"] for s in opts["flows"][spec["flow"]]]
        steps = {s["id"]: s["status"] for s in r["steps"]}
        assert set(ids) <= set(steps), (spec["id"], set(ids) - set(steps))
        assert "fail" not in steps.values(), (spec["id"], steps)   # every listed task was accepted
    lean = {s["id"]: s for s in product_api.recorded({"id": "click-max-uses"}, {})["steps"]}["certify"]
    assert lean["status"] == "pass" and lean["output"]["status"] == "certified"
    assert lean["output"]["source"] == product_api.LEAN_SUMMARY


def test_run_it_groups_tasks_by_who_made_them_factory_first():
    opts = product_api.run_options({"static": "1"}, {})
    order = [g["id"] for g in opts["groups"]]
    assert order == ["made", "factory", "local", "cloud", "claude"]  # v1.9 Stage 8: the page's own tasks first
    assert [g["label"] for g in opts["groups"]][1:] == ["Factory (code)", "Local model", "Cloud model", "Claude Code session"]
    seen = [s["group"] for s in opts["specs"]]
    assert seen == sorted(seen, key=order.index)
    count = {g: seen.count(g) for g in order}
    assert count == {"made": 0, "factory": 7, "local": 10, "cloud": 3, "claude": 11}  # static: no page-made tasks
    by = {s["id"]: s for s in opts["specs"]}
    assert by["click-format-test-result"]["flow"] == "drafting" and by["click-format-help-list"]["flow"] == "localflow"
    assert by["colorname"]["flow"] == "setb" and not by["colorname"]["counted"]
    assert all(s["runnable"] == (s["flow"] == "spec_compiled") for s in opts["specs"])
    # each spec-compiled task points at its own set's spec (specgen specs live in contracts/click/specgen)
    assert by["click-trim-whitespace"]["spec"] == "contracts/click/specgen/trim-whitespace/spec.ir.yaml"
    assert all(s["cli"] for s in opts["specs"])


def test_recorded_drafting_flows_read_the_attempt_records():
    cloud = {s["id"]: s for s in product_api.recorded({"id": "click-format-test-result"}, {})["steps"]}
    assert cloud["spec"]["output"]["backends"] == ["gemini"] and cloud["spec"]["output"]["calls"] >= 1
    assert cloud["brief"]["output"]["who"] == "code" and cloud["weak-tests"]["status"] == "skip"
    assert cloud["adversary"]["output"]["wrong_caught"] == cloud["adversary"]["output"]["wrong_drafted"]
    local = {s["id"]: s for s in product_api.recorded({"id": "click-format-help-list"}, {})["steps"]}
    tried = local["idea"]["output"]["ideas_tried"]
    assert [x["name"] for x in tried][-1] == "format-help-list" and len(tried) == 3
    assert local["next-idea"]["status"] == "pass" and "gemma4:26b" in local["B"]["output"]["models"]
    setb = {s["id"]: s for s in product_api.recorded({"id": "colorname"}, {})["steps"]}
    assert setb["gap"]["output"]["who"] == "model (gemma4:31b)" and setb["spec"]["output"]["who"] == "code"
    assert product_api.recorded({"id": "colorname"}, {})["harbor"]["verdict"] == "ACCEPTED"


def test_judging_page_spreads_its_cards():
    js = (ROOT / "src/repoforge/ui/static/factory.js").read_text(encoding="utf-8")
    body = js[js.index("async function viewFactoryJudging"):js.index("// ---------- submission")]
    assert "...j.criteria.map(" in body  # DOM append() stringifies an array: "[object HTMLDivElement]"


def test_build_twice_figure_comes_from_the_validation_summary():
    m = metrics.compute()["release.identical"]
    summary = (ROOT / "evidence" / "VALIDATION_SUMMARY.md").read_text(encoding="utf-8")
    n = re.search(r"(\d+) of (\d+) built twice identically", summary)
    assert n and n.group(1) == n.group(2) == "21"
    assert m["display"] == "21 of 21" and m["value"] == {"num": 21, "den": 21, "ratio": 1.0}
    assert m["source"] == "evidence/VALIDATION_SUMMARY.md" and "build-twice-release.json" in m["how"]


def test_process_flow_who_comes_from_each_tasks_provenance_never_human():
    from repoforge.ui import factory_data

    f = factory_data.flow()
    by = {t["id"]: t for t in f["tasks"]}
    assert {t["set"] for t in f["tasks"]} == {"A", "B"}
    assert sum(t["set"] == "B" for t in f["tasks"]) == 13 and sum(t["counted"] for t in f["tasks"]) == 18
    # set A: written by Claude Code in a session (DISCLOSURE.md)
    assert (by["click-max-uses"]["plan"], by["click-max-uses"]["idea"], by["click-max-uses"]["spec"]) == ("Claude Code (dev)",) * 3
    # set A, but the record says a model chose or drafted it: the label follows the record
    assert by["click-trim-whitespace"]["idea"] == "model (gemma4:26b)"
    assert by["click-format-test-result"]["spec"] == "model (Gemini)"
    # set B: the chooser recorded for each decision; the spec is always code
    models = json.loads((ROOT / "examples/factory-set/set.json").read_text(encoding="utf-8"))
    for m in models:
        t = by[m["id"]]
        want = "model" if m["chooser"] == "model" else "code"
        assert t["plan"].startswith(want) and t["idea"].startswith(want), m["id"]
        assert t["spec"] == "code", m["id"]
    for t in f["tasks"]:
        for k in ("plan", "idea", "spec"):
            assert "human" not in t[k].lower(), (t["id"], k)


def test_process_flow_page_is_data_driven():
    js = (ROOT / "src/repoforge/ui/static/factory.js").read_text(encoding="utf-8")
    body = js[js.index("function processDiagram"):js.index("function architectureDiagram")]
    assert '"draft"' not in body and "class: \"draft\"" not in body
    assert 'api("p/flow"' in js and "p/flow" in product_api.GET_ROUTES
    md = (ROOT / "src/repoforge/ui/content/factory.md").read_text(encoding="utf-8")
    for step in ("Plan", "Idea", "Spec (IR)"):
        assert f"- **{step}** (per task)" in md
