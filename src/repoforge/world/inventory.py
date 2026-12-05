"""Stage 2: the world inventory (domains and applications), built before any target repository is looked at.

The model proposes domains and, per domain, applications (structured objects). Code keeps an application only if
its repository exists on an allowed host, its documentation was fetched into the cache and its licence was recorded;
it keeps a domain only if at least 3 applications qualify. Required members (``required`` in the seed file) go
through exactly the same checks as every other application.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.world import fetch as F
from repoforge.world.llm import Answer, WorldModel
from repoforge.world.schema import Application, Domain, canonical_json, make_id, slug

SYSTEM = ("You help build a catalogue of open-source software libraries. Answer with one JSON object that matches "
          "the schema, nothing else. Name only real, well-known, public projects hosted on GitHub; never invent one. "
          "If unsure whether a project exists, leave it out.")

DOMAIN_SCHEMA = {"type": "object", "required": ["domains"], "additionalProperties": False, "properties": {
    "domains": {"type": "array", "minItems": 8, "maxItems": 14, "items": {
        "type": "object", "required": ["name", "description"], "additionalProperties": False, "properties": {
            "name": {"type": "string", "maxLength": 60}, "description": {"type": "string", "maxLength": 600}}}}}}

APP_SCHEMA = {"type": "object", "required": ["applications"], "additionalProperties": False, "properties": {
    "applications": {"type": "array", "minItems": 4, "maxItems": 9, "items": {
        "type": "object", "required": ["name", "language", "github", "paths"], "additionalProperties": False,
        "properties": {
            "name": {"type": "string", "maxLength": 40},
            "language": {"type": "string", "enum": ["python", "typescript", "javascript", "rust", "go", "java",
                                                    "c++", "c", "c#", "ruby", "php", "kotlin", "swift", "elixir"]},
            "github": {"type": "string", "pattern": "^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"},
            "paths": {"type": "array", "maxItems": 4, "items": {"type": "string", "maxLength": 120}},
        }}}}}


@dataclass
class Seed:
    """The inventory's fixed inputs (``world/seed.json``): the domains that must be present, the applications that
    must be considered (the hackathon repos), and the fallback domain list if the model's list is thin."""

    required_domains: list[str]
    required_apps: list[dict[str, Any]]
    fallback_domains: list[str]
    min_domains: int = 8
    min_outside: int = 5
    apps_min: int = 4
    apps_max: int = 6

    @classmethod
    def load(cls, p: Path) -> "Seed":
        return cls(**json.loads(p.read_text(encoding="utf-8")))


@dataclass
class AppCheck:
    name: str
    language: str
    github: str
    paths: list[str]
    domain: str
    kept: bool = False
    reason: str = ""
    sha: str = ""
    ref: str = ""
    licence: str = ""
    licence_files: list[str] = field(default_factory=list)
    docs: list[str] = field(default_factory=list)
    docs_bytes: int = 0
    source: str = "model"


def _domain_check(required: list[str]):  # noqa: ANN202
    def check(d: Any) -> str | None:
        names = [x.get("name", "") for x in d.get("domains", [])]
        if len({slug(n) for n in names}) != len(names):
            return "duplicate domain names"
        return None

    return check


def _apps_check(d: Any) -> str | None:
    apps = d.get("applications", [])
    if len({a["github"].lower() for a in apps}) != len(apps):
        return "a repository is listed twice"
    return None


def propose_domains(m: WorldModel, seed: Seed) -> Answer:
    prompt = ("List 12 distinct domains of reusable software libraries, where several independent libraries in "
              "different programming languages solve the same problem (for example: " +
              "; ".join(seed.required_domains) + "). Include those three exactly as named. A domain is a problem "
              "area (what the libraries do), not a language or framework. For each, give a one-paragraph description "
              "of the behaviours libraries in it offer.")
    return m.ask(stage="s2", purpose="domains", system=SYSTEM, prompt=prompt, schema=DOMAIN_SCHEMA,
                 check=_domain_check(seed.required_domains), max_tokens=3000)


def propose_apps(m: WorldModel, domain: str, description: str) -> Answer:
    prompt = (f"Domain: {domain}\n{description}\n\nList 8 well-known open-source libraries in this domain, from at "
              "least 3 different programming languages where such libraries exist. For each give its name, its "
              "language, its GitHub repository as owner/name, and `paths`: empty, unless the library is one module "
              "inside a much larger repository (for example a language's standard library), in which case list the "
              "repository paths of its source file or folder and of its documentation file.")
    return m.ask(stage="s2", purpose=f"apps:{slug(domain)}", system=SYSTEM, prompt=prompt, schema=APP_SCHEMA,
                 check=_apps_check, max_tokens=2000)


def _doc_files(root: Path, paths: list[str]) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(root).as_posix()
        name = p.name.lower()
        if p.suffix.lower() in F.DOC_EXTS or name.startswith("readme"):
            if re.match(r"(?i)^(licen[cs]e|copying|changelog|changes|history|news|authors|contributing|"
                        r"code_of_conduct|security|codeowners)", name):
                continue
            if p.stat().st_size > 400_000 or p.stat().st_size < 200:
                continue
            out.append(p)
        elif paths and any(rel == q.strip("/") for q in paths) and p.stat().st_size <= 400_000:
            out.append(p)
    return out


def changelog_files(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if p.is_file() and re.match(r"(?i)^(changelog|changes|history|news)", p.name))


def check_app(a: AppCheck, cache_root: Path, index: F.CacheIndex, refused: list[str]) -> AppCheck:
    url = f"https://github.com/{a.github}"
    try:
        refs = F.ls_remote(url)
    except F.HostRefused:
        refused.append(url)
        a.reason = "host not on the allowlist"
        return a
    if not refs:
        a.reason = "repository not found (git ls-remote failed)"
        return a
    rel = F.latest_release(refs)
    ref = rel[0] if rel else None
    dest = cache_root / "repos" / slug(a.github.replace("/", "--"))
    cl = F.sparse_clone(url, ref, dest, a.paths or None)
    if cl is None:
        a.reason = "clone failed"
        return a
    a.sha, a.ref = cl.sha, (ref or "default-branch")
    lic, used = F.licence_of(dest)
    if not lic:
        a.reason = "no licence file recognised"
        return a
    a.licence, a.licence_files = lic, used
    if a.paths:
        missing = [p for p in a.paths if not (dest / p.strip("/")).exists()]
        if missing:
            a.reason = f"paths not in the repository: {missing}"
            return a
    docs = _doc_files(dest, a.paths)
    if a.paths:  # a module inside a larger repository: only its own paths are its docs
        docs = [d for d in docs if any(d.relative_to(dest).as_posix().startswith(q.strip("/")) for q in a.paths)]
    if not docs:
        a.reason = "no documentation fetched"
        return a
    app_id = make_id("app", a.language, a.name)
    for d in docs + [dest / f for f in used] + changelog_files(dest):
        relp = d.relative_to(dest).as_posix()
        kind = "licence" if d.name in used else ("changelog" if d in changelog_files(dest) else "doc")
        index.add(f"{app_id}@{cl.sha[:12]}/{relp}", url=F.raw_url(url, cl.sha, relp), local=d, app=app_id, path=relp,
                  kind=kind, retrieved=F.today())
    a.docs = [d.relative_to(dest).as_posix() for d in docs]
    a.docs_bytes = sum(d.stat().st_size for d in docs)
    a.kept = True
    return a


def choose_apps(checks: list[AppCheck], lo: int, hi: int) -> list[AppCheck]:
    """Required members first, then round-robin over languages in the model's order, up to ``hi``."""
    ok = [c for c in checks if c.kept]
    out = [c for c in ok if c.source == "required"]
    rest = [c for c in ok if c.source != "required"]
    while rest and len(out) < hi:
        langs = {c.language for c in out}
        pick = next((c for c in rest if c.language not in langs), rest[0])
        out.append(pick)
        rest.remove(pick)
    return out


def write_inventory(path: Path, domains: list[Domain], apps: list[Application]) -> None:
    path.write_text(canonical_json({"domains": [d.model_dump() for d in sorted(domains, key=lambda d: d.id)],
                                    "applications": [a.model_dump() for a in sorted(apps, key=lambda a: a.id)]}),
                    encoding="utf-8", newline="\n")
