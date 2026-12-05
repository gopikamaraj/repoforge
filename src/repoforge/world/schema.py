"""The world graph: nodes, edges, a validator and a deterministic serialiser.

Nodes: Domain, Application, Capability, Evidence, Scenario. Edges: has / lacks (application -> capability, with
evidence and a status), refines and conflicts-with (capability -> capability), motivates (scenario -> capability) and
maps-to (capability -> an IR shape). Ids are derived from canonical names (``make_id``), never from run order, so the
same content always gets the same id. ``dump`` writes one sorted JSON file per kind; two dumps of the same graph are
byte-identical.

Nothing here names a domain, a library or a repository.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["full", "partial", "absent"]


def slug(text: str) -> str:
    # language names: "c++" and "c#" must not both collapse to "c"
    text = text.replace("++", "pp").replace("#", "sharp")
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t or "x"


def short_hash(*parts: str, n: int = 10) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:n]


def make_id(kind: str, *parts: str) -> str:
    """``dom:<slug>``, ``app:<lang>:<slug>``, ``cap:<domain>:<slug>``; evidence and scenarios hash their content."""
    return kind + ":" + ":".join(slug(p) for p in parts)


class _Node(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False)


class Domain(_Node):
    id: str
    name: str
    description: str  # one paragraph


class Application(_Node):
    id: str
    name: str
    domain_ids: list[str] = Field(min_length=1)
    language: str
    repo_url: str
    docs_urls: list[str] = Field(default_factory=list)
    licence: str
    version: str  # tag or commit fetched
    package: str | None = None  # registry name, when there is one


class Example(_Node):
    input: str  # a literal input
    outcome: str  # the literal expected outcome


class Rule(_Node):
    given: str
    when: str
    then: str


class Capability(_Node):
    id: str
    domain_id: str
    name: str
    description: str = ""
    family: str = ""  # a coarse grouping used for spread (code-derived)
    rule: Rule
    examples: list[Example] = Field(min_length=2)
    effect_tags: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)  # the per-application capability ids merged into this one


class CodeEvidence(_Node):
    kind: Literal["code"] = "code"
    id: str
    repo: str
    pin: str
    file: str
    symbol: str


class DocsEvidence(_Node):
    kind: Literal["docs"] = "docs"
    id: str
    cache_entry: str  # the cache-index key
    excerpt: str  # copied exactly from the cached text
    offset: int = Field(ge=0)  # character offset of the excerpt in the cached text
    date: str | None = None  # a date the cached source shows, when it shows one


Evidence = CodeEvidence | DocsEvidence


class Scenario(_Node):
    id: str
    capability_id: str
    text: str  # 2-4 sentences: who wants the capability and why
    evidence_ids: list[str] = Field(default_factory=list)

    @field_validator("text")
    @classmethod
    def _sentences(cls, v: str) -> str:
        n = len([s for s in re.split(r"(?<=[.!?])\s+", v.strip()) if s])
        if not 2 <= n <= 4:
            raise ValueError(f"a scenario has 2-4 sentences, not {n}")
        return v


class AbsenceCheck(_Node):
    check: str  # e.g. public-name, keyword, parameter, docs-mention
    pattern: str
    hits: int
    where: list[str] = Field(default_factory=list)


class Has(_Node):
    kind: Literal["has"] = "has"
    application: str
    capability: str
    status: Literal["full", "partial"]
    evidence_ids: list[str] = Field(default_factory=list)


class Lacks(_Node):
    kind: Literal["lacks"] = "lacks"
    application: str
    capability: str
    status: Literal["absent"] = "absent"
    evidence_ids: list[str] = Field(default_factory=list)
    checks: list[AbsenceCheck] = Field(default_factory=list)


class Refines(_Node):
    kind: Literal["refines"] = "refines"
    capability: str
    parent: str


class ConflictsWith(_Node):
    kind: Literal["conflicts-with"] = "conflicts-with"
    capability: str
    other: str


class Motivates(_Node):
    kind: Literal["motivates"] = "motivates"
    scenario: str
    capability: str


class MapsTo(_Node):
    kind: Literal["maps-to"] = "maps-to"
    capability: str
    ir_shape: str  # an id of an accepted mapping (Stage 7)
    ops: list[str] = Field(default_factory=list)


Edge = Has | Lacks | Refines | ConflictsWith | Motivates | MapsTo


class WorldGraph(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domains: list[Domain] = Field(default_factory=list)
    applications: list[Application] = Field(default_factory=list)
    capabilities: list[Capability] = Field(default_factory=list)
    evidence: list[CodeEvidence | DocsEvidence] = Field(default_factory=list)
    scenarios: list[Scenario] = Field(default_factory=list)
    edges: list[Has | Lacks | Refines | ConflictsWith | Motivates | MapsTo] = Field(default_factory=list)

    # -- deterministic serialisation ----------------------------------------------------------------------
    def sorted(self) -> "WorldGraph":
        def ekey(e: Any) -> tuple:
            d = e.model_dump()
            return (d["kind"], json.dumps(d, sort_keys=True))

        return WorldGraph(domains=sorted(self.domains, key=lambda x: x.id),
                          applications=sorted(self.applications, key=lambda x: x.id),
                          capabilities=sorted(self.capabilities, key=lambda x: x.id),
                          evidence=sorted(self.evidence, key=lambda x: x.id),
                          scenarios=sorted(self.scenarios, key=lambda x: x.id),
                          edges=sorted(self.edges, key=ekey))

    def dump(self, out: Path) -> list[Path]:
        out.mkdir(parents=True, exist_ok=True)
        g = self.sorted()
        written = []
        for name in ("domains", "applications", "capabilities", "evidence", "scenarios", "edges"):
            p = out / f"{name}.json"
            p.write_text(canonical_json([x.model_dump() for x in getattr(g, name)]), encoding="utf-8", newline="\n")
            written.append(p)
        return written

    @classmethod
    def load(cls, src: Path) -> "WorldGraph":
        parts = {}
        for name in ("domains", "applications", "capabilities", "evidence", "scenarios", "edges"):
            p = src / f"{name}.json"
            parts[name] = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
        return cls.model_validate(parts)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


# -- the validator ------------------------------------------------------------------------------------------

def validate(g: WorldGraph, *, ids_from_names: bool = True) -> list[str]:
    """Every problem found, as text; an empty list means the graph is valid."""
    errs: list[str] = []
    seen: dict[str, str] = {}
    for kind in ("domains", "applications", "capabilities", "evidence", "scenarios"):
        for n in getattr(g, kind):
            if n.id in seen:
                errs.append(f"duplicate id {n.id} ({seen[n.id]} and {kind})")
            seen[n.id] = kind
    doms = {d.id for d in g.domains}
    apps = {a.id for a in g.applications}
    caps = {c.id for c in g.capabilities}
    evs = {e.id for e in g.evidence}
    scns = {s.id for s in g.scenarios}
    for a in g.applications:
        for d in a.domain_ids:
            if d not in doms:
                errs.append(f"application {a.id}: unknown domain {d}")
        if ids_from_names and a.id != make_id("app", a.language, a.name):
            errs.append(f"application {a.id}: id is not derived from its name ({make_id('app', a.language, a.name)})")
    for d in g.domains:
        if ids_from_names and d.id != make_id("dom", d.name):
            errs.append(f"domain {d.id}: id is not derived from its name ({make_id('dom', d.name)})")
    for c in g.capabilities:
        if c.domain_id not in doms:
            errs.append(f"capability {c.id}: unknown domain {c.domain_id}")
        if len(c.examples) < 2:
            errs.append(f"capability {c.id}: fewer than 2 examples")
        if not (c.rule.given.strip() and c.rule.when.strip() and c.rule.then.strip()):
            errs.append(f"capability {c.id}: incomplete rule form")
        if ids_from_names and c.id != make_id("cap", c.domain_id.removeprefix("dom:"), c.name):
            errs.append(f"capability {c.id}: id is not derived from its name")
    for s in g.scenarios:
        if s.capability_id not in caps:
            errs.append(f"scenario {s.id}: unknown capability {s.capability_id}")
        for e in s.evidence_ids:
            if e not in evs:
                errs.append(f"scenario {s.id}: unknown evidence {e}")
    for e in g.edges:
        if isinstance(e, (Has, Lacks)):
            if e.application not in apps:
                errs.append(f"{e.kind} edge: unknown application {e.application}")
            if e.capability not in caps:
                errs.append(f"{e.kind} edge: unknown capability {e.capability}")
            for x in e.evidence_ids:
                if x not in evs:
                    errs.append(f"{e.kind} edge {e.application}->{e.capability}: unknown evidence {x}")
            if isinstance(e, Has) and not e.evidence_ids:
                errs.append(f"has edge {e.application}->{e.capability}: no evidence")
            if isinstance(e, Lacks) and not e.checks:
                errs.append(f"lacks edge {e.application}->{e.capability}: no absence checks")
        elif isinstance(e, Refines):
            for x in (e.capability, e.parent):
                if x not in caps:
                    errs.append(f"refines edge: unknown capability {x}")
            if e.capability == e.parent:
                errs.append(f"refines edge: {e.capability} refines itself")
        elif isinstance(e, ConflictsWith):
            for x in (e.capability, e.other):
                if x not in caps:
                    errs.append(f"conflicts-with edge: unknown capability {x}")
        elif isinstance(e, Motivates):
            if e.scenario not in scns:
                errs.append(f"motivates edge: unknown scenario {e.scenario}")
            if e.capability not in caps:
                errs.append(f"motivates edge: unknown capability {e.capability}")
        elif isinstance(e, MapsTo):
            if e.capability not in caps:
                errs.append(f"maps-to edge: unknown capability {e.capability}")
    pairs: dict[tuple[str, str], str] = {}
    for e in g.edges:
        if isinstance(e, (Has, Lacks)):
            k = (e.application, e.capability)
            if k in pairs and pairs[k] != e.kind:
                errs.append(f"{k[0]} both has and lacks {k[1]}")
            pairs[k] = e.kind
    return errs
