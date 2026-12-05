"""Real public repository. Opt-in: REPOFORGE_NETWORK_TESTS=1 (needs access to github.com)."""

import os
import subprocess

import pytest

from repoforge.core.enums import IntegrityStatus
from repoforge.repository.service import SnapshotService

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(os.environ.get("REPOFORGE_NETWORK_TESTS") != "1", reason="set REPOFORGE_NETWORK_TESTS=1"),
]

OSCAR_URL = "https://github.com/django-oscar/django-oscar.git"
OSCAR_TAG = "4.2.1"


def test_django_oscar_shallow_and_full_clone_agree(tmp_path) -> None:
    shallow, full = tmp_path / "shallow", tmp_path / "full"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", OSCAR_TAG, OSCAR_URL, str(shallow)], check=True)
    subprocess.run(["git", "clone", "-q", "--filter=blob:none", OSCAR_URL, str(full)], check=True)

    service = SnapshotService(tmp_path / "data")
    a = service.create(shallow).snapshot
    b = service.create(full, revision=OSCAR_TAG)

    assert len(a.git_commit) == 40
    assert b.reused and b.snapshot.snapshot_id == a.snapshot_id
    assert a.framework == "django" and a.language == "python"
    assert a.included_file_count > 1000
    assert service.store.verify(a.snapshot_id).status is IntegrityStatus.OK
    assert all(ok for ok, _ in service.verify_against_source(a.snapshot_id, full).values())
