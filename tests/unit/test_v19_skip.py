"""v1.9 (V19-D4): committed factory tasks are in every run's skip list."""

from repoforge.intent import setb, skip
from repoforge.irloop import common as K


def test_committed_set_b_and_factory_run_tasks_are_skipped():
    taken = setb.previous_tasks("v19-test", "click")
    pids = {t["pid"] for t in taken}
    assert {f"set-b/{d.parent.name}" for d in skip.SET_B.glob("*/provenance.json")} <= pids
    assert any(p.startswith("factory-run/") for p in pids)
    rule_sets = {frozenset(t["rules"]) for t in taken}
    # the two tasks the unfixed smoke run re-created
    assert frozenset({"lower", "one-of", "pattern"}) in rule_sets
    assert frozenset({"pattern", "split-env"}) in rule_sets
    for t in taken:
        assert (K.ROOT / t["spec"]).is_file() and t["functions"] and t["lines"]


def test_committed_type_names_are_not_new():
    words = skip.committed_words()
    assert "LowercasedLettersColorName" in words and "LettersEnvListText" in words
