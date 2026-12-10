"""C3: the audit log is never edited; the Versions page renders the session's review decisions with its name, and every
command the page starts says a person acted, while a command-line run names the session."""

from __future__ import annotations

import json

from repoforge.ui import world_api as W
from repoforge.world import audit_view as AV
from repoforge.world import paths as P
from repoforge.world.versions import Store

SPEC = json.loads((P.ROOT / "docs/v20/evidence/correction-C3.json").read_text(encoding="utf-8"))
RUNS = set(SPEC["audit"]["select"]["runs"])


def test_c3_selects_exactly_the_233_review_lines_of_the_session():
    log = Store(P.WORLD).audit_log()
    sel = AV.selected(log, SPEC)
    assert len(sel) == SPEC["audit"]["expected_entries"] == 233
    assert {e["run"] for e in sel} == RUNS and {e["session"] for e in sel} == {"cli"}
    # nothing else says it (the line recording C3 explains what was wrong, so it names the old wording)
    assert not [e for e in log if "by a person" in str(e.get("reason")) and e not in sel and e["action"] != "correction"]


def test_rendering_corrects_the_wording_and_never_edits_a_line():
    log = Store(P.WORLD).audit_log()
    before = json.dumps(log, sort_keys=True)
    shown = AV.render(log)
    assert json.dumps(log, sort_keys=True) == before  # the entries themselves are untouched
    mine = [e for e in shown if e.get("run") in RUNS and e.get("action") == "review"]
    assert mine and all("person" not in e["reason"] for e in mine)
    assert all(e["corrected"] == "C3" and "by a person" in e["original_reason"] for e in mine)
    assert all("Claude Code session (at the owner's request)" in e["reason"] for e in mine)
    others = [e for e in shown if not e.get("corrected")]
    assert all("original_reason" not in e for e in others)


def test_the_correction_is_recorded_by_one_appended_audit_line():
    log = Store(P.WORLD).audit_log()
    rec = [e for e in log if e.get("action") == "correction" and e.get("correction") == "C3"]
    assert len(rec) == 1 and rec[0]["entries"] == 233 and rec[0]["target"] == "audit log"


def test_the_versions_page_shows_no_person_on_those_runs():
    v = W.versions({})
    rows = [e for e in v["audit"] if e.get("run") in RUNS and e.get("action") == "review"]
    assert rows and not [e for e in rows if "person" in e["reason"]]
    js = (P.ROOT / "src/repoforge/ui/static/world.js").read_text(encoding="utf-8")
    assert '"data-corrected": e.corrected' in js


def test_the_page_says_a_person_acted_in_every_job_it_starts(monkeypatch):
    seen = []
    monkeypatch.setattr(W, "_start", lambda kind, cmd, *a, **k: seen.append((kind, cmd)) or {"job": kind})
    monkeypatch.setattr(W, "rate_check", lambda *a, **k: None)
    sid = {"_session": "s-acceptance1"}
    W.update_start({**sid, "domain": "dom:command-line-parsing", "peers": "acme/argkit", "discovery": False,
                    "model_source": "code"})
    W.experiment_start({**sid, "domain": "dom:command-line-parsing", "inputs": ["peers"], "peers": "acme/argkit"})
    for kind, cmd in seen:
        assert cmd[cmd.index("--entered-by") + 1] == "person", kind
    q = "q:" + "0" * 10
    monkeypatch.setattr(W, "_run_id", lambda r: "some-run")
    W.review_post({**sid, "run": "some-run", "approve": [q]})
    kind, cmd = seen[-1]
    assert kind == "review" and cmd[cmd.index("--by") + 1] == "person"
