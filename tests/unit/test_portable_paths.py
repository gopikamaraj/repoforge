"""Records that may be published store paths relative to the working folder, so no user's home folder leaks."""

from __future__ import annotations

from pathlib import Path

from repoforge.core.fs import portable_path
from repoforge.packaging.validate import _contract_dir


def test_a_path_inside_the_working_folder_is_relative(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "contracts" / "x").mkdir(parents=True)
    assert portable_path(tmp_path / "contracts" / "x") == "contracts/x"
    assert portable_path(Path("contracts/x")) == "contracts/x"


def test_a_path_outside_the_working_folder_stays_absolute(tmp_path, monkeypatch) -> None:
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    out = portable_path(tmp_path / "elsewhere")
    assert Path(out).is_absolute()


def test_a_relative_contract_folder_is_found_from_the_working_folder_or_above_the_package(tmp_path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    (repo / "contracts" / "c1").mkdir(parents=True)
    (repo / "contracts" / "c1" / "contract.toml").write_text("", encoding="utf-8")
    pkg = repo / "tasks" / "factory" / "click-c1"
    pkg.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)  # not the repository: found by walking up from the package
    assert _contract_dir("contracts/c1", pkg) == repo / "contracts" / "c1"
    monkeypatch.chdir(repo)
    assert _contract_dir("contracts/c1", pkg) == Path.cwd() / "contracts" / "c1"
    assert _contract_dir((repo / "contracts" / "c1").as_posix(), pkg) == repo / "contracts" / "c1"
