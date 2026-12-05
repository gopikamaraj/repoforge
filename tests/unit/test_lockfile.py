"""The lockfiles pin, with hashes, every dependency ``pyproject.toml`` declares (v1.8.1)."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;\\]+)")


def _name(spec: str) -> str:
    return re.sub(r"[-_.]+", "-", re.match(r"[A-Za-z0-9._-]+", spec).group(0)).lower()


def _locked(filename: str) -> dict[str, tuple[str, int]]:
    """name -> (version, number of hashes)."""
    out: dict[str, list] = {}
    current = None
    for line in (ROOT / filename).read_text(encoding="utf-8").splitlines():
        m = PIN.match(line)
        if m:
            current = _name(m.group(1))
            out[current] = [m.group(2), 0]
        if current:
            out[current][1] += line.count("--hash=sha256:")
    return {k: (v[0], v[1]) for k, v in out.items()}


def _project() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_main_lock_covers_runtime_dev_and_build_dependencies() -> None:
    data = _project()
    wanted = (data["project"]["dependencies"] + data["project"]["optional-dependencies"]["dev"]
              + data["build-system"]["requires"])
    missing = {_name(s) for s in wanted} - set(_locked("requirements.lock"))
    assert not missing, f"not in requirements.lock: {sorted(missing)}"


def test_every_optional_group_is_locked() -> None:
    locked = set(_locked("requirements.lock")) | set(_locked("requirements-screenshots.lock"))
    for group, specs in _project()["project"]["optional-dependencies"].items():
        missing = {_name(s) for s in specs} - locked
        assert not missing, f"group {group} not locked: {sorted(missing)}"


def test_every_entry_is_exact_and_hashed() -> None:
    for filename in ("requirements.lock", "requirements-screenshots.lock"):
        entries = _locked(filename)
        assert entries, filename
        assert not [n for n, (_, hashes) in entries.items() if not hashes], filename
        for line in (ROOT / filename).read_text(encoding="utf-8").splitlines():
            if line and not line.startswith((" ", "#")):
                assert PIN.match(line), f"{filename}: not an exact pin: {line}"
