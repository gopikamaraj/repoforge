"""Stage 1 step 3 fix: a section classifier that keeps user-facing behaviour and drops build, install and contributing
material, with the reason recorded for every dropped section (v1 picked e.g. a CMakeLists.txt as documentation).

Code only: the file's name and kind, the heading, and the share of build words against behaviour words in the text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from repoforge.world import extract as X
from repoforge.world.fetch import CacheIndex

#: files that are never user documentation, whatever their extension
NOT_DOCS = re.compile(r"(^|/)(cmakelists\.txt|makefile|meson\.build|build\.gradle|pom\.xml|setup\.(py|cfg)|"
                      r"requirements[^/]*\.txt|pyproject\.toml|cargo\.toml|package\.json|tox\.ini|"
                      r"[^/]*\.cmake|codeowners|authors[^/]*|contributors[^/]*|notice[^/]*|"
                      r"licen[cs]e[^/]*|copying[^/]*|security\.md|code_of_conduct\.md|contributing\.(md|rst)|"
                      r"changelog[^/]*|changes[^/]*|history[^/]*|news[^/]*|release[-_ ]?notes[^/]*)$", re.I)
NOT_DOC_DIRS = re.compile(r"(^|/)(\.github|ci|scripts|build|cmake|packaging|devtools|tools|benchmarks?|"
                          r"tests?|docs?/(dev|development|internals?|contributing|maintain\w*))/", re.I)
BUILD_HEADINGS = ("install", "build", "compil", "cmake", "make ", "makefile", "packag", "contribut", "develop",
                  "running the tests", "running tests", "testing", "release", "changelog", "change log", "licen",
                  "sponsor", "backers", "credits", "acknowledg", "code of conduct", "security", "funding",
                  "community", "support", "badges", "table of contents", "requirements", "dependencies",
                  "getting the source", "ci ", "continuous integration", "benchmark", "roadmap", "faq")
BUILD_WORDS = ("cmake", "make ", "makefile", "compile", "compiler", "gcc", "clang", "msvc", "pip install",
               "npm install", "yarn add", "cargo build", "cargo add", "go get", "apt-get", "brew install",
               "vcpkg", "conan", "build directory", "-dcmake", "./configure", "pull request", "virtualenv",
               "tox ", "pre-commit", "git clone", "dependencies", "submodule")


@dataclass
class Verdict:
    keep: bool
    label: str  # behaviour | build | install | contributing | meta | not-docs | too-short | low-density
    reason: str


def classify_file(path: str) -> Verdict | None:
    if NOT_DOCS.search(path):
        return Verdict(False, "not-docs", f"file name: {path.rsplit('/', 1)[-1]}")
    if NOT_DOC_DIRS.search("/" + path):
        return Verdict(False, "not-docs", f"directory: {path}")
    return None


def classify(s: X.Section, path: str) -> Verdict:
    f = classify_file(path)
    if f is not None:
        return f
    head = s.heading.lower()
    for h in BUILD_HEADINGS:
        if h in head:
            label = ("install" if "install" in h else "contributing" if "contribut" in h or "develop" in h
                     else "build" if h in ("build", "compil", "cmake", "make ", "makefile", "packag") else "meta")
            return Verdict(False, label, f"heading {s.heading!r} matches {h.strip()!r}")
    t = s.text.lower()
    if len(t) < 300:
        return Verdict(False, "too-short", f"{len(t)} characters")
    build = sum(t.count(w) for w in BUILD_WORDS)
    behaviour = sum(t.count(w) for w in X.BEHAVIOUR_WORDS)
    if build >= 3 and build * 2 >= behaviour:
        return Verdict(False, "build", f"{build} build words against {behaviour} behaviour words")
    score = X.score_section(s)
    if score <= 0:
        return Verdict(False, "low-density", f"behaviour score {score}")
    return Verdict(True, "behaviour", f"behaviour score {score}")


def pick(index: CacheIndex, app: str, k: int) -> tuple[list[X.Section], list[dict[str, Any]]]:
    """The ``k`` most behaviour-dense kept sections of ``app`` (spread over files as in v1), and every section's
    classification (kept and dropped) for the report."""
    secs: list[X.Section] = []
    record: list[dict[str, Any]] = []
    for key in index.for_app(app, "doc"):
        path = index.entries[key]["path"]
        fv = classify_file(path)
        if fv is not None:
            record.append({"section": key, "path": path, "kept": False, "label": fv.label, "reason": fv.reason})
            continue
        for s in X.split_sections(index.read(key), key):
            v = classify(s, path)
            s.score = X.score_section(s) if v.keep else -1.0
            record.append({"section": s.id, "path": path, "heading": s.heading[:80], "kept": v.keep,
                           "label": v.label, "reason": v.reason})
            if v.keep:
                secs.append(s)
    good = sorted(secs, key=lambda s: (-s.score, s.key, s.start))
    chosen: list[X.Section] = []
    per_file: dict[str, int] = {}
    files = {x.key for x in good}
    for s in good:
        if per_file.get(s.key, 0) >= max(2, (k + 1) // 2) and len(files) > 1:
            continue
        chosen.append(s)
        per_file[s.key] = per_file.get(s.key, 0) + 1
        if len(chosen) == k:
            break
    for s in good:
        if len(chosen) >= k:
            break
        if s not in chosen:
            chosen.append(s)
    ids = {s.id for s in chosen}
    for r in record:
        r["read"] = r["section"] in ids
    return sorted(chosen, key=lambda s: (s.key, s.start)), record
