"""No secret may be committed (STEP3_PROMPT §1.0.3).

Scans every file git would commit (tracked, plus untracked files that are not ignored):
  * no ``.env`` / ``.env.*`` file except ``.env.example``;
  * no value shaped like a provider key;
  * no value from the local ``.env`` (if one exists), including the Ollama tunnel host.
Failures name the file and the pattern or key name, never the secret value itself.
Compressed archives (Harbor job ``.tar.gz``) are not unpacked.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]

KEY_SHAPES = {
    "anthropic key": re.compile(rb"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "google api key": re.compile(rb"AIza[0-9A-Za-z_\-]{35}"),
    "openai-style key": re.compile(rb"sk-(?:proj-)?[A-Za-z0-9]{40,}"),
    "github token": re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
    "cloudflare access client id": re.compile(rb"[0-9a-f]{32}\.access\b"),
    "aws access key": re.compile(rb"AKIA[0-9A-Z]{16}"),
}
SKIP_SUFFIXES = (".tar.gz", ".tgz", ".gz", ".zip", ".png", ".jpg")


def _committable() -> list[str]:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p and (ROOT / p).is_file()]


def test_no_env_file_is_committable() -> None:
    bad = [p for p in _committable() if re.fullmatch(r"\.env(\..+)?", Path(p).name) and Path(p).name != ".env.example"]
    assert not bad, f".env files would be committed: {bad}"


def test_env_is_ignored_by_git_and_docker() -> None:
    for name in (".env", ".env.local"):
        probe = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT)
        assert probe.returncode == 0, f"{name} must be git-ignored"
    assert subprocess.run(["git", "check-ignore", "-q", ".env.example"], cwd=ROOT).returncode == 1
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in lines and ".env.*" in lines


def test_no_key_shaped_values_in_committable_files() -> None:
    hits = []
    for rel in _committable():
        if rel.endswith(SKIP_SUFFIXES):
            continue
        data = (ROOT / rel).read_bytes()
        hits += [f"{rel}: {name}" for name, rx in KEY_SHAPES.items() if rx.search(data)]
    assert not hits, f"key-shaped values found: {hits}"


def test_no_local_env_value_in_committable_files() -> None:
    env = ROOT / ".env"
    if not env.is_file():
        pytest.skip("no local .env")
    from dotenv import dotenv_values
    secret_keys = ("KEY", "SECRET", "CLIENT_ID", "OLLAMA_BASE_URL")
    needles: dict[str, bytes] = {}
    for key, value in dotenv_values(env).items():
        if not value or not any(s in key for s in secret_keys):
            continue
        needles[key] = value.encode()
        if key == "OLLAMA_BASE_URL" and urlsplit(value).hostname:
            needles[key + " (host)"] = urlsplit(value).hostname.encode()
    needles = {k: v for k, v in needles.items() if len(v) >= 8 and b"<" not in v}
    hits = []
    for rel in _committable():
        if rel.endswith(SKIP_SUFFIXES):
            continue
        data = (ROOT / rel).read_bytes()
        hits += [f"{rel}: value of {k}" for k, v in needles.items() if v in data]
    assert not hits, f"values from .env found in committable files: {hits}"
