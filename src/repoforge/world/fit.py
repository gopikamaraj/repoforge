"""Stage 4: fitting a target repository into the world.

1. Domain: the model picks domain ids from the inventory, given the README's opening and a sample of public names. If
   none fits it may answer ``new``: that is recorded and the fit continues with no capabilities.
2. Capability map at the pin, for each canonical capability of the chosen domain(s):
   * mechanical checks (always run): search terms come from the capability's peer evidence and examples (code-like
     tokens) and its name; a term counts only if it is specific to this capability within its domain. The checks are
     public-name, parameter, source-grep (word match) and docs-mention, each recorded with its hit count;
   * the model's verdict (``full`` / ``partial`` / ``absent``) and the code symbols it cites, by id, from a list of the
     symbols that overlap the capability most;
   * ``full``/``partial`` needs a cited symbol that exists in the study; ``absent`` needs every mechanical check to
     find nothing. When the two disagree the mechanical result wins and the disagreement is counted:
     model present + no mechanical hit -> absent; model absent + a code hit -> partial (the hit is the evidence);
     model absent + only a docs hit -> undetermined (no edge).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.world.adapters import Study, git_show
from repoforge.world.llm import WorldModel
from repoforge.world.schema import AbsenceCheck, Capability, CodeEvidence, short_hash

CODE_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:[A-Z][a-z0-9]+)+|[a-z][a-z0-9]*(?:_[a-z0-9]+)+|\.[a-z][A-Za-z0-9]{2,}\(|"
                        r"`([^`]{3,40})`")
GENERIC = set("""string str int integer float number bool boolean list dict object array value values type types true false
none null undefined name names option options argument arguments param params parameter parameters default
error errors parse parser schema field fields input output return returns self this new get set add call function
command commands main print string_ data json text key keys item items len length min max""".split())


def split_ident(s: str) -> list[str]:
    s = s.strip(".(`")
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s).lower().replace("-", "_").split("_")
    return [p for p in parts if p]


def norm(s: str) -> str:
    return "".join(split_ident(s))


def peer_terms(cap: Capability, quotes: list[str]) -> set[str]:
    """The normalised terms that come from peer evidence (identifiers in the examples and quotes), not from the
    capability's own name."""
    return {norm(t) for t in terms_for(cap, quotes, names=False)}


def terms_for(cap: Capability, quotes: list[str], names: bool = True) -> list[str]:
    """Code-like identifiers from the examples and quotes (peers' names), and two-word name phrases."""
    found: list[str] = []
    for text in [x.input for x in cap.examples] + quotes:
        for m in CODE_TOKEN.finditer(text):
            tok = (m.group(1) or m.group(0)).strip(".(` ")
            for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", tok):
                if norm(t) and norm(t) not in GENERIC and len(norm(t)) >= 4:
                    found.append(t)
    words = [w for w in re.findall(r"[a-z]+", cap.name.lower()) if len(w) > 2 and w not in
             {"the", "and", "for", "with", "from", "into", "value", "values"}]
    for a, b in zip(words, words[1:]) if names else []:
        found.append(f"{a}_{b}")
    out, seen = [], set()
    for t in found:
        if norm(t) not in seen and norm(t) not in GENERIC:
            seen.add(norm(t))
            out.append(t)
    return out[:12]


@dataclass
class Target:
    name: str
    repo: Path
    pin: str
    study: Study
    source_text: dict[str, str] = field(default_factory=dict)
    doc_text: dict[str, str] = field(default_factory=dict)

    def load_text(self) -> None:
        for f in self.study.source_files:
            t = git_show(self.repo, self.pin, f)
            if t is not None:
                self.source_text[f] = t
        for f in self.study.doc_files:
            t = git_show(self.repo, self.pin, f)
            if t is not None and len(t) < 600_000:
                self.doc_text[f] = t


def mechanical(target: Target, terms: list[str], specific: set[str]) -> list[AbsenceCheck]:
    use = [t for t in terms if norm(t) in specific]
    sym_names = [(s.id, norm(s.qualname.split(".")[-1])) for s in target.study.symbols]
    params = [(s.id, norm(p)) for s in target.study.symbols for p in s.params]
    checks = []
    for t in use:
        n = norm(t)
        hits = sorted({sid for sid, sn in sym_names if sn == n})
        checks.append(AbsenceCheck(check="public-name", pattern=t, hits=len(hits), where=hits[:5]))
        ph = sorted({sid for sid, pn in params if pn == n})
        checks.append(AbsenceCheck(check="parameter", pattern=t, hits=len(ph), where=ph[:5]))
        variants = {t, "_".join(split_ident(t))}
        rx = re.compile(r"\b(?:" + "|".join(re.escape(v) for v in sorted(variants)) + r")\b", re.I)
        gh = sorted(f for f, txt in target.source_text.items() if rx.search(txt))
        checks.append(AbsenceCheck(check="source-grep", pattern=rx.pattern, hits=len(gh), where=gh[:5]))
        phrase = " ".join(split_ident(t))
        rxd = re.compile(r"\b(?:" + "|".join(re.escape(v) for v in sorted(variants | {phrase})) + r")\b", re.I)
        dh = sorted(f for f, txt in target.doc_text.items() if rxd.search(txt))
        checks.append(AbsenceCheck(check="docs-mention", pattern=rxd.pattern, hits=len(dh), where=dh[:5]))
    return checks


def candidates(target: Target, cap: Capability, terms: list[str], k: int = 10) -> list[dict[str, str]]:
    want = Counter()
    for w in re.findall(r"[a-z]{3,}", (cap.name + " " + cap.rule.when + " " + cap.rule.then).lower()):
        want[w] += 1
    for t in terms:
        for p in split_ident(t):
            want[p] += 2
    scored = []
    for s in target.study.symbols:
        toks = set(split_ident(s.qualname.replace(".", "_"))) | {p for x in s.params for p in split_ident(x)}
        toks |= set(re.findall(r"[a-z]{3,}", s.doc.lower()))
        sc = sum(v for w, v in want.items() if w in toks)
        if sc:
            scored.append((-sc, s.id))
    return [{"id": sid} for _, sid in sorted(scored)[:k]]


SYSTEM = ("You judge whether a library has a behaviour, from its public API listing. Answer with one JSON object "
          "that matches the schema, nothing else. Cite only symbol ids from the lists. 'full': the library offers "
          "the behaviour as stated; 'partial': it offers part of it or only through a workaround; 'absent': the "
          "listed symbols do not offer it.")


def ask_batch(m: WorldModel, tname: str, items: list[tuple[Capability, list[dict[str, str]]]],
              sym: dict[str, Any], tag: str) -> tuple[dict[str, dict[str, Any]], int]:
    blocks, props = [], {}
    for i, (cap, cands) in enumerate(items):
        lines = []
        for c in cands:
            s = sym[c["id"]]
            lines.append(f"  {c['id']}: {s.kind} {s.qualname}({', '.join(s.params[:8])}) {s.doc[:90]}")
        blocks.append(f"[{cap.id}] {cap.name}: given {cap.rule.given}; when {cap.rule.when}; then {cap.rule.then}\n"
                      f"  example: {cap.examples[0].input} -> {cap.examples[0].outcome}\n"
                      "  candidate symbols:\n" + ("\n".join(lines) or "  (none)"))
        ids = [c["id"] for c in cands] or ["-"]
        props[cap.id] = {"type": "object", "required": ["status", "symbols"], "additionalProperties": False,
                         "properties": {"status": {"type": "string", "enum": ["full", "partial", "absent"]},
                                        "symbols": {"type": "array", "maxItems": 3,
                                                    "items": {"type": "string", "enum": ids}}}}
    schema = {"type": "object", "required": sorted(props), "additionalProperties": False, "properties": props}
    prompt = (f"Library: {tname}. For each behaviour below, does the library have it? Cite the symbols that "
              f"implement it (none when absent).\n\n" + "\n\n".join(blocks))

    def check(d: Any) -> str | None:
        for cid, p in props.items():
            v = d.get(cid)
            if not isinstance(v, dict):
                return f"missing {cid}"
            allowed = set(p["properties"]["symbols"]["items"]["enum"])
            bad = [x for x in v.get("symbols", []) if x not in allowed]
            if bad:
                return f"unknown symbol ids {bad[:3]}"
        return None

    ans = m.ask(stage="s4", purpose=f"fit:{tname}:{tag}", system=SYSTEM, prompt=prompt, schema=schema, check=check,
                max_tokens=200 + 120 * len(items))
    bad = (ans.tries - 1) if ans.ok else ans.tries
    return (ans.data if ans.ok else {}), bad


def decide(model_status: str | None, model_syms: list[str], checks: list[AbsenceCheck],
           study_ids: set[str], peer: set[str] | None = None) -> tuple[str, list[str], bool]:
    """(status, code symbol ids, disagreement). status in full/partial/absent/undetermined.

    ``peer``: the normalised terms that come from peer evidence. ``absent`` needs at least one of them among the
    checked terms: a name the capability's own wording suggests proves nothing by its absence (WC-D10)."""
    if peer is not None and not any(norm(c.pattern) in peer for c in checks if c.check == "public-name"):
        peer_checked = False
    else:
        peer_checked = True
    code_hits = [w for c in checks if c.check in ("public-name", "parameter") for w in c.where]
    grep_hit = any(c.hits for c in checks if c.check == "source-grep")
    docs_hit = any(c.hits for c in checks if c.check == "docs-mention")
    mech_present = bool(code_hits) or grep_hit or docs_hit
    syms = [s for s in model_syms if s in study_ids]
    if model_status in ("full", "partial") and syms:
        if mech_present or not checks or not peer_checked:  # no mechanical result to set against the verdict
            return model_status, syms, False
        return "absent", [], True
    if model_status in ("full", "partial") and not syms:  # a verdict with no symbol cannot stand
        if code_hits:
            return "partial", sorted(set(code_hits))[:3], True
        return ("undetermined", [], True) if mech_present else ("absent", [], True)
    # the model says absent (or gave no answer)
    if not checks:  # nothing specific to search for: absence cannot be shown mechanically
        return "undetermined", [], False
    if not peer_checked and not code_hits and not grep_hit and not docs_hit:
        return "undetermined", [], False
    if code_hits:
        return "partial", sorted(set(code_hits))[:3], model_status is not None
    if grep_hit or docs_hit:
        return "undetermined", [], model_status is not None
    return ("absent", [], False) if peer_checked else ("undetermined", [], False)


def code_evidence(target: Target, sid: str) -> CodeEvidence:
    f, q = sid.split("::", 1)
    return CodeEvidence(id="ev:" + short_hash(target.name, target.pin, sid), repo=target.name, pin=target.pin, file=f,
                        symbol=q)
