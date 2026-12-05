"""Novelty and contamination checks for drafted contracts (STEP3 §2.2).

A spec draft lists the public names it adds, in one of three forms:
  * ``pkg.Name``: a new top-level export (class, function or constant);
  * ``pkg.Class.member``: a new method or attribute of an existing class;
  * ``pkg.Callable(param=)``: a new keyword parameter of an existing class or function.

**Novelty:** none of them may exist at the pin (checked against ``study.json``'s index).
**Contamination:** each new identifier is searched for in the upstream history after the pin with
git's pickaxe (``git log -S``) over the upstream ref and every other remote branch, and in every tag
not contained in the pin. A hit means the real project added (or tried) the same thing later: the
draft is a leaked answer and is flagged ``upstream_later``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.generation.study import git
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)

_EXPORT = re.compile(r"^(?P<pkg>[A-Za-z_]\w*)\.(?P<name>[A-Za-z_]\w*)$")
_MEMBER = re.compile(r"^(?P<pkg>[A-Za-z_]\w*)\.(?P<owner>[A-Za-z_]\w*)\.(?P<name>[A-Za-z_]\w*)$")
_PARAM = re.compile(r"^(?P<pkg>[A-Za-z_]\w*)\.(?P<owner>[A-Za-z_]\w*)\((?P<name>[A-Za-z_]\w*)=\)$")
_MPARAM = re.compile(
    r"^(?P<pkg>[A-Za-z_]\w*)\.(?P<owner>[A-Za-z_]\w*)\.(?P<method>[A-Za-z_]\w*)\((?P<name>[A-Za-z_]\w*)=\)$")


@dataclass
class NoveltyResult:
    problems: list[str] = field(default_factory=list)  # malformed names or names that exist at the pin
    upstream_later: list[dict[str, Any]] = field(default_factory=list)  # identifier -> upstream commits
    identifiers: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems and not self.upstream_later


def _inherited(idx: dict[str, Any], owner: str, key: str) -> list[str]:
    """``key`` (init_params or members) of a class and its in-repository base classes."""
    out: list[str] = []
    seen: set[str] = set()
    todo = [owner]
    while todo:
        c = todo.pop()
        if c in seen or c not in idx["classes"]:
            continue
        seen.add(c)
        out += idx["classes"][c].get(key, [])
        todo += idx["classes"][c].get("bases", [])
    return out


def check_names(names: list[str], study: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (problems, identifiers to search upstream)."""
    idx = study["index"]
    module = study["module"]
    problems: list[str] = []
    idents: list[str] = []
    if not names:
        problems.append("the draft lists no new public names (new_public_names is empty)")
    submodules = {m.split(".", 1)[1].split(".")[0] for m in study["api"] if "." in m}
    for raw in names:
        n = raw.strip()
        parts = n.split(".")
        if len(parts) > 2 and parts[0] == module and parts[1] in submodules:
            n = ".".join([parts[0], *parts[2:]])  # 'pkg.sub.Class...' -> 'pkg.Class...'
        if m := _MPARAM.match(n):
            owner, meth, name = m["owner"], m["method"], m["name"]
            cls = idx["classes"].get(owner)
            mparams = None
            if cls is not None:
                todo, seen = [owner], set()
                while todo and mparams is None:
                    c = todo.pop()
                    if c in seen or c not in idx["classes"]:
                        continue
                    seen.add(c)
                    mparams = idx["classes"][c].get("method_params", {}).get(meth)
                    todo += idx["classes"][c].get("bases", [])
            if m["pkg"] != module:
                problems.append(f"{n}: must start with '{module}.'")
            elif mparams is None:
                problems.append(f"{n}: {owner}.{meth} is not an existing public method")
            elif name in mparams:
                problems.append(f"{n}: {owner}.{meth} already has a parameter named {name!r} at the pin")
            idents.append(name)
            continue
        if m := _PARAM.match(n):
            owner, name = m["owner"], m["name"]
            if m["pkg"] != module:
                problems.append(f"{n}: must start with '{module}.'")
                continue
            params = _inherited(idx, owner, "init_params") if owner in idx["classes"] else (
                idx["functions"].get(owner, {}).get("params"))
            if params is None:
                problems.append(f"{n}: {owner} is not an existing public class or function, so it cannot gain a "
                                "parameter; list a new export as '{module}.Name' instead")
            elif name in params:
                problems.append(f"{n}: {owner} already has a parameter named {name!r} at the pin")
            idents.append(name)
        elif m := _MEMBER.match(n):
            owner, name = m["owner"], m["name"]
            if m["pkg"] != module:
                problems.append(f"{n}: must start with '{module}.'")
                continue
            cls = idx["classes"].get(owner)
            if cls is None and owner not in idx["exports"]:
                problems.append(f"{n}: {owner} is not an existing public class")
            elif cls is not None and name in _inherited(idx, owner, "members"):
                problems.append(f"{n}: {owner}.{name} already exists at the pin")
            idents.append(name)
        elif m := _EXPORT.match(n):
            name = m["name"]
            if m["pkg"] != module:
                problems.append(f"{n}: must start with '{module}.'")
                continue
            if name in idx["exports"] or name in idx["classes"] or name in idx["functions"]:
                problems.append(f"{n}: {name} already exists at the pin")
            idents.append(name)
        else:
            problems.append(f"{n}: not one of the forms '{module}.Name', '{module}.Class.member', "
                            f"'{module}.Callable(param=)'")
    return problems, sorted(set(idents))


def _owned_hit(diff: str, identifier: str, owner: str) -> bool:
    """The word changes inside a hunk of the owner (git's '@@ ... def owner' header) or on a line that
    names the owner: a new parameter 'file' of confirm() is not 'file' anywhere in the project."""
    word = re.compile(rf"\b{re.escape(identifier)}\b")
    own = re.compile(rf"\b{re.escape(owner)}\b")
    in_owner = False
    for line in diff.splitlines():
        if line.startswith("@@"):
            in_owner = bool(own.search(line.split("@@")[-1]))
            continue
        if line[:1] in "+-" and not line.startswith(("+++", "---")) and word.search(line):
            if in_owner or own.search(line):
                return True
    return False


def upstream_hits(clone: Path, commit: str, upstream_ref: str, identifier: str,
                  owner: str | None = None) -> list[str]:
    """Commits after the pin, on any remote branch or later tag, that add or remove ``identifier``;
    with ``owner`` (a new parameter's function or method), only where that owner changes."""
    refs = {r.strip() for r in git(clone, "for-each-ref", "--format=%(refname)", "refs/remotes").splitlines()
            if r.strip() and not r.strip().endswith("/HEAD")}
    later_tags = set(git(clone, "tag", "--no-contains", commit).split()) - set(git(clone, "tag", "--merged", commit).split())
    targets = sorted({upstream_ref, *refs, *(f"refs/tags/{t}" for t in later_tags)})
    out = git(clone, "log", "--format=%h %as %s", f"-S{identifier}", "--no-merges", *targets, "--not", commit, "--")
    word = re.compile(rf"^[+-](?![+-]).*\b{re.escape(identifier)}\b", re.MULTILINE)
    hits = []
    for line in (ln for ln in out.splitlines() if ln.strip()):
        # -S matches substrings ("slug" in "slugify"); keep commits whose diff has the whole word
        diff = git(clone, "show", "--format=", line.split()[0])
        if word.search(diff) and (owner is None or _owned_hit(diff, identifier, owner)):
            hits.append(line)
    return hits


def check(names: list[str], study: dict[str, Any], clone: Path, upstream_ref: str) -> NoveltyResult:
    problems, idents = check_names(names, study)
    res = NoveltyResult(problems=problems, identifiers=idents)
    owners: dict[str, str] = {}
    for raw in names:
        head, paren, params = raw.strip().partition("(")
        if paren:  # 'pkg.f(p=)' / 'pkg.Class.meth(p=)': the identifier is a parameter of that owner
            for p in params.rstrip(")").split(","):
                if p.strip():
                    owners[p.strip().rstrip("=")] = head.split(".")[-1]
    for ident in idents:
        hits = upstream_hits(clone, study["commit"], upstream_ref, ident, owners.get(ident))
        if hits:
            res.upstream_later.append({"identifier": ident, "commits": hits[:10]})
    capture.decision("idea.novelty", candidates=[{"identifier": i, "owner": owners.get(i),
                                                   "upstream_commits": next((u["commits"] for u in res.upstream_later
                                                                             if u["identifier"] == i), []),
                                                   "verdict": "contaminated (upstream did it)" if any(
                                                       u["identifier"] == i for u in res.upstream_later) else "new"}
                                                  for i in idents],
                     chosen=None, why="novelty at the pin: " + ("; ".join(problems) if problems else "no clash")
                     + f"; contamination: upstream history after the pin ({upstream_ref}, remote branches, later tags)",
                     names=names)
    return res
