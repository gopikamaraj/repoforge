"""Regression tests for ADR-006: snapshot identity must not depend on how a commit was obtained."""

import subprocess

import pytest

from repoforge.repository.service import SnapshotService, normalize_remote
from tests.conftest import git


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/django-oscar/django-oscar.git",
        "https://github.com/django-oscar/django-oscar",
        "https://GitHub.com/django-oscar/django-oscar/",
        "git@github.com:django-oscar/django-oscar.git",
        "ssh://git@github.com/django-oscar/django-oscar.git",
        "ssh://git@github.com:22/django-oscar/django-oscar.git",
    ],
)
def test_equivalent_remotes_normalise_to_one_key(url: str) -> None:
    assert normalize_remote(url) == "github.com/django-oscar/django-oscar"


def test_shallow_and_full_clones_of_same_commit_share_snapshot_id(sample_repo, tmp_path) -> None:
    sample_repo.write("more.py", "x = 1\n").commit("second commit, so depth matters")
    source = f"file://{sample_repo.root}"
    full = tmp_path / "full"
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", source, str(full)], check=True)
    subprocess.run(["git", "clone", "-q", "--depth", "1", source, str(shallow)], check=True)
    assert git(shallow, "rev-parse", "--is-shallow-repository") == "true"

    service = SnapshotService(tmp_path / "data")
    a = service.create(full).snapshot
    b = service.create(shallow)
    assert b.reused is True
    assert a.snapshot_id == b.snapshot.snapshot_id
    assert a.source_tree_hash == b.snapshot.source_tree_hash
    assert a.repository_id == b.snapshot.repository_id  # same remote URL


def test_https_and_ssh_remote_give_same_repository_id(sample_repo, tmp_path) -> None:
    # separate stores, so the second call cannot simply reuse the first record
    git(sample_repo.root, "remote", "add", "origin", "https://github.com/acme/app.git")
    https = SnapshotService(tmp_path / "data-https").create(sample_repo.root).snapshot
    git(sample_repo.root, "remote", "set-url", "origin", "git@github.com:acme/app.git")
    ssh = SnapshotService(tmp_path / "data-ssh").create(sample_repo.root).snapshot
    assert ssh.repository_url == "git@github.com:acme/app.git"
    assert ssh.repository_id == https.repository_id
    assert ssh.snapshot_id == https.snapshot_id


def test_two_builds_in_different_folders_and_stores_give_the_same_snapshot_id(sample_repo, tmp_path) -> None:
    """v1.6: ``repoforge_snapshot_id`` (written into a package's task.toml) depends on the pinned commit and the task's
    inputs only: not on the clone's folder, the data store's folder, or the time."""
    source = f"file://{sample_repo.root}"
    ids = []
    for name in ("one", "somewhere/deeper/two"):
        clone = tmp_path / name / "clone"
        clone.parent.mkdir(parents=True)
        subprocess.run(["git", "clone", "-q", source, str(clone)], check=True)
        ids.append(SnapshotService(tmp_path / name / "data").create(clone, build_command="b", test_command="t").snapshot)
    assert ids[0].snapshot_id == ids[1].snapshot_id
