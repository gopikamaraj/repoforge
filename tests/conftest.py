"""Shared fixtures: build real Git repositories in temporary directories."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo: Path, *args: str, check: bool = True) -> str:
    env = {**os.environ, **GIT_ENV}
    proc = subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        raise AssertionError(f"git {args} failed: {proc.stderr}")
    return proc.stdout.strip()


class RepoBuilder:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "commit.gpgsign", "false")

    def write(self, path: str, content: str | bytes = "", executable: bool = False) -> RepoBuilder:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
        if executable:
            target.chmod(0o755)
        return self

    def symlink(self, path: str, target: str) -> RepoBuilder:
        link = self.root / path
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, link)
        return self

    def make_executable(self, path: str) -> RepoBuilder:
        """Mark a file executable so that git records mode 100755 on every OS.

        NTFS has no exec bit and Git for Windows uses ``core.fileMode=false``, so a
        chmod alone is invisible to git there; ``update-index --chmod`` is git's own
        portable way to set the mode.
        """
        target = self.root / path
        target.chmod(target.stat().st_mode | 0o111)
        git(self.root, "add", "--", path)
        git(self.root, "update-index", "--chmod=+x", "--", path)
        return self

    def commit_objects(
        self,
        files: dict[str, str | bytes],
        message: str = "plumbing commit",
        *,
        executable: tuple[str, ...] = (),
        update_head: bool = True,
    ) -> str:
        """Commit HEAD's tree plus ``files`` straight into the object database.

        Neither the working tree nor the real index is touched. This builds commits a
        filesystem cannot hold, such as a tab in a file name, or ``B.py`` next to
        ``b.py`` on a case-insensitive filesystem. RepoForge hashes commits from git
        objects (ADR-002), so this still exercises the real code path.
        ``core.protectNTFS=false`` applies only to these fixture commands.
        """
        index = self.root / ".git" / "repoforge-test-index"
        env = {**os.environ, **GIT_ENV, "GIT_INDEX_FILE": str(index)}

        def run(*args: str, data: bytes | None = None) -> str:
            proc = subprocess.run(
                ["git", "-c", "core.protectNTFS=false", *args],
                cwd=self.root, env=env, input=data, capture_output=True, check=False,
            )
            if proc.returncode != 0:
                raise AssertionError(f"git {args} failed: {proc.stderr.decode(errors='replace')}")
            return proc.stdout.decode().strip()

        parent = git(self.root, "rev-parse", "--verify", "-q", "HEAD", check=False)
        try:
            if parent:
                run("read-tree", parent)
            for path, content in files.items():
                data = content if isinstance(content, bytes) else content.encode("utf-8")
                blob = run("hash-object", "-w", "--stdin", data=data)
                mode = "100755" if path in executable else "100644"
                run("update-index", "--add", "--cacheinfo", mode, blob, path)
            tree = run("write-tree")
            commit = run("commit-tree", tree, *(("-p", parent) if parent else ()), "-m", message)
        finally:
            index.unlink(missing_ok=True)
        if update_head:
            git(self.root, "update-ref", "HEAD", commit)
        return commit

    def commit(self, message: str = "commit") -> str:
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.root, "rev-parse", "HEAD")


@pytest.fixture
def make_repo(tmp_path: Path) -> Callable[[str], RepoBuilder]:
    def factory(name: str = "repo") -> RepoBuilder:
        return RepoBuilder(tmp_path / name)
    return factory


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "repoforge-data"


@pytest.fixture
def sample_repo(make_repo: Callable[[str], RepoBuilder]) -> RepoBuilder:
    repo = make_repo("sample-project")
    repo.write("calculator.py", "def add(a, b):\n    return a + b\n")
    repo.write("tests/test_calculator.py", "from calculator import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n")
    repo.write("requirements.txt", "pytest==8.3.3\n")
    repo.commit("initial")
    return repo


@pytest.fixture(autouse=True, scope="session")
def _sessions_dir(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Complete capture is on in tests too (as in every run); its sessions go to a temporary folder."""
    os.environ["REPOFORGE_SESSIONS_DIR"] = str(tmp_path_factory.mktemp("sessions"))
