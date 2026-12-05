import json
import subprocess
from pathlib import Path

import pytest

from repoforge.core.exceptions import InvalidHashPolicyError
from repoforge.repository.git import GitRepository
from repoforge.repository.models import ExclusionRule, HashPolicy
from repoforge.repository.tree_hash import DEFAULT_POLICY, compute_tree, load_policy
from tests.conftest import git


def _hash(path: Path, policy: HashPolicy = DEFAULT_POLICY) -> str:
    repo = GitRepository(path)
    return compute_tree(repo, repo.resolve_commit("HEAD"), policy).source_tree_hash


def test_hash_is_identical_across_clones_and_locations(sample_repo, tmp_path) -> None:
    clone = tmp_path / "elsewhere" / "clone"
    subprocess.run(["git", "clone", "-q", str(sample_repo.root), str(clone)], check=True)
    assert _hash(sample_repo.root) == _hash(clone)


def test_hash_is_stable_across_runs(sample_repo) -> None:
    assert _hash(sample_repo.root) == _hash(sample_repo.root)


def test_content_change_changes_hash(sample_repo) -> None:
    before = _hash(sample_repo.root)
    sample_repo.write("calculator.py", "def add(a, b):\n    return b + a\n").commit("change")
    assert _hash(sample_repo.root) != before


def test_executable_bit_changes_hash(sample_repo) -> None:
    before = _hash(sample_repo.root)
    sample_repo.make_executable("calculator.py").commit("chmod")
    assert git(sample_repo.root, "ls-tree", "HEAD", "calculator.py").startswith("100755 ")
    assert _hash(sample_repo.root) != before


def test_commit_metadata_does_not_change_hash(sample_repo) -> None:
    before = _hash(sample_repo.root)
    sample_repo.commit("empty commit, same tree")
    assert _hash(sample_repo.root) == before


def test_excluded_cache_files_do_not_affect_hash_but_are_recorded(make_repo) -> None:
    a = make_repo("a")
    a.write("app.py", "x = 1\n")
    a.commit()
    b = make_repo("b")
    b.write("app.py", "x = 1\n")
    b.write("__pycache__/app.cpython-312.pyc", b"\x00\x01")
    b.write("pkg/__pycache__/m.pyc", b"\x02")
    b.write("stray.pyc", b"\x03")
    b.commit()
    assert _hash(a.root) == _hash(b.root)
    repo = GitRepository(b.root)
    result = compute_tree(repo, repo.resolve_commit())
    assert {(e.path, e.rule_id) for e in result.index.excluded} == {
        ("__pycache__/app.cpython-312.pyc", "pycache"),
        ("pkg/__pycache__/m.pyc", "pycache"),
        ("stray.pyc", "pyc"),
    }


def test_directories_that_may_hold_source_are_not_blindly_excluded(make_repo) -> None:
    repo = make_repo()
    repo.write("build/helpers.py", "a = 1\n").write("dist/data.py", "b = 2\n").write("generated/schema.py", "c = 3\n")
    repo.commit()
    g = GitRepository(repo.root)
    paths = {e.path for e in compute_tree(g, g.resolve_commit()).index.included}
    assert {"build/helpers.py", "dist/data.py", "generated/schema.py"} <= paths


def test_venv_excluded_only_when_it_is_a_real_virtualenv(make_repo) -> None:
    repo = make_repo()
    repo.write(".venv/pyvenv.cfg", "home = /usr/bin\n").write(".venv/lib/x.py", "x\n")
    repo.write("venv/notes.py", "# a package that happens to be called venv\n")
    repo.commit()
    g = GitRepository(repo.root)
    result = compute_tree(g, g.resolve_commit())
    included = {e.path for e in result.index.included}
    excluded = {e.path for e in result.index.excluded}
    assert "venv/notes.py" in included
    assert {".venv/pyvenv.cfg", ".venv/lib/x.py"} <= excluded
    assert any("venv" in w for w in result.index.warnings)


def test_manifest_layout_and_byte_order(make_repo) -> None:
    repo = make_repo()
    # Built from git objects: B.py and b.py cannot coexist on a case-insensitive filesystem.
    repo.commit_objects({"b.py": "b", "B.py": "B", "é.py": "e", "a/z.py": "z"})
    g = GitRepository(repo.root)
    lines = compute_tree(g, g.resolve_commit()).manifest.decode().splitlines()
    assert lines[0] == "repoforge-source-tree-manifest/1"
    assert lines[1] == "policy-version\trepoforge-tree-v1"
    assert [line.split("\t")[0] for line in lines[3:]] == ["B.py", "a/z.py", "b.py", "é.py"]


def test_hash_uses_committed_content_not_working_tree(sample_repo) -> None:
    before = _hash(sample_repo.root)
    (sample_repo.root / "calculator.py").write_text("tampered\n")
    # compute_tree reads the object database; the dirty check lives in the service.
    assert _hash(sample_repo.root) == before


def test_custom_policy_changes_hash_and_must_have_own_version(sample_repo, tmp_path) -> None:
    custom = HashPolicy(
        version="team-policy-1",
        rules=(*DEFAULT_POLICY.rules,
               ExclusionRule(id="reqs", kind="file_suffix", value=".txt", description="test")),
    )
    assert _hash(sample_repo.root, custom) != _hash(sample_repo.root)

    path = tmp_path / "policy.json"
    path.write_text(json.dumps(custom.model_dump(mode="json")))
    assert load_policy(path) == custom

    clash = custom.model_copy(update={"version": DEFAULT_POLICY.version})
    path.write_text(json.dumps(clash.model_dump(mode="json")))
    with pytest.raises(InvalidHashPolicyError):
        load_policy(path)

    path.write_text("{not json")
    with pytest.raises(InvalidHashPolicyError):
        load_policy(path)


def test_older_commit_can_be_pinned(sample_repo) -> None:
    first = git(sample_repo.root, "rev-parse", "HEAD")
    first_hash = _hash(sample_repo.root)
    sample_repo.write("calculator.py", "changed\n").commit("second")
    g = GitRepository(sample_repo.root)
    assert compute_tree(g, g.resolve_commit(first)).source_tree_hash == first_hash
