"""Extras (research track): instance slot refilling, the per-rule score and the pairs export."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from repoforge.instance import slots as S
from repoforge.ir import load_feature, policy
from repoforge.pairs import export as X
from repoforge.pairs import score as P

ROOT = Path(__file__).resolve().parents[2]


def parent(task: str) -> dict:
    return yaml.safe_load((ROOT / "contracts" / "research-ir" / task / "spec.ir.yaml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("task", ["max-uses", "envvar-first"])
@pytest.mark.parametrize("seed", [101, 202])
def test_refill_keeps_structure_changes_slots_and_is_deterministic(task, seed, tmp_path):
    texts = [S.shipped_corpus(ROOT)]
    a = S.refill(parent(task), seed, texts, f"{task}-i{seed}")
    b = S.refill(parent(task), seed, texts, f"{task}-i{seed}")
    assert a.spec == b.spec and a.changes
    assert S.structure_hash(a.spec) == S.structure_hash(parent(task))
    assert not [n for n in a.new_names if S.names_in_use(n, texts)]
    (tmp_path / "s.ir.yaml").write_text(yaml.safe_dump(a.spec, sort_keys=False), encoding="utf-8")
    feature = load_feature(tmp_path / "s.ir.yaml")
    assert not policy.secret_echo(feature)


def test_structure_hash_sees_a_changed_rule():
    spec = parent("max-uses")
    changed = parent("max-uses")
    next(o for o in changed["ops"] if o["id"] == "tag_uses")["inclusive"] = False
    assert S.structure_hash(spec) != S.structure_hash(changed)


def test_score_recomputes_every_recorded_reward():
    """The score card's reward equals Harbor's recorded reward for every shipped wrong solution of the v1.6 runs."""
    checked = 0
    for tid, it in P.items().items():
        _, runs = P.validation(it)
        for w in P.wrong_patches(it):
            run = runs[w["id"]]
            results = P.all_results(it, run, P.expected_tests(it))
            got = P.profile(tid, results, run["reward"]["regression_failed"])
            assert got["official_reward"] == pytest.approx(run["reward"]["reward"], abs=1e-6), (tid, w["id"])
            checked += 1
    assert checked == 60


def test_pairs_have_no_hits_and_no_trajectories(tmp_path):
    summary = X.export(tmp_path)
    assert (summary["task_pairs"], summary["agent_pairs"], summary["dropped"]) == (60, 30, [])
    for line in (tmp_path / "agent_pairs.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        assert not {"trajectory", "log", "messages"} & set(record)
        assert record["label"] == ("alternative_correct" if record["official_reward"] == 1 else "rejected")


def test_hit_in_a_record_is_dropped():
    record = {"patch": "+ see https://example.invalid/x and /home/" + "someone/a"}
    assert {"url", "personal_path"} <= set(X.hits(record, X._scanner()))


def test_instance_refuses_without_the_pinned_checkout(tmp_path, monkeypatch):
    from repoforge.instance import run

    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "PIN", tmp_path / "workspace" / "absent-pin")
    with pytest.raises(ValueError, match="must be a checkout"):
        run.require_pin()

