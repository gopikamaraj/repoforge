"""FX-4: a target checkout whose tracked files were converted to CRLF is refused with a clear message, the worktree
the compiler derives from the pin is always LF, and the README's clone commands keep line-ending conversion off."""

import re
import subprocess
from pathlib import Path

import pytest

from repoforge.core.exceptions import RepoForgeError

ROOT = Path(__file__).resolve().parents[2]


def _git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                   capture_output=True)


def _repo(tmp_path, autocrlf):
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q")
    _git(origin, "config", "core.autocrlf", "false")
    (origin / "a.py").write_bytes(b"x = 1\ny = 2\n")
    _git(origin, "add", "a.py")
    _git(origin, "commit", "-qm", "a")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "-c", f"core.autocrlf={autocrlf}", str(origin), str(clone)], check=True,
                   capture_output=True)
    return clone


def test_crlf_checkout_is_refused_with_the_clone_command(tmp_path):
    from repoforge.repository.line_endings import require_lf_checkout

    clone = _repo(tmp_path, "true")
    assert (clone / "a.py").read_bytes() == b"x = 1\r\ny = 2\r\n"
    with pytest.raises(RepoForgeError) as exc:
        require_lf_checkout(clone)
    assert "CRLF" in exc.value.message and "git clone -c core.autocrlf=false" in exc.value.message
    assert "a.py" in exc.value.message


def test_lf_checkout_passes(tmp_path):
    from repoforge.repository.line_endings import require_lf_checkout

    require_lf_checkout(_repo(tmp_path, "false"))


def test_compiler_refuses_a_crlf_pin(tmp_path):
    from repoforge.synth import compile as C

    with pytest.raises(RepoForgeError, match="CRLF"):
        C.compile_feature(None, _repo(tmp_path, "true"), tmp_path / "scratch")


def test_derived_worktree_is_lf_even_when_git_converts_by_default(tmp_path, monkeypatch):
    from repoforge.synth import compile as C

    clone = _repo(tmp_path, "false")
    _git(clone, "config", "--unset", "core.autocrlf")
    cfg = tmp_path / "gitconfig"
    cfg.write_text("[core]\n\tautocrlf = true\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setattr(C, "actual_path", lambda root, rel: rel)
    diff = C.git_diff_patch(clone, {"a.py": "x = 1\ny = 3\n"}, tmp_path / "scratch")
    assert diff.count("\n-") == 2 and "\r" not in diff  # the header line and the one changed line
    assert (tmp_path / "scratch" / "a.py").read_bytes() == b"x = 1\ny = 2\n"


def test_readme_clones_keep_conversion_off():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = [ln for ln in text.splitlines() if re.search(r"\bclone\b.*https://github\.com/", ln)]
    assert targets
    for ln in targets:
        assert ln.startswith("git clone -c core.autocrlf=false "), ln
