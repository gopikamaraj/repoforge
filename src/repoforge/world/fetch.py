"""Stage 2 fetching: the host allowlist, shallow sparse clones into ``world/cache/`` and the committed cache index.

Only Stage 2 calls the network (``git ls-remote`` and ``git clone`` against an allowed host). Every later stage reads
the cache through ``CacheIndex`` and ``read_entry``, so the pipeline reruns offline.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ALLOWED_HOSTS = ("github.com", "raw.githubusercontent.com", "pypi.org", "npmjs.com", "readthedocs.io",
                 "readthedocs.org", "docs.python.org")
DOC_EXTS = (".md", ".rst", ".txt", ".adoc", ".mdx")
# directories never checked out (tests, benchmarks, vendored code, media): they are large and are not docs
SPARSE_EXCLUDE = ("test/", "tests/", "__tests__/", "testdata/", "testing/", "bench/", "benches/", "benchmark/",
                  "benchmarks/", "fuzz/", "third_party/", "thirdparty/", "vendor/", "node_modules/", ".github/",
                  "fixtures/", "assets/", "images/", "img/", "media/", "static/", "data/", "examples/data/")


def host_allowed(url: str) -> bool:
    h = (urlsplit(url).hostname or "").lower()
    return any(h == a or h.endswith("." + a) for a in ALLOWED_HOSTS)


class HostRefused(Exception):
    pass


def _git(args: list[str], cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


_SEMVER = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?$")


def latest_release(refs: dict[str, str]) -> tuple[str, str] | None:
    """The highest stable ``X.Y[.Z]`` tag (an optional ``v`` or a ``<name>@`` prefix allowed), as (tag, sha)."""
    best: tuple[tuple[int, int, int], str, str] | None = None
    for ref, sha in refs.items():
        if not ref.startswith("refs/tags/"):
            continue
        tag = ref.removeprefix("refs/tags/").removesuffix("^{}")
        m = _SEMVER.match(tag.rsplit("@", 1)[-1])
        if not m:
            continue
        key = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
        if best is None or key > best[0] or (key == best[0] and ref.endswith("^{}")):
            best = (key, tag, sha)
    return (best[1], best[2]) if best else None


def ls_remote(repo_url: str) -> dict[str, str] | None:
    if not host_allowed(repo_url):
        raise HostRefused(repo_url)
    r = _git(["ls-remote", repo_url], timeout=120)
    if r.returncode != 0:
        return None
    out = {}
    for line in r.stdout.splitlines():
        if "\t" in line:
            sha, ref = line.split("\t", 1)
            out[ref] = sha
    return out


@dataclass
class Clone:
    path: Path
    ref: str  # tag or branch cloned
    sha: str


def sparse_clone(repo_url: str, ref: str | None, dest: Path, paths: list[str] | None = None) -> Clone | None:
    """A depth-1, blob-less, sparse clone of ``ref`` (tag or branch; None = default branch). ``paths`` limits the
    checkout to those repository paths (a module inside a large repository); otherwise everything except
    ``SPARSE_EXCLUDE``."""
    if not host_allowed(repo_url):
        raise HostRefused(repo_url)
    if (dest / ".git").is_dir():
        sha = _git(["rev-parse", "HEAD"], cwd=dest).stdout.strip()
        return Clone(dest, ref or "HEAD", sha)
    dest.parent.mkdir(parents=True, exist_ok=True)
    args = ["clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout"]
    if ref:
        args += ["--branch", ref]
    r = _git([*args, repo_url, str(dest)], timeout=900)
    if r.returncode != 0:
        return None
    _git(["config", "core.longpaths", "true"], cwd=dest)
    if paths:
        pats = ["/LICENSE*", "/LICENCE*", "/COPYING*", "/README*"] + ["/" + p.strip("/") for p in paths]
    else:
        pats = ["/*"] + ["!" + x for x in SPARSE_EXCLUDE]
    _git(["sparse-checkout", "init", "--no-cone"], cwd=dest)
    (dest / ".git" / "info" / "sparse-checkout").write_text("\n".join(pats) + "\n", encoding="utf-8")
    r = _git(["checkout", "--quiet"], cwd=dest, timeout=1800)
    if r.returncode != 0:
        return None
    sha = _git(["rev-parse", "HEAD"], cwd=dest).stdout.strip()
    return Clone(dest, ref or "HEAD", sha)


# -- licences ----------------------------------------------------------------------------------------------

_LICENCE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Apache-2.0", ("apache license", "version 2.0")),
    ("MPL-2.0", ("mozilla public license", "2.0")),
    ("BSL-1.0", ("boost software license",)),
    ("PSF-2.0", ("python software foundation license",)),
    ("LGPL", ("gnu lesser general public license",)),
    ("GPL", ("gnu general public license",)),
    ("Unlicense", ("this is free and unencumbered software",)),
    ("ISC", ("permission to use, copy, modify, and/or distribute",)),
    ("BSD-3-Clause", ("redistribution and use", "neither the name")),
    ("BSD-3-Clause", ("redistribution and use", "may not be used to endorse")),
    ("BSD-2-Clause", ("redistribution and use",)),
    ("MIT", ("permission is hereby granted, free of charge",)),
    ("Public-Domain", ("public domain",)),
]


def classify_licence(text: str) -> str | None:
    t = " ".join(text.lower().split())
    found = []
    for name, needles in _LICENCE_RULES:
        if all(n in t for n in needles) and name not in found:
            found.append(name)
    if not found:
        return None
    if "BSD-3-Clause" in found and "BSD-2-Clause" in found:
        found.remove("BSD-2-Clause")
    if "LGPL" in found and "GPL" in found:
        found.remove("GPL")
    return " OR ".join(found[:2])


def licence_of(root: Path) -> tuple[str | None, list[str]]:
    files = sorted(p for p in root.iterdir() if p.is_file() and re.match(r"(?i)^(licen[cs]e|copying)", p.name))
    names, used = [], []
    for f in files:
        lic = classify_licence(f.read_text(encoding="utf-8", errors="replace"))
        if lic:
            names.append(lic)
            used.append(f.name)
    if not names:
        return None, []
    merged: list[str] = []
    for n in names:
        for part in n.split(" OR "):
            if part not in merged:
                merged.append(part)
    return " OR ".join(merged), used


# -- the cache index ----------------------------------------------------------------------------------------

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class CacheIndex:
    """``world/cache-index.json``: key -> {url, retrieved, sha256, bytes, app, path, kind}."""

    def __init__(self, path: Path, cache_root: Path) -> None:
        self.path, self.cache_root = path, cache_root
        self.entries: dict[str, dict[str, Any]] = {}
        if path.is_file():
            self.entries = json.loads(path.read_text(encoding="utf-8")).get("entries", {})

    def add(self, key: str, *, url: str, local: Path, app: str, path: str, kind: str, retrieved: str) -> None:
        self.entries[key] = {"url": url, "retrieved": retrieved, "sha256": sha256_file(local),
                             "bytes": local.stat().st_size, "app": app, "path": path, "kind": kind,
                             "local": local.relative_to(self.cache_root).as_posix()}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"schema": "repoforge.world.cache-index/1", "entries": self.entries},
                                        sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")

    def read(self, key: str, *, verify: bool = True) -> str:
        e = self.entries[key]
        p = self.cache_root / e["local"]
        if verify and sha256_file(p) != e["sha256"]:
            raise ValueError(f"cache entry {key} changed on disk (sha256 mismatch)")
        return p.read_bytes().decode("utf-8", errors="replace")

    def for_app(self, app: str, kind: str | None = None) -> list[str]:
        return sorted(k for k, e in self.entries.items() if e["app"] == app and (kind is None or e["kind"] == kind))


def today() -> str:
    return datetime.now(UTC).date().isoformat()


def raw_url(repo_url: str, sha: str, path: str) -> str:
    owner_repo = urlsplit(repo_url).path.strip("/").removesuffix(".git")
    return f"https://raw.githubusercontent.com/{owner_repo}/{sha}/{path}"
