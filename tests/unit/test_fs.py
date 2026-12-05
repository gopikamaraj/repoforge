"""publish_dir: atomic, never overwrites, tolerates transient Windows rename locks."""

import os

import pytest

from repoforge.core import fs
from repoforge.core.fs import publish_dir


def _staged(tmp_path, name="staging"):
    d = tmp_path / name
    d.mkdir()
    (d / "a.txt").write_text("a", encoding="utf-8")
    return d


def test_publishes_and_never_overwrites(tmp_path):
    publish_dir(_staged(tmp_path), tmp_path / "run")
    assert (tmp_path / "run" / "a.txt").read_text(encoding="utf-8") == "a"
    with pytest.raises(OSError):
        publish_dir(_staged(tmp_path, "staging2"), tmp_path / "run")
    assert (tmp_path / "staging2").is_dir()


def test_transient_windows_lock_is_retried(tmp_path, monkeypatch):
    calls = []
    real_rename = os.rename

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) < 3:
            raise PermissionError(13, "Access is denied")
        real_rename(src, dst)

    monkeypatch.setattr(fs.sys, "platform", "win32")
    monkeypatch.setattr(fs.os, "rename", flaky)
    monkeypatch.setattr(fs.time, "sleep", lambda _s: None)
    publish_dir(_staged(tmp_path), tmp_path / "run")
    assert len(calls) == 3 and (tmp_path / "run" / "a.txt").is_file()


def test_persistent_lock_is_reraised_and_other_platforms_do_not_retry(tmp_path, monkeypatch):
    calls = []

    def locked(src, dst):
        calls.append(dst)
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(fs.os, "rename", locked)
    monkeypatch.setattr(fs.time, "sleep", lambda _s: None)
    monkeypatch.setattr(fs.sys, "platform", "win32")
    with pytest.raises(PermissionError):
        publish_dir(_staged(tmp_path), tmp_path / "run")
    assert len(calls) == len(fs._WINDOWS_RENAME_DELAYS) + 1

    calls.clear()
    monkeypatch.setattr(fs.sys, "platform", "linux")
    with pytest.raises(PermissionError):
        publish_dir(tmp_path / "staging", tmp_path / "run")
    assert len(calls) == 1
