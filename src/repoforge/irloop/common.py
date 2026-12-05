"""Paths, repository settings (data, not code) and small helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
RESEARCH = ROOT / "docs" / "research" / "ir-loop"
ACCEPTED = ROOT / "examples" / "ir-loop"


def repo_conf(name: str) -> dict[str, Any]:
    all_ = json.loads((RESEARCH / "repos.json").read_text(encoding="utf-8"))
    if name not in all_:
        raise SystemExit(f"unknown repo {name!r}; known: {sorted(all_)}")
    return {"name": name, **all_[name]}


def sha(data: str | bytes) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False, default=str) + "\n"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def read_json(path: Path | str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))
