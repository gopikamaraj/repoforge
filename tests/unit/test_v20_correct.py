"""V20-D33: a recorded, code-only correction of the world (provenance labels, wrong discovery finds)."""

import json
from pathlib import Path

import pytest

from repoforge.world import paths as P
from repoforge.world.update.correct import AGENT, CorrectionError, _materialise, apply
from repoforge.world.versions import Store

SPEC = Path(__file__).resolve().parents[2] / "docs" / "v20" / "evidence" / "correction-C1.json"


@pytest.fixture
def v14(tmp_path):
    st = Store(P.WORLD)
    if 14 not in st.numbers():
        pytest.skip("world version 14 is not in this checkout")
    _materialise(st, 14, tmp_path / "w")
    return tmp_path / "w"


def test_c1_relabels_every_person_entry_and_removes_the_wrong_finds(v14):
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    rep = apply(v14, spec)
    prov = json.loads((v14 / "graph" / "provenance.json").read_text(encoding="utf-8"))
    text = json.dumps({k: prov[k] for k in ("applications", "capabilities")})
    assert '"person' not in text  # no entry still claims a person
    assert all(prov["applications"][a]["proposed_by"] == AGENT for a in rep["relabel_applications"])
    assert len(rep["approved_in_review"]) == 18
    assert all(prov["capabilities"][c]["decided_by"].startswith(AGENT) for c in rep["approved_in_review"]
               if c in prov["capabilities"])
    for f in (v14 / "fits").glob("*.json"):
        assert not any(str(r.get("decided_by", "")).startswith("person") for r in json.loads(f.read_text())["map"])
    apps = {a["id"] for a in json.loads((v14 / "graph" / "applications.json").read_text(encoding="utf-8"))}
    gone = {r["id"] for r in spec["remove_applications"]}
    assert not apps & gone and {r["id"] for r in prov["removed"]} >= gone
    assert all(r["reason"] for r in prov["removed"])
    with pytest.raises(CorrectionError):  # a correction applies once: nothing is "person" any more
        apply(v14, spec)


def test_a_removal_that_would_change_a_fit_is_refused(v14):
    spec = {"id": "Cx", "label": AGENT, "remove_applications": [{"id": "app:python:click", "reason": "test"}]}
    with pytest.raises(CorrectionError, match="re-fit"):
        apply(v14, spec)


def test_c2_rewords_the_verified_by_c1_left_and_only_when_it_is_what_it_expects(v14):
    apply(v14, json.loads(SPEC.read_text(encoding="utf-8")))  # version 15 = C1 on 14
    c2 = json.loads(SPEC.with_name("correction-C2.json").read_text(encoding="utf-8"))
    rep = apply(v14, c2)
    prov = json.loads((v14 / "graph" / "provenance.json").read_text(encoding="utf-8"))
    ids = [r["id"] for r in c2["set_verified_by"]]
    assert rep["set_verified_by"] == ids
    for i in ids:
        assert prov["capabilities"][i]["verified_by"] == ("code (verbatim quote); entered by Claude Code session "
                                                          "(at the owner's request)")
        assert prov["capabilities"][i]["correction"] == "C2"
    # the substring check C1's test missed: no capability provenance mentions a person any more
    assert "person" not in json.dumps(prov["capabilities"])
    with pytest.raises(CorrectionError, match="verified_by is not"):  # applies once
        apply(v14, c2)
