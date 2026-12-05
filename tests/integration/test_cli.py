"""End-to-end CLI tests: run the installed ``repoforge`` executable as a subprocess."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import git

EXE = [sys.executable, "-m", "repoforge.cli"]


def run(args: list[str], cwd: Path, data_dir: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "REPOFORGE_DATA_DIR": str(data_dir)}
    return subprocess.run([*EXE, *args], cwd=cwd, env=env, capture_output=True, text=True, check=False)


def independent_tree_hash(repo: Path, commit: str, policy_sha256: str) -> str:
    """Recompute the source-tree hash WITHOUT importing repoforge: git plumbing + hashlib only.

    Mirrors the documented manifest format. Valid for repos where policy repoforge-tree-v1
    excludes nothing (true for the fixtures used here).
    """
    out = subprocess.run(["git", "ls-tree", "-r", "-z", "-l", "--full-tree", commit],
                         cwd=repo, capture_output=True, check=True).stdout
    rows = []
    for rec in filter(None, out.split(b"\0")):
        meta, path = rec.split(b"\t", 1)
        mode, _type, oid, size = meta.decode().split()
        blob = subprocess.run(["git", "cat-file", "blob", oid], cwd=repo, capture_output=True, check=True).stdout
        rows.append((path, f"{path.decode()}\t{mode}\t{size}\t{hashlib.sha256(blob).hexdigest()}"))
    rows.sort(key=lambda r: r[0])
    text = "\n".join(["repoforge-source-tree-manifest/1", "policy-version\trepoforge-tree-v1",
                      f"policy-sha256\t{policy_sha256}", *[r[1] for r in rows]]) + "\n"
    return hashlib.sha256(text.encode()).hexdigest()


def test_snapshot_then_inspect_round_trip(sample_repo, data_dir, tmp_path) -> None:
    sample_repo.symlink("alias.py", "calculator.py").commit("link")
    created = run(["repo", "snapshot", "--path", str(sample_repo.root), "--json",
                   "--test-command", "python -m pytest -q"], tmp_path, data_dir)
    assert created.returncode == 0, created.stderr
    body = json.loads(created.stdout)
    snap = body["snapshot"]
    assert body["reused"] is False
    assert snap["git_commit"] == git(sample_repo.root, "rev-parse", "HEAD")
    assert len(snap["git_commit"]) == 40
    assert snap["test_command"] == "python -m pytest -q"

    # independent recomputation agrees with RepoForge
    assert independent_tree_hash(sample_repo.root, snap["git_commit"], snap["hash_policy"]["sha256"]) \
        == snap["source_tree_hash"]
    manifest = Path(body["path"]) / "tree-manifest.tsv"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == snap["source_tree_hash"]

    inspected = run(["repo", "inspect", snap["snapshot_id"], "--json", "--files"], tmp_path, data_dir)
    assert inspected.returncode == 0, inspected.stderr
    info = json.loads(inspected.stdout)
    assert info["integrity"]["status"] == "OK"
    assert info["snapshot"] == snap
    assert {f["path"] for f in info["files"]["included"]} >= {"calculator.py", "alias.py"}

    human = run(["repo", "inspect", snap["snapshot_id"]], tmp_path, data_dir)
    assert human.returncode == 0 and "integrity         OK" in human.stdout


def test_second_snapshot_of_same_commit_is_reused(sample_repo, data_dir, tmp_path) -> None:
    first = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    second = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    assert second["reused"] is True
    assert second["snapshot"]["snapshot_id"] == first["snapshot"]["snapshot_id"]
    assert second["snapshot"]["created_at"] == first["snapshot"]["created_at"]


def test_different_test_command_is_a_different_snapshot(sample_repo, data_dir, tmp_path) -> None:
    a = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    b = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json", "--test-command", "pytest"],
                       tmp_path, data_dir).stdout)
    assert a["snapshot"]["snapshot_id"] != b["snapshot"]["snapshot_id"]
    assert a["snapshot"]["source_tree_hash"] == b["snapshot"]["source_tree_hash"]


def test_verify_source_against_fresh_clone(sample_repo, data_dir, tmp_path) -> None:
    snap = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(sample_repo.root), str(clone)], check=True)
    sid = snap["snapshot"]["snapshot_id"]
    ok = run(["repo", "inspect", sid, "--verify-source", str(clone)], tmp_path, data_dir)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    for name in ("source-tree-hash", "git-tree", "file-index", "environment", "summary-fields"):
        assert f"[ok] source:{name}" in ok.stdout


def test_editing_record_and_its_digest_is_caught_only_by_source_verification(sample_repo, data_dir, tmp_path) -> None:
    """Layered checks: record-digest catches a single edit; a deliberate editor who also rewrites
    the digest passes local checks, and --verify-source still catches the false field."""
    body = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    sid, directory = body["snapshot"]["snapshot_id"], Path(body["path"])
    record, digest = directory / "snapshot.json", directory / "snapshot.json.sha256"
    directory.chmod(0o755)
    record.chmod(0o644)
    digest.chmod(0o644)
    record.write_text(record.read_text().replace('"language": "python"', '"language": "rust"'))

    single = run(["repo", "inspect", sid], tmp_path, data_dir)
    assert single.returncode == 4 and "[FAIL] record-digest" in single.stdout

    digest.write_text(f"{hashlib.sha256(record.read_bytes()).hexdigest()}  snapshot.json\n")
    local = run(["repo", "inspect", sid], tmp_path, data_dir)
    assert local.returncode == 0, local.stdout  # documented limitation: local checks cannot see this

    source = run(["repo", "inspect", sid, "--verify-source", str(sample_repo.root)], tmp_path, data_dir)
    assert source.returncode == 4
    assert "[FAIL] source:summary-fields" in source.stdout


def test_pin_older_commit_by_sha(sample_repo, data_dir, tmp_path) -> None:
    first = git(sample_repo.root, "rev-parse", "HEAD")
    sample_repo.write("calculator.py", "def add(a, b):\n    return a + b + 0\n").commit("second")
    out = run(["repo", "snapshot", "--path", str(sample_repo.root), "--commit", first[:10], "--json"],
              tmp_path, data_dir)
    snap = json.loads(out.stdout)["snapshot"]
    assert snap["git_commit"] == first
    assert snap["git_branch"] is None  # not HEAD, so the branch is not claimed


@pytest.mark.parametrize(
    ("setup", "code", "error"),
    [("dirty", 3, "DIRTY_WORKING_TREE"), ("not-repo", 1, "NOT_A_GIT_REPOSITORY")],
)
def test_cli_failures_have_stable_codes(sample_repo, data_dir, tmp_path, setup, code, error) -> None:
    target = sample_repo.root
    if setup == "dirty":
        (target / "calculator.py").write_text("x")
    else:
        target = tmp_path / "plain"
        target.mkdir()
    out = run(["repo", "snapshot", "--path", str(target), "--json"], tmp_path, data_dir)
    assert out.returncode == code
    assert json.loads(out.stderr)["error"] == error
    assert not (data_dir / "snapshots").exists() or not any((data_dir / "snapshots").iterdir())


def test_inspect_unknown_and_tampered(sample_repo, data_dir, tmp_path) -> None:
    missing = run(["repo", "inspect", "snap_0123456789abcdef0123"], tmp_path, data_dir)
    assert missing.returncode == 5 and "SNAPSHOT_NOT_FOUND" in missing.stderr

    snap = json.loads(run(["repo", "snapshot", "--path", str(sample_repo.root), "--json"], tmp_path, data_dir).stdout)
    directory = Path(snap["path"])
    manifest = directory / "tree-manifest.tsv"
    directory.chmod(0o755)
    manifest.chmod(0o644)
    manifest.write_text(manifest.read_text().replace("100644", "100755", 1))
    bad = run(["repo", "inspect", snap["snapshot"]["snapshot_id"]], tmp_path, data_dir)
    assert bad.returncode == 4
    assert "[FAIL] manifest-hash" in bad.stdout


def test_relative_path_from_cwd(sample_repo, data_dir) -> None:
    """The milestone command: repoforge repo snapshot --path ./sample-project"""
    cwd = sample_repo.root.parent
    out = run(["repo", "snapshot", "--path", "./sample-project"], cwd, data_dir)
    assert out.returncode == 0, out.stderr
    sid = out.stdout.split(":", 1)[1].split()[0]
    assert run(["repo", "inspect", sid], cwd, data_dir).returncode == 0
