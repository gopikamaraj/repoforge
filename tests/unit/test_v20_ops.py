"""v2.0 Stage 1c: the catalogue port, the safety lints, the typed Lean bridge and (with Docker) the full check chain
on a hand-written plug-in."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from repoforge import catalogue as C
from repoforge.catalogue import draft as DR
from repoforge.catalogue import sandbox as SB

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v20ops" / "clamp"


def test_catalogue_version_1_is_byte_identical_to_the_in_tree_operations():
    r = C.check_port()
    assert r["ok"] and not r["core_changed"], r
    assert {o["op"] for o in C.manifest(1)["ops"]} == set(C.PORTED)


def test_python_lint_blocks_io_eval_reflection_and_imports():
    bad = "import os\nfrom subprocess import run\nx = eval('1')\ny = open('f')\nz = ().__class__\n"
    errs = SB.lint_python("semantics.py", bad)
    assert len(errs) >= 5
    assert SB.lint_python("semantics.py", "import math\ndef evaluate(a, v):\n    return math.floor(v)\n") == []


def test_lean_lint_blocks_io_imports_sorry_and_needs_run():
    assert any("import" in e for e in SB.lint_lean("import Lean\ndef run (a : Args) (v : Int) : Int := v"))
    assert any("sorry" in e for e in SB.lint_lean("theorem t : 1 = 1 := sorry"))
    assert any("IO" in e for e in SB.lint_lean("def run (a : Args) (v : Int) : Int := v\ndef m : IO Unit := pure ()"))
    assert SB.lint_lean((FIX / "lean" / "Model.lean").read_text(encoding="utf-8")) == []


def test_static_schema_and_lean_literals():
    assert DR.static_schema((FIX / "schema.py").read_text(encoding="utf-8")) == ({"low": "int", "high": "int"},
                                                                                "int", "int")
    assert isinstance(DR.static_schema("FIELDS = {'x': 'float'}\nINPUT='int'\nOUTPUT='int'"), str)
    assert DR.lean_lit("int", -3) == "(-3)" and DR.lean_repr("int", -3) == "-3"
    assert DR.lean_lit("list[str]", ["a", 'b"']) == '(["a", "b\\""] : List String)'
    assert DR.lean_repr("list[int]", [1, -2]) == "[1, -2]"


def _docker_ready() -> bool:
    try:
        p = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0 and not p.stdout.strip() and SB.image() is not None and shutil.which("lean") is not None


@pytest.mark.skipif(not _docker_ready(), reason="needs an idle Docker with a local Python image, and Lean")
def test_hand_written_plugin_passes_checks_1_to_5_in_the_sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(DR, "RUNS", tmp_path)
    s = DR.DraftSettings(run_id="t", group="g", from_run="none", source="human", examples=2000, lean_n=1000)
    run = DR.DraftRun(s, model=DR.HumanModel(FIX))
    ans = run.model.ask(purpose="draft:g:1").data
    cal = [{"id": "cap:x:clamp"}]
    res = run.check(ans, cal, [], 1)
    c = res["checks"]
    assert c["safety"]["ok"] and c["schema"]["ok"], c
    assert c["laws"]["ok"] and all(v["examples"] >= 2000 for v in c["laws"]["laws"].values()), c["laws"]
    assert c["lean"]["ok"] and c["lean"]["checked"] >= 1000, c["lean"]
    assert c["gate_a"]["calibration"]["agree"] == 3
    assert c["gate_a"]["held_out"]["status"] == "not run"  # one item: nothing to hold out
    assert res["stopped_at"] == "gate_a"


@pytest.mark.skipif(not _docker_ready(), reason="needs an idle Docker with a local Python image")
def test_sandbox_has_no_network_and_a_read_only_root(tmp_path):
    op = tmp_path / "op"
    op.mkdir()
    h = tmp_path / "h"
    h.mkdir()
    (h / "harness.py").write_text(
        "import json, socket\nr = {}\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=3); r['net'] = True\n"
        "except OSError:\n    r['net'] = False\ntry:\n    open('/etc/x', 'w'); r['root_writable'] = True\n"
        "except OSError:\n    r['root_writable'] = False\nprint(json.dumps(r))\n", encoding="utf-8")
    out = SB.run(op, h, tmp_path)
    assert out["net"] is False and out["root_writable"] is False, out
    assert json.dumps(out)


def test_native_stand_ins_match_hypothesis_native_functions():
    import math
    import random

    import hypothesis._native.internal.cathetus as nc
    import hypothesis._native.internal.floats as nf

    from repoforge.catalogue.hypothesis_native import cathetus as sc
    from repoforge.catalogue.hypothesis_native import floats as sf

    rnd = random.Random(7)
    vals = [0.0, -0.0, 1.0, -1.0, 5e-324, 2.2250738585072014e-308, 1e308, math.inf, -math.inf] + \
           [rnd.uniform(-1e6, 1e6) for _ in range(300)]
    for x in vals:
        for w in (16, 32, 64):
            if w < 64 and (abs(x) > 6e4 or math.isinf(x)):
                continue
            assert sf.float_of(x, w) == nf.float_of(x, w) or (math.isnan(sf.float_of(x, w)))
        assert sf.is_negative(x) == nf.is_negative(x)
        if not math.isinf(x):
            assert sf.next_up(x) == nf.next_up(x) and sf.next_down(x) == nf.next_down(x)
            assert sf.float_to_int(x) == nf.float_to_int(x)
            for sub in (True, False):
                assert sf.next_up_normal(x, 64, allow_subnormal=sub) == nf.next_up_normal(x, 64, allow_subnormal=sub)
    for w in (16, 32, 64):
        assert sf.width_smallest_normals(w) == nf.width_smallest_normals(w)
    for a, b in [(-5.0, 7.0), (0.0, 1.0), (-1.0, -0.5), (1.0, 1e10)]:
        assert sf.count_between_floats(a, b) == nf.count_between_floats(a, b)
    for h, a in [(5.0, 3.0), (1e308, 1e300), (1e-160, 1e-170), (2.0, 3.0), (math.inf, 1.0)]:
        x, y = sc.cathetus(h, a), nc.cathetus(h, a)
        assert x == y or (math.isnan(x) and math.isnan(y))


def test_check_output_never_records_an_absolute_path_and_old_runs_replay(tmp_path):
    """V20-D29: from retry_v 3 Lean's output names `lean/…`; an older run's replay maps its folder back to the live
    one so the recorded prompts are rebuilt exactly."""
    from types import SimpleNamespace

    from repoforge.catalogue.draft import RETRY_V, DraftRun

    live, work = tmp_path / "run", tmp_path / "run" / "attempts" / "2" / "lean"
    msg = f"{work}{__import__('os').sep}Model.lean:11:6: error: unexpected token"
    new = SimpleNamespace(s=SimpleNamespace(retry_v=RETRY_V), mode="live", out=live, dir=live)
    shown = DraftRun.shown_paths(new, work)(msg)
    assert shown.startswith("lean/Model.lean:11:6") and str(tmp_path) not in shown
    rep = live / "replay"
    old = SimpleNamespace(s=SimpleNamespace(retry_v=2), mode="replay", out=rep, dir=live)
    w2 = rep / "attempts" / "2" / "lean"
    assert DraftRun.shown_paths(old, w2)(f"{w2}/Model.lean: e") == f"{live / 'attempts' / '2' / 'lean'}/Model.lean: e"
    assert DraftRun.shown_paths(SimpleNamespace(s=SimpleNamespace(retry_v=2), mode="live", out=live, dir=live), work) is None


def test_new_drafts_are_told_the_binding_is_linted_python_and_old_drafts_keep_their_prompt():
    """V20-D30 (B8): the old contract called the binding "text" while the lint parses it as Python."""
    from repoforge.catalogue import draft as D
    from repoforge.catalogue import sandbox as SB

    assert D.contract(3) == D.CONTRACT and D.BINDING_TEXT_LINE in D.CONTRACT
    new = D.contract(D.RETRY_V)
    assert D.BINDING_PY_LINE in new and D.BINDING_TEXT_LINE not in new
    assert D.prompt({"purpose": "p"}, [], 2) != D.prompt({"purpose": "p"}, [], D.RETRY_V)
    assert SB.lint_python("bindings/x.py", '"""Maps onto a parameter."""\n# min -> low\n') == []
    assert SB.lint_python("bindings/x.py", "A parameter with clamp.")
