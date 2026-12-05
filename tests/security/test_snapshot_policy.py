"""Policy rejections and tamper detection. Each test builds a real Git repository."""

import stat
from pathlib import Path

import pytest

from repoforge.core.enums import IntegrityStatus
from repoforge.core.exceptions import (
    CommitNotFoundError,
    DataDirInsideRepositoryError,
    DirtyWorkingTreeError,
    EmptyRepositoryError,
    LfsNotSupportedError,
    NotAGitRepositoryError,
    SnapshotNotFoundError,
    SubmodulesNotSupportedError,
    UnsafeSymlinkError,
    UnsupportedPathError,
)
from repoforge.repository.service import SnapshotService
from tests.conftest import git


def _snap(repo_root: Path, data_dir: Path, **kw):
    return SnapshotService(data_dir).create(repo_root, **kw)


# --- dirty working trees -------------------------------------------------------

def test_modified_tracked_file_is_rejected(sample_repo, data_dir) -> None:
    (sample_repo.root / "calculator.py").write_text("changed\n")
    with pytest.raises(DirtyWorkingTreeError) as info:
        _snap(sample_repo.root, data_dir)
    assert any("calculator.py" in c for c in info.value.details["changes"])


def test_staged_change_is_rejected(sample_repo, data_dir) -> None:
    sample_repo.write("new.py", "x\n")
    git(sample_repo.root, "add", "new.py")
    with pytest.raises(DirtyWorkingTreeError):
        _snap(sample_repo.root, data_dir)


def test_untracked_file_is_rejected(sample_repo, data_dir) -> None:
    sample_repo.write("scratch.py", "x\n")
    with pytest.raises(DirtyWorkingTreeError):
        _snap(sample_repo.root, data_dir)


def test_ignored_file_is_allowed_and_not_hashed(sample_repo, data_dir) -> None:
    sample_repo.write(".gitignore", "*.log\n").commit("ignore logs")
    before = _snap(sample_repo.root, data_dir).snapshot.source_tree_hash
    sample_repo.write("debug.log", "noise\n")
    after = _snap(sample_repo.root, data_dir)
    assert after.snapshot.source_tree_hash == before
    assert after.reused is True


def test_deleted_tracked_file_is_rejected(sample_repo, data_dir) -> None:
    (sample_repo.root / "calculator.py").unlink()
    with pytest.raises(DirtyWorkingTreeError):
        _snap(sample_repo.root, data_dir)


# --- submodules and LFS ----------------------------------------------------------

def test_gitlink_submodule_is_rejected(sample_repo, data_dir) -> None:
    sha = git(sample_repo.root, "rev-parse", "HEAD")
    git(sample_repo.root, "update-index", "--add", "--cacheinfo", f"160000,{sha},vendor/lib")
    git(sample_repo.root, "commit", "-q", "-m", "add gitlink")
    (sample_repo.root / "vendor" / "lib").mkdir(parents=True)  # what a non-recursive clone leaves behind
    assert git(sample_repo.root, "status", "--porcelain") == ""
    with pytest.raises(SubmodulesNotSupportedError) as info:
        _snap(sample_repo.root, data_dir)
    assert info.value.details["gitlinks"] == ["vendor/lib"]


def test_gitmodules_file_alone_is_rejected(sample_repo, data_dir) -> None:
    sample_repo.write(".gitmodules", '[submodule "x"]\n\tpath = x\n\turl = ../x\n').commit()
    with pytest.raises(SubmodulesNotSupportedError):
        _snap(sample_repo.root, data_dir)


def test_lfs_attributes_are_rejected(sample_repo, data_dir) -> None:
    sample_repo.write("assets/.gitattributes", "*.bin filter=lfs diff=lfs merge=lfs -text\n").commit()
    with pytest.raises(LfsNotSupportedError):
        _snap(sample_repo.root, data_dir)


def test_lfs_pointer_without_attributes_is_rejected(sample_repo, data_dir) -> None:
    pointer = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "a" * 64 + "\nsize 123\n"
    sample_repo.write("model.bin", pointer).commit()
    with pytest.raises(LfsNotSupportedError):
        _snap(sample_repo.root, data_dir)


# --- symlinks ---------------------------------------------------------------------

def test_internal_file_and_directory_symlinks_are_recorded(sample_repo, data_dir) -> None:
    sample_repo.symlink("alias.py", "calculator.py").symlink("docs/tests-link", "../tests").commit()
    outcome = _snap(sample_repo.root, data_dir)
    index = SnapshotService(data_dir).store.load_index(outcome.snapshot.snapshot_id)
    assert {(s.path, s.resolved) for s in index.symlinks} == {("alias.py", "calculator.py"), ("docs/tests-link", "tests")}
    modes = {e.path: e.mode for e in index.included}
    assert modes["alias.py"] == "120000"


@pytest.mark.parametrize(
    ("links", "reason"),
    [
        ({"escape": "../outside"}, "outside"),
        ({"absolute": "/etc/passwd"}, "absolute"),
        ({"a": "b", "b": "a"}, "cycle"),
        ({"self": "self"}, "cycle"),
        ({"dangling": "does-not-exist.py"}, "does not exist"),
        ({"deep/up": "../../.."}, "outside"),
        # 'here' -> '.' is safe on its own. Lexically 'here/../calculator.py' is 'calculator.py' (inside),
        # but on a real filesystem 'here' is the repo root, so '..' leaves the repository.
        ({"here": ".", "trick": "here/../calculator.py"}, "outside"),
        ({"dir": "tests", "chain": "dir/../../x"}, "outside"),
    ],
)
def test_unsafe_symlinks_are_rejected(sample_repo, data_dir, links: dict[str, str], reason: str) -> None:
    for path, target in links.items():
        sample_repo.symlink(path, target)
    sample_repo.commit()
    with pytest.raises(UnsafeSymlinkError) as info:
        _snap(sample_repo.root, data_dir)
    assert reason in info.value.message.lower()


def test_symlink_to_root_alone_is_safe(sample_repo, data_dir) -> None:
    sample_repo.symlink("here", ".").commit()
    outcome = _snap(sample_repo.root, data_dir)
    assert outcome.snapshot.symlink_count == 1


# --- inputs -----------------------------------------------------------------------

def test_not_a_repository(tmp_path, data_dir) -> None:
    (tmp_path / "plain").mkdir()
    with pytest.raises(NotAGitRepositoryError):
        _snap(tmp_path / "plain", data_dir)
    with pytest.raises(NotAGitRepositoryError):
        _snap(tmp_path / "missing", data_dir)


def test_empty_repository(make_repo, data_dir) -> None:
    repo = make_repo("empty")
    with pytest.raises(EmptyRepositoryError):
        _snap(repo.root, data_dir)


def test_revision_option_injection_and_unknown_revision(sample_repo, data_dir) -> None:
    with pytest.raises(CommitNotFoundError):
        _snap(sample_repo.root, data_dir, revision="--output=/tmp/x")
    with pytest.raises(CommitNotFoundError):
        _snap(sample_repo.root, data_dir, revision="no-such-branch")


def test_path_with_tab_is_rejected(sample_repo, data_dir) -> None:
    # Built from git objects (NTFS cannot hold a tab in a name); HEAD and the working
    # tree stay clean, and the snapshot is taken of the hostile commit.
    bad = sample_repo.commit_objects({"bad\tname.py": "x"}, update_head=False)
    with pytest.raises(UnsupportedPathError):
        _snap(sample_repo.root, data_dir, revision=bad)


def test_data_dir_inside_repo_requires_gitignore(sample_repo) -> None:
    inside = sample_repo.root / "repoforge-data"
    with pytest.raises(DataDirInsideRepositoryError):
        _snap(sample_repo.root, inside)
    sample_repo.write(".gitignore", "repoforge-data/\n").commit("ignore data dir")
    outcome = _snap(sample_repo.root, inside)
    assert outcome.path.is_dir()
    # a second snapshot still sees a clean tree although the store now has files
    assert _snap(sample_repo.root, inside).reused is True


def test_remote_credentials_are_not_persisted(sample_repo, data_dir) -> None:
    git(sample_repo.root, "remote", "add", "origin", "https://user:ghp_SECRET@github.com/acme/app.git")
    outcome = _snap(sample_repo.root, data_dir)
    assert outcome.snapshot.repository_url == "https://github.com/acme/app.git"
    stored = (outcome.path / "snapshot.json").read_text()
    assert "SECRET" not in stored


# --- store integrity --------------------------------------------------------------

def _make_writable(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IWUSR)


def test_tampered_index_is_detected(sample_repo, data_dir) -> None:
    outcome = _snap(sample_repo.root, data_dir)
    service = SnapshotService(data_dir)
    files = outcome.path / "files.json"
    _make_writable(outcome.path)
    _make_writable(files)
    files.write_text(files.read_text().replace("calculator.py", "calculatoR.py"))
    report = service.store.verify(outcome.snapshot.snapshot_id)
    assert report.status is IntegrityStatus.FAILED
    failed = {name for name, ok, _ in report.checks if not ok}
    assert "artifact:files.json" in failed and "manifest-rebuild" in failed


def test_edited_identity_field_is_detected(sample_repo, data_dir) -> None:
    outcome = _snap(sample_repo.root, data_dir)
    snap = outcome.path / "snapshot.json"
    _make_writable(outcome.path)
    _make_writable(snap)
    text = snap.read_text()
    snap.write_text(text.replace(outcome.snapshot.git_commit, "0" * 40))
    report = SnapshotService(data_dir).store.verify(outcome.snapshot.snapshot_id)
    assert report.status is IntegrityStatus.FAILED
    assert ("snapshot-id", False) in {(n, ok) for n, ok, _ in report.checks}


def test_unexpected_file_in_snapshot_dir_is_detected(sample_repo, data_dir) -> None:
    outcome = _snap(sample_repo.root, data_dir)
    _make_writable(outcome.path)
    (outcome.path / "extra.txt").write_text("x")
    report = SnapshotService(data_dir).store.verify(outcome.snapshot.snapshot_id)
    assert report.status is IntegrityStatus.FAILED


def test_snapshot_files_are_read_only(sample_repo, data_dir) -> None:
    outcome = _snap(sample_repo.root, data_dir)
    for child in outcome.path.iterdir():
        assert not child.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)


@pytest.mark.parametrize("bad_id", ["../../etc", "snap_../../x", "snap_ZZZ", "", "snap_0123456789abcdef012"])
def test_malformed_snapshot_ids_cannot_escape_the_store(data_dir, bad_id: str) -> None:
    with pytest.raises(SnapshotNotFoundError):
        SnapshotService(data_dir).store.load(bad_id)
