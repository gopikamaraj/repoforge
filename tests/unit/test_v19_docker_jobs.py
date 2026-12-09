"""v1.9 V19-D22: the Docker-job limit is opt-in; unset means the old rule (no other container)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repoforge.irloop import stages as ST


def test_default_is_one_job(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REPOFORGE_DOCKER_JOBS", raising=False)
    assert ST.docker_jobs() == 1
    monkeypatch.setenv("REPOFORGE_DOCKER_JOBS", "x")
    assert ST.docker_jobs() == 1
    monkeypatch.setenv("REPOFORGE_DOCKER_JOBS", "0")
    assert ST.docker_jobs() == 1


@pytest.mark.parametrize(("jobs", "running", "starts"), [("1", [], True), ("1", ["a"], False), ("2", ["a"], True),
                                                         ("2", ["a", "b"], False)])
def test_wait_lets_a_job_start_below_the_limit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, jobs: str,
                                                running: list[str], starts: bool) -> None:
    monkeypatch.setenv("REPOFORGE_DOCKER_JOBS", jobs)
    monkeypatch.setattr(ST, "containers", lambda: running)
    monkeypatch.setattr(ST, "free_gb", lambda: 8.0)
    if starts:
        ST.wait_for_docker(tmp_path / "w.log", max_wait_s=0)
    else:
        monkeypatch.setattr(ST.time, "sleep", lambda _s: None)
        with pytest.raises(RuntimeError):
            ST.wait_for_docker(tmp_path / "w.log", max_wait_s=0)
