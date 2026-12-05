"""Stage 3 of the package runner: the node-by-node spec interpreter view agrees with the spec interpreter."""

from pathlib import Path

import pytest

from repoforge.ir.interpreter import Interpreter, Unsupported
from repoforge.ui import interp_api as I
from repoforge.ui import package_api, runner

SPEC_ROWS = [r for r in package_api.manifest_rows() if r.get("spec_sha256")]
IDS = [r["id"] for r in SPEC_ROWS]


def test_fourteen_spec_based_tasks():
    assert len(SPEC_ROWS) == 14


@pytest.mark.parametrize("mid", IDS)
def test_final_answer_equals_the_interpreters_on_every_case(mid):
    m = I.model(mid)
    n = 0
    for it in m.items:
        feat = m.plain if it.kind == "guard" else m.feature
        j, sig, _ = I.answer(feat, it)
        got = I.evaluate({"id": mid, "case": it.key}, {})
        assert got["outcome"] == j, (mid, it.key)
        if it.inv is not None:
            tr, out = I.run_traced(feat, it.inv)
            assert I._sig(out) == I._sig(Interpreter(feat).run(it.inv)), (mid, it.key)  # the tracer changes nothing
            assert any(e["event"] in ("param-done", "fail") for e in tr.ev)
            # a failing run names exactly one failed node, and it is the interpreter's failing op
            failed = [x for x in got["nodes"] if x["status"] == "failed"]
            if out.error is not None and out.error.op_id != "<library>":
                assert [x["id"] for x in failed] == [out.error.op_id], (mid, it.key)
            else:
                assert not failed
        n += 1
    assert n == len(m.items) > 50


@pytest.mark.parametrize("mid", IDS)
def test_every_feature_test_is_beside_exactly_one_case(mid):
    s = I.interp({"id": mid}, {})
    names = [t["name"] for c in s["cases"] for t in c["tests"]]
    feats = package_api.load_tests(package_api.package_dir(package_api.resolve(mid)))["feature_tests"]
    assert sorted(names) == sorted(feats)
    for c in s["cases"]:
        for t in c["tests"]:
            assert t["lines"] and t["lines"][0] <= t["lines"][1], (mid, t["name"])
            assert t["nop"] in ("failed", "passed") and t["oracle"] == "passed", (mid, t["name"], t["nop"], t["oracle"])


@pytest.mark.parametrize("mid", IDS)
def test_mutant_catches_agree_with_harbors_saved_wrong_runs(mid):
    s = I.interp({"id": mid}, {})
    row = package_api.resolve(mid)
    assert len(s["mutants"]) == len(package_api.wrong_solutions(row))
    for mu in s["mutants"]:
        h = mu["harbor"]
        assert h["available"]
        assert h["missing"] == [], (mid, mu["id"])  # every test the spec predicts to catch it did fail in Harbor
        if mid == "option-example" and mu["id"].startswith(("m1-flip", "m2-flip")):
            assert h["extra_count"] > 0  # the one known gap, reported by the Lean crosscheck too
        else:
            assert h["extra_count"] == 0, (mid, mu["id"])


def test_lean_status_per_case():
    for mid in IDS:
        s = I.interp({"id": mid}, {})
        unc = [c for c in s["cases"] if c["tests"] and not any(t["lean"] for t in c["tests"])]
        if s["lean"]["status"] == "certified":
            assert all(c["kind"] == "declaration" for c in unc), mid
    s = I.interp({"id": "default-context"}, {})
    assert s["lean"]["status"] == "partial"
    assert sum(1 for c in s["cases"] if not any(t["lean"] for t in c["tests"])) > 0


def test_typed_input_is_limited_and_only_data():
    tid = "click-max-uses"
    with pytest.raises(ValueError):
        I.evaluate({"id": tid, "argv": "x" * 301}, {})
    with pytest.raises(ValueError):
        I.evaluate({"id": tid, "config": "not json"}, {})
    with pytest.raises(ValueError):
        I.evaluate({"id": tid, "config": '{"a": {"b": 1}}'}, {})
    with pytest.raises(ValueError):
        I.evaluate({"id": tid, "argv": " ".join(["a"] * 21)}, {})
    r = I.evaluate({"id": tid, "argv": "--nope 1"}, {})
    assert r["unsupported"] and r["outcome"] is None
    r = I.evaluate({"id": tid, "argv": "--tag a --tag b"}, {})
    assert r["typed"] is True and r["outcome"]["kind"] in ("ok", "error")
    src = Path(I.__file__).read_text(encoding="utf-8")
    for banned in ("import click", "subprocess", "exec(", "eval(", "os.system"):
        assert banned not in src.replace("ast.literal_eval", ""), banned


def test_typed_input_of_the_path_task_walks_the_nodes():
    r = I.evaluate({"id": "click-trim-value-min-size-value-regex", "argv": "--token '  ab '"}, {})
    by = {n["id"]: n for n in r["nodes"]}
    assert by["token_strip"]["input"] == "'  ab '" and by["token_strip"]["output"] == "'ab'"
    assert by["token_length_min"]["status"] == "failed"
    assert by["token_pattern"]["status"] == "not-reached"
    assert r["outcome"]["message"] == "got 2 characters or items, but at least 3 are required."
    ok = I.evaluate({"id": "click-trim-value-min-size-value-regex", "argv": "--token ' abc '"}, {})
    assert ok["outcome"]["kind"] == "ok" and "token='abc'" in ok["outcome"]["text"]
    miss = next(m for m in ok["mutants"] if m["id"].startswith("m3-drop-validate"))
    assert miss["differs"] is False
    assert next(m for m in r["mutants"] if m["id"].startswith("m3-drop-validate"))["differs"] is True


def test_the_replay_and_the_interpreter_share_the_test_names():
    v = runner.replay({"id": "trim-value-min-size-value-regex", "kind": "oracle"})
    names = {r[0] for r in v["tests"]["rows"] if r[1] in ("feature", "guard")}
    s = I.interp({"id": "trim-value-min-size-value-regex"}, {})
    assert {t["name"] for c in s["cases"] for t in c["tests"]} == names
