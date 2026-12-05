"""Complete capture (repoforge.stepper.capture / entry / verify / maint): the recorder itself."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from repoforge.stepper import capture, entry, maint
from repoforge.stepper.store import SessionStore


@pytest.fixture()
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    r = tmp_path / "sessions"
    monkeypatch.setenv("REPOFORGE_SESSIONS_DIR", str(r))
    monkeypatch.delenv("REPOFORGE_CAPTURE", raising=False)
    return r


def _only(root: Path) -> SessionStore:
    sids = [d.name for d in root.iterdir() if d.is_dir() and not d.name.startswith("_")]
    assert len(sids) == 1, sids
    return SessionStore(sids[0], root)


def _events(tree: dict, kind: str) -> list[dict]:
    out = []
    for e in tree["events"]:
        if e.get("type") == kind:
            out.append(e)
        if "events" in e and "kind" in e:
            out += _events(e, kind)
    return out


def test_inert_outside_a_capture(tmp_path: Path) -> None:
    capture.install()
    assert not capture.active()
    with capture.substep("x", "y") as n:
        assert n is capture.NULL
    capture.decision("k", candidates=[1])
    capture.record("k", a=1)
    out = subprocess.run([sys.executable, "-c", "print(1)"], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "1"


def test_an_entry_records_files_commands_decisions_and_output(root: Path, tmp_path: Path) -> None:
    src = tmp_path / "in.txt"
    src.write_bytes(b"hello input\n")
    secret = tmp_path / ".env"
    secret.write_text("OLLAMA_API_KEY=abc123456789\n", encoding="utf-8")
    out = tmp_path / "out.txt"

    def main(argv: list[str]) -> int:
        data = Path(argv[0]).read_text(encoding="utf-8")
        with capture.substep("round", "one") as st:
            st.output("seen", len(data))
            capture.decision("pick", candidates=[{"x": 1, "verdict": "kept"}, {"x": 2, "verdict": "rejected: big"}],
                             chosen={"x": 1}, why="smallest")
        proc = subprocess.run([sys.executable, "-c", "import sys; print('token=sk-ant-' + 'a'*30); sys.exit(3)"],
                              capture_output=True, text=True, check=False)
        Path(argv[1]).write_text(data.upper() + str(proc.returncode), encoding="utf-8")
        print("done")
        return 0

    rc = entry.run_entry({"kind": "script", "path": "scripts/x.py", "slug": "script-x"}, [str(src), str(out)], main)
    assert rc == 0 and out.read_text(encoding="utf-8") == "HELLO INPUT\n3"
    st = _only(root)
    meta = st.meta()
    assert meta["status"] == "ended" and meta["exit_code"] == 0 and meta["kind"] == "run"
    tree = st.capture("001-run")
    assert tree["status"] == "pass"
    reads = {Path(r["path"]).name: r for r in tree["reads"]}
    assert reads["in.txt"]["sha"] and reads["in.txt"]["size"] == len(b"hello input\n")
    writes = {Path(w["path"]).name: w for w in tree["writes"]}
    assert writes["out.txt"]["sha"]
    cmds = _events(tree, "command")
    assert len(cmds) == 1 and cmds[0]["exit_code"] == 3 and cmds[0]["seconds"] is not None
    blobs = capture.Blobs(root)
    stdout = blobs.get(cmds[0]["stdout"]["sha"]).decode()
    assert "sk-ant-" not in stdout and "[redacted]" in stdout  # stored redacted
    dec = _events(tree, "decision")
    assert dec[0]["kind"] == "pick" and dec[0]["chosen"] == {"x": 1}
    sub = [e for e in tree["events"] if e.get("kind") == "round"]
    assert sub and sub[0]["outputs"]["seen"] == 12
    assert blobs.get(tree["outputs"]["stdout"]["$blob"]["sha"]).decode().strip() == "done"
    env = st.capture("session")["environment"]
    assert env["repoforge"]["sha"] and env["python"] and env["packages"]["count"] > 10
    assert not any("KEY" in k or "TOKEN" in k for k in env["env_vars"])
    m = st.manifest("001-run")
    assert m["from"] == "000-start" and "repoforge sessions rerun" in m["rerun"]["cli"]


def test_secret_files_are_never_read(root: Path, tmp_path: Path) -> None:
    secret = tmp_path / ".env"
    secret.write_text("X=1\n", encoding="utf-8")

    def main(argv: list[str]) -> int:
        Path(argv[0]).read_text(encoding="utf-8")  # the code under capture reads it; capture must not copy it
        return 0

    entry.run_entry({"kind": "script", "path": "scripts/x.py", "slug": "script-x"}, [str(secret)], main)
    tree = _only(root).capture("001-run")
    r = [x for x in tree["reads"] if x["path"].endswith(".env")]
    assert r == [{"path": r[0]["path"], "secret": True}]


def test_exit_codes_and_exceptions_are_unchanged(root: Path) -> None:
    def fails(argv: list[str]) -> int:
        return 2

    assert entry.run_entry({"kind": "script", "path": "a.py", "slug": "a"}, [], fails) == 2

    def boom(argv: list[str]) -> int:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        entry.run_entry({"kind": "script", "path": "b.py", "slug": "b"}, [], boom)

    def exits(argv: list[str]) -> int:
        raise SystemExit(4)

    with pytest.raises(SystemExit) as ei:
        entry.run_entry({"kind": "script", "path": "c.py", "slug": "c"}, [], exits)
    assert ei.value.code == 4
    metas = {m["entry"]["slug"]: m for m in __import__("repoforge.stepper.store", fromlist=["x"]).list_sessions(root)}
    assert metas["a"]["exit_code"] == 2 and metas["b"]["status"] == "error" and metas["c"]["exit_code"] == 4
    err = SessionStore(metas["b"]["sid"], root).checkpoints()[-1]
    assert err["result"]["status"] == "error" and "boom" in err["result"]["reason_text"]


def test_capture_off_runs_plainly(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPOFORGE_CAPTURE", "0")
    assert entry.run_entry({"kind": "script", "path": "a.py", "slug": "a"}, [], lambda a: 5) == 5
    assert not root.exists() or not [d for d in root.iterdir() if not d.name.startswith("_")]


def test_protected_rerun_restores_the_workspace(root: Path, tmp_path: Path) -> None:
    from repoforge.stepper import verify as V

    work = capture.REPO_ROOT / ".pytest_capture_tmp"  # inside the workspace folder (protection applies there)
    work.mkdir(exist_ok=True)
    try:
        target = work / "made.txt"
        script = work / "maker.py"
        script.write_text("import sys\nfrom pathlib import Path\n\ndef main(argv):\n"
                          "    Path(argv[0]).write_text('made', encoding='utf-8')\n    return 0\n", encoding="utf-8")
        entry.run_script(str(script), __import__("runpy").run_path(str(script))["main"], [str(target)])
        st = _only(root)
        target.write_text("changed since", encoding="utf-8")
        rep = V.verify({"root": root, "data_dir": tmp_path, "trace_dir": None, "env_file": None}, st.sid)
        row = rep["steps"][0]
        assert row["captured"] and row["rerunnable"] == "yes", row
        assert row["comparison"]["files"], row
        assert target.read_text(encoding="utf-8") == "changed since"  # put back after the re-run
    finally:
        import shutil

        shutil.rmtree(work, ignore_errors=True)


def test_a_rerun_reads_the_inputs_the_run_read(root: Path, tmp_path: Path) -> None:
    """An input changed after the run: the re-run of the step reads the recorded content, and the current file is
    back afterwards."""
    from repoforge.stepper import verify as V

    work = capture.REPO_ROOT / ".pytest_capture_tmp2"
    work.mkdir(exist_ok=True)
    try:
        src, out = work / "input.txt", work / "copy.txt"
        src.write_text("as it was", encoding="utf-8")
        script = work / "copier.py"
        script.write_text("from pathlib import Path\n\ndef main(argv):\n"
                          "    Path(argv[1]).write_text(Path(argv[0]).read_text(encoding='utf-8'), encoding='utf-8')\n"
                          "    return 0\n", encoding="utf-8")
        entry.run_script(str(script), __import__("runpy").run_path(str(script))["main"], [str(src), str(out)])
        st = _only(root)
        src.write_text("edited since", encoding="utf-8")
        rep = V.verify({"root": root, "data_dir": tmp_path, "trace_dir": None, "env_file": None}, st.sid)
        row = rep["steps"][0]
        assert row["rerunnable"] == "yes" and str(row["reproducible"]).startswith("yes"), row
        rerun = SessionStore(row["rerun_session"], root).capture(
            [c["name"] for c in SessionStore(row["rerun_session"], root).checkpoints() if c.get("step")][-1])
        put = _events(rerun, "rerun.inputs")
        assert put and any(p.endswith("input.txt") for p in put[0]["restored"]), rerun["events"][:3]
        assert src.read_text(encoding="utf-8") == "edited since"  # the current file, back
        assert out.read_text(encoding="utf-8") == "as it was"  # the run's own output, unchanged
    finally:
        import shutil

        shutil.rmtree(work, ignore_errors=True)


def test_nested_flow_checkpoints_into_the_running_session(root: Path) -> None:
    from repoforge.stepper.core import Flow, Step, StepResult

    def a(ctx):  # noqa: ANN001, ANN202
        ctx.state["y"] = ctx.state["x"] + 1
        return StepResult("pass")

    def b(ctx):  # noqa: ANN001, ANN202
        ctx.state["z"] = ctx.state["y"] * 2
        return StepResult("pass")

    toy = Flow(id="toy", name="toy", steps=[Step("a", "A", "code", ("x",), ("y",), a),
                                            Step("b", "B", "code", ("y",), ("z",), b)])

    def main(argv: list[str]) -> int:
        st = {"x": 1}
        entry.nested_engine(toy, st, scope="s1", runtime_opts={"tuning": "all", "seed": 23}).run_batch()
        return st["z"]

    assert entry.run_entry({"kind": "script", "path": "t.py", "slug": "t"}, [], main) == 4
    store = _only(root)
    cps = store.checkpoints()
    names = [c["name"] for c in cps]
    assert any(n.endswith("-toy.start") for n in names) and any(n.endswith("-toy.a") for n in names)
    b_cp = next(c for c in cps if c["name"].endswith("-toy.b"))
    assert b_cp["nested"] and b_cp["scope"] == "s1" and b_cp["from"].endswith("-toy.a")
    # every step (not only the start snapshot) carries the runtime options "Debug from here" rebuilds the flow from
    assert b_cp["runtime_opts"] == {"tuning": "all", "seed": 23}
    from repoforge.stepper.fromhere import _start_opts

    old = {k: v for k, v in b_cp.items() if k != "runtime_opts"}  # as recorded before steps carried them
    assert _start_opts(store, old) == {"tuning": "all", "seed": 23}


def test_du_tag_and_gc(root: Path) -> None:
    for i in range(3):
        entry.run_entry({"kind": "script", "path": f"s{i}.py", "slug": f"s{i}"}, [], lambda a: 0)
    sids = sorted(d.name for d in root.iterdir() if not d.name.startswith("_"))
    maint.tag(sids[0], ["pitch"], [], root)
    du = maint.du(root)
    assert len(du["sessions"]) == 3 and du["total_bytes"] > 0
    dry = maint.gc(keep_last=1, keep_tagged=True, root=root)
    assert {d["sid"] for d in dry["delete"]} == {sids[1]} and not dry["applied"]
    assert (root / sids[1]).is_dir()
    done = maint.gc(keep_last=1, keep_tagged=True, apply=True, root=root)
    assert done["applied"] and not (root / sids[1]).exists() and (root / sids[0]).is_dir()


def test_docker_image_of_a_command_line() -> None:
    from repoforge.stepper.capture import _docker_image

    assert _docker_image(["docker", "run", "--rm", "--name", "x", "--network", "none", "-v", "a:/b", "img:1", "sh"]) == "img:1"
    assert _docker_image(["docker", "build", "-t", "tag:2", "."]) == "tag:2"
    assert _docker_image(["docker", "ps"]) is None


def test_test_mode_lookup_by_call_and_by_prompt() -> None:
    from repoforge.stepper.starts import Recorded

    rec = Recorded(None, None, {("a1", "patch", 1): {"role": "patch", "n": 1, "prompt_sha256": "p1", "status": "ok"}})
    assert rec.next_for("a1", "patch", 1, "p1")["n"] == 1
    assert rec.next_for("other", "patch", 7, "p1")["n"] == 1  # same prompt under another attempt id
    assert rec.next_for("a1", "patch", 2, "zz") is None
    assert json.dumps(rec.by_key[("a1", "patch", 1)])
