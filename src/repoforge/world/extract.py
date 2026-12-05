"""Stage 3: capability extraction from cached documentation, checked against the cache by code.

Per application, code splits its cached documents into sections and picks the most behaviour-dense ones; the model
reads one section at a time and returns capabilities in a fixed form (name, given/when/then, at least 2 concrete
examples, quotes copied from the section). Code keeps a capability only if

* every quote is found in the cached text (exactly, or after collapsing runs of whitespace, in which case the stored
  excerpt is the exact cached slice, so the excerpt always matches the cache verbatim at its offset);
* every example has a literal input and a literal outcome, with no vague words;
* the rule form is complete.

A dropped capability gets a reason code. The interpretation of the text is the model's; only the quotes are verified.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.world.fetch import CacheIndex
from repoforge.world.llm import WorldModel
from repoforge.world.schema import short_hash, slug

SECTION_MAX = 6000
SECTION_MIN = 600

VAGUE = ("appropriate", "etc", "e.g.", "some value", "something", "various", "relevant", "suitable", "certain",
         "whatever", "and so on", "...", "…", "<value>", "<input>", "accordingly", "as expected", "some input",
         "n/a", "tbd", "and more")
SKIP_HEADINGS = ("install", "contribut", "changelog", "change log", "sponsor", "licen", "badge", "author",
                 "acknowledg", "support", "donat", "backers", "credits", "release notes", "table of contents",
                 "code of conduct", "security", "funding", "community")
BEHAVIOUR_WORDS = ("default", "must", "error", "raise", "invalid", "required", "optional", "return", "when", "if ",
                   "allow", "reject", "validat", "parse", "convert", "value", "argument", "option", "field", "type",
                   "fail", "accept", "only", "otherwise", "unless", "instead")


@dataclass
class Section:
    key: str  # cache key
    start: int
    end: int
    heading: str
    text: str
    score: float = 0.0

    @property
    def id(self) -> str:
        return f"{self.key}#{self.start}"


_MD_HEAD = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_RST_UNDER = re.compile(r"^([=\-~^\"'`#*+_.:])\1{2,}\s*$")


def split_sections(text: str, key: str) -> list[Section]:
    """Split at markdown headings and rst underlined headings; merge small pieces; cut big ones at blank lines."""
    lines = text.splitlines(keepends=True)
    starts: list[tuple[int, str]] = [(0, "(top)")]
    off = 0
    offsets = []
    for ln in lines:
        offsets.append(off)
        off += len(ln)
    in_fence = False
    for i, ln in enumerate(lines):
        s = ln.rstrip("\r\n")
        if s.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _MD_HEAD.match(s)
        if m:
            starts.append((offsets[i], m.group(2).strip()))
        elif i > 0 and _RST_UNDER.match(s) and lines[i - 1].strip() and len(s.strip()) >= len(lines[i - 1].strip()) - 1:
            starts.append((offsets[i - 1], lines[i - 1].strip()))
    starts = sorted(dict(starts).items())
    raw: list[Section] = []
    for j, (st, head) in enumerate(starts):
        en = starts[j + 1][0] if j + 1 < len(starts) else len(text)
        if en > st:
            raw.append(Section(key, st, en, head, text[st:en]))
    merged: list[Section] = []
    for s in raw:
        if merged and len(merged[-1].text) < SECTION_MIN and len(merged[-1].text) + len(s.text) <= SECTION_MAX:
            p = merged[-1]
            merged[-1] = Section(key, p.start, s.end, p.heading if p.heading != "(top)" else s.heading,
                                 text[p.start:s.end])
        else:
            merged.append(s)
    out: list[Section] = []
    for s in merged:
        if len(s.text) <= SECTION_MAX:
            out.append(s)
            continue
        st = s.start
        while st < s.end:
            en = min(st + SECTION_MAX, s.end)
            if en < s.end:
                cut = text.rfind("\n\n", st + SECTION_MIN, en)
                en = cut + 2 if cut > 0 else en
            out.append(Section(key, st, en, s.heading, text[st:en]))
            st = en
    return [s for s in out if s.text.strip()]


def score_section(s: Section) -> float:
    t = s.text.lower()
    if any(h in s.heading.lower() for h in SKIP_HEADINGS):
        return -1.0
    if len(t) < 300:
        return -1.0
    code_spans = len(re.findall(r"`[^`\n]{1,60}`", s.text))
    fences = s.text.count("```") // 2 + len(re.findall(r"::\s*\n\n\s+", s.text))
    words = sum(t.count(w) for w in BEHAVIOUR_WORDS)
    k = max(len(t), 1500) / 1000
    return round((code_spans + 3 * fences + words) / k, 4)


def pick_sections(index: CacheIndex, app: str, k: int) -> list[Section]:
    secs: list[Section] = []
    for key in index.for_app(app, "doc"):
        secs.extend(split_sections(index.read(key), key))
    for s in secs:
        s.score = score_section(s)
    good = sorted((s for s in secs if s.score > 0), key=lambda s: (-s.score, s.key, s.start))
    chosen: list[Section] = []
    per_file: dict[str, int] = {}
    for s in good:  # spread over files: at most half of the budget from one file, unless only one file
        if per_file.get(s.key, 0) >= max(2, (k + 1) // 2) and len({x.key for x in good}) > 1:
            continue
        chosen.append(s)
        per_file[s.key] = per_file.get(s.key, 0) + 1
        if len(chosen) == k:
            break
    if len(chosen) < k:
        for s in good:
            if s not in chosen:
                chosen.append(s)
                if len(chosen) == k:
                    break
    return sorted(chosen, key=lambda s: (s.key, s.start))


# -- the question -------------------------------------------------------------------------------------------

SYSTEM = ("You extract library-independent behaviours (capabilities) from one section of a library's "
          "documentation. Answer with one JSON object that matches the schema, nothing else. Report only behaviours "
          "the section itself states. Every quote must be copied character for character from the section. Examples "
          "must be concrete: a literal input (actual values, written as code) and the literal outcome (the actual "
          "resulting value, or the error).")


def question(app_name: str, language: str, domains: list[dict[str, str]], s: Section, effect_ids: list[str]) -> tuple[str, dict]:
    dom_lines = "\n".join(f"{d['id']}: {d['name']}" for d in domains)
    prompt = (f"Library: {app_name} ({language}). Its domains:\n{dom_lines}\n\nDocumentation section "
              f"(heading: {s.heading}):\n<<<\n{s.text}\n>>>\n\n"
              "List up to 4 capabilities this section states: behaviours a user of this kind of library relies on, "
              "described without the library's own names (say 'a string value must have at least N characters', "
              "not a method name). For each: a short name (3-8 words), a one-sentence description, the rule as "
              "given/when/then, 2 or 3 examples (input and outcome as literal values; you may write them in this "
              "library's syntax), 1 or 2 quotes copied exactly from the section that state the behaviour (each 20-200 "
              "characters, one line of the section if possible), the domain id, and the effect tags that apply. "
              "Return an empty list if the section states no behaviour.")
    schema = {"type": "object", "required": ["capabilities"], "additionalProperties": False, "properties": {
        "capabilities": {"type": "array", "maxItems": 4, "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "description", "given", "when", "then", "examples", "quotes", "domain", "effects"],
            "properties": {
                "name": {"type": "string", "maxLength": 80},
                "description": {"type": "string", "maxLength": 300},
                "given": {"type": "string", "maxLength": 200},
                "when": {"type": "string", "maxLength": 200},
                "then": {"type": "string", "maxLength": 200},
                "examples": {"type": "array", "minItems": 2, "maxItems": 3, "items": {
                    "type": "object", "required": ["input", "outcome"], "additionalProperties": False,
                    "properties": {"input": {"type": "string", "maxLength": 240},
                                   "outcome": {"type": "string", "maxLength": 200}}}},
                "quotes": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "string", "maxLength": 240}},
                "domain": {"type": "string", "enum": [d["id"] for d in domains]},
                "effects": {"type": "array", "maxItems": 4, "items": {"type": "string", "enum": effect_ids}},
            }}}}}
    return prompt, schema


def shape_check(data: Any) -> str | None:
    if not isinstance(data, dict) or not isinstance(data.get("capabilities"), list):
        return "missing capabilities list"
    return None


# -- the checks ---------------------------------------------------------------------------------------------

def locate(quote: str, text: str) -> tuple[int, str, str] | None:
    """(offset in text, exact slice, how) or None. Exact first; then whitespace-collapsed."""
    q = quote.strip()
    if len(q) < 1:
        return None
    i = text.find(q)
    if i >= 0:
        return i, q, "exact"
    parts = [re.escape(p) for p in q.split()]
    if not parts:
        return None
    m = re.search(r"\s+".join(parts), text)
    if m:
        return m.start(), m.group(0), "whitespace"
    return None


_LITERAL = re.compile(r"[\d\"'`=()\[\]{}<>:.\-/\\]|\btrue\b|\bfalse\b|\bnull\b|\bnone\b", re.I)


def vague(s: str) -> str | None:
    t = s.lower()
    for v in VAGUE:
        if re.search(r"(?<![a-z])" + re.escape(v) + r"(?![a-z])", t):
            return v
    return None


@dataclass
class Extracted:
    id: str
    app: str
    domain: str
    name: str
    description: str
    given: str
    when: str
    then: str
    examples: list[dict[str, str]]
    effects: list[str]
    quotes: list[dict[str, Any]]  # {cache_entry, excerpt, offset, how}
    section: str
    dropped: str | None = None
    detail: str = ""
    family: str = ""
    tags: list[str] = field(default_factory=list)


def check_capability(c: dict[str, Any], app: str, s: Section, doc_text: str) -> Extracted:
    e = Extracted(id=f"pcap:{app.removeprefix('app:')}:{slug(c['name'])}", app=app, domain=c["domain"],
                  name=c["name"].strip(), description=c["description"].strip(), given=c["given"].strip(),
                  when=c["when"].strip(), then=c["then"].strip(), examples=c["examples"], effects=sorted(set(c["effects"])),
                  quotes=[], section=s.id)
    if not all(len(x) >= 3 for x in (e.given, e.when, e.then)):
        e.dropped, e.detail = "RULE_INCOMPLETE", "a rule part is empty"
        return e
    for part in (e.given, e.when, e.then):
        v = vague(part)
        if v in ("etc", "...", "…", "and so on"):
            e.dropped, e.detail = "RULE_INCOMPLETE", f"rule uses {v!r}"
            return e
    if len(e.examples) < 2:
        e.dropped = "TOO_FEW_EXAMPLES"
        return e
    for ex in e.examples:
        for side in ("input", "outcome"):
            val = (ex.get(side) or "").strip()
            if not val:
                e.dropped, e.detail = "EXAMPLE_EMPTY", side
                return e
            v = vague(val)
            if v:
                e.dropped, e.detail = "EXAMPLE_VAGUE", f"{side}: {v!r}"
                return e
        if not _LITERAL.search(ex["input"]):
            e.dropped, e.detail = "EXAMPLE_NOT_LITERAL", ex["input"][:80]
            return e
    if ex_dupes(e.examples):
        e.dropped = "EXAMPLES_IDENTICAL"
        return e
    for q in c["quotes"]:
        q = q.strip()
        if len(q) < 15:
            e.dropped, e.detail = "QUOTE_TOO_SHORT", q
            return e
        hit = locate(q, s.text)
        if hit is None:
            e.dropped, e.detail = "QUOTE_NOT_FOUND", q[:120]
            return e
        off, exact, how = hit
        off += s.start
        assert doc_text[off:off + len(exact)] == exact
        e.quotes.append({"cache_entry": s.key, "excerpt": exact, "offset": off, "how": how})
    if not e.quotes:
        e.dropped = "NO_QUOTE"
    return e


def ex_dupes(examples: list[dict[str, str]]) -> bool:
    keys = [(x["input"].strip(), x["outcome"].strip()) for x in examples]
    return len(set(keys)) < len(keys)


# -- lexicon tagging ----------------------------------------------------------------------------------------

def load_lexicon(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def family_of(text: str, fam: dict[str, Any]) -> str:
    t = " " + text.lower() + " "
    for name, kws in fam["families"]:
        if any(k in t for k in kws):
            return name
    return fam["default"]


def effect_tags(text: str, model_tags: list[str], eff: dict[str, Any]) -> list[str]:
    t = text.lower()
    tags = set(model_tags)
    for tag, kws in eff["tags"].items():
        if any(k in t for k in kws):
            tags.add(tag)
    if not tags - {"pure"}:
        tags = {"pure"}
    else:
        tags.discard("pure")
    return sorted(tags)


def cap_text(e: Extracted | dict[str, Any]) -> str:
    d = e if isinstance(e, dict) else e.__dict__
    return " ".join([d["name"], d["description"], d["given"], d["when"], d["then"]])


def evidence_id(cache_entry: str, offset: int, excerpt: str) -> str:
    return "ev:" + short_hash(cache_entry, str(offset), excerpt)
