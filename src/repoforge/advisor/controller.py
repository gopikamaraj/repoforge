"""The advisor's controller: a deterministic search over (site x template x fill), ordered by a ranker, judged by
the oracle. The model (when the ranker is the model) only answers typed questions about lists code has made; code
checks every answer, makes every edit and accepts only a candidate the oracle passes.

Order: ``locate`` ranks the sites; at each site ``template`` ranks the edit kinds available there; for each template
``fill`` picks the first candidate among its fills; the rest follow in the generator's order. After a failed check,
``diagnose`` names the decision most likely wrong (site, template or fill) and the search moves past it. Budgets per
spec: compiles (oracle checks) and questions.

The decision log (``Log``) holds every question, answer, decision, check and the verdict. ``replay`` rebuilds the
accepted patch from it with no model.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from repoforge.advisor.candidates import Index, Site, words
from repoforge.advisor.templates import TEMPLATES, Candidate, materialize, validate
from repoforge.stepper import capture

FILL_QUESTION_KINDS = 2  # P4-D18: the fill question is asked for a site's first two edit kinds only

TEMPLATE_WHAT = {
    "cond-and": "strengthen an if-condition: `if <test> and <predicate>:`",
    "cond-and-not": "exclude a case from an if-condition: `if <test> and not <predicate>:`",
    "cond-or": "widen an if-condition: `if <test> or <predicate>:`",
    "cond-replace": "replace an if-condition",
    "guard-wrap": "run an existing statement only when a predicate holds: `if <predicate>: <statement>`",
    "elif-assign": "add a branch to an if/elif chain that assigns a value: `elif <predicate>: var = <value>`",
    "guard-raise": "insert a check that raises an error: `if <predicate>: raise ...`",
    "guard-return": "insert an early return: `if <predicate>: return <value>`",
    "transform-var": "transform a variable with a helper: `if v: v = helper(v)`",
    "swap-name": "use another variable or attribute in a statement",
    "swap-call": "call another helper of the same shape (e.g. inspect.isfunction instead of callable)",
    "join-sep": "join two strings with a separator: `f\"{a}<sep>{b}\"`",
    "memoize": "cache the object a method returns on self and return the cached one",
    "drop-raise": "remove a check that raises (relax a declaration)",
    "attr-init": "set an attribute in __init__: `self.<attr> = <value>`",
    "append": "append a value to a list: `<list>.append(<value>)`",
    "reorder": "swap two adjacent `if` blocks that test the same thing (which source is tried first)",
}


@dataclass
class Budget:
    compiles: int = 25
    questions: int = 12


@dataclass
class Log:
    entries: list[dict[str, Any]] = field(default_factory=list)

    def add(self, etype: str, /, **data: Any) -> dict[str, Any]:
        e = {"seq": len(self.entries) + 1, "type": etype, **data}
        self.entries.append(e)
        if etype in ("question", "decision", "verdict"):
            capture.record(f"advisor.{etype}", **{k: v for k, v in e.items() if k != "type"})
        return e

    def dump(self) -> str:
        return json.dumps(self.entries, indent=1, sort_keys=True, default=str)


@dataclass
class Result:
    accepted: Candidate | None
    compiles: int
    questions: int
    invalid: int
    cap_hits: int
    calls: int
    tokens_in: int
    tokens_out: int
    model_seconds: float
    log: Log
    stopped: str


def ids_sha(ids: list[str]) -> str:
    return hashlib.sha1("\n".join(ids).encode()).hexdigest()[:12]


def fill_text(c: Candidate) -> str:
    if not c.fills:
        return f"{c.template} at line {c.line}: {c.snippet[:80]}"
    f = ", ".join(f"{k}={v}" for k, v in c.fills.items())
    return f"line {c.line} `{c.snippet[:70]}`: {f}"


def site_text(index: Index, site: Site, *, max_lines: int = 60) -> str:
    f = index.funcs[site.key]
    lines = f.source.splitlines()
    body = "\n".join(f"{f.start + i}: {ln}" for i, ln in enumerate(lines[:max_lines]))
    more = f"\n... ({len(lines) - max_lines} more lines)" if len(lines) > max_lines else ""
    return f"{site.path} {site.qualname}\n{body}{more}"


def site_lines(index: Index, site: Site, terms: set[str], k: int = 2) -> str:
    """A site as the locate question shows it: its first line and the ``k`` lines that share the most words with the
    spec's terms (with line numbers), so the model sees what the function does with the spec's concepts."""
    f = index.funcs[site.key]
    lines = f.source.splitlines()
    scored = []
    for i, ln in enumerate(lines[1:], 1):
        s = ln.strip()
        if s and not s.startswith(("#", '"' * 3, "'" * 3)):
            scored.append((-len(words(s) & terms), i, s))
    best = sorted(scored)[:k]
    extra = [f"{f.start + i}: {s[:110]}" for n, i, s in sorted(best, key=lambda x: x[1]) if n < 0]
    return site.snippet + ("".join("\n    " + e for e in extra) if extra else "")


def search(index: Index, sites: list[Site], cands: list[Candidate], oracle: Any, ranker: Any, op_text: str, *,
           budget: Budget, public_failure: Any, max_sites: int = 20, fill_options: int = 24, terms: set[str] = frozenset(),
           templates_per_site: int = 3, per_template: int = 2) -> Result:
    """The heuristic ranker (no model, no questions) checks candidates in the generator's order. A ranker that guides
    (the model, or random) orders them hierarchically and round by round: sites in ``locate``'s order (its top 5,
    then the rest in the generator's order); at each site the edit kinds in ``template``'s order (at most
    ``templates_per_site`` per round); for each kind the edit ``fill`` picked first, then the generator's order,
    ``per_template`` edits per round. ``diagnose`` after a failed check: blaming the site leaves it for this round and
    moves it to the end; blaming the kind leaves the kind for this round and moves it to the end of the site's kinds.

    Questions are asked lazily (``template`` when the search first enters a site, ``fill`` when it first enters a
    (site, kind)), within the question budget; once spent, the generator's order answers.
    ``public_failure(verdict) -> str``: what diagnose may be told (a public case, or that a hidden check failed)."""
    log = Log()
    st = {"compiles": 0, "questions": 0, "invalid": 0, "cap": 0, "calls": 0, "tin": 0, "tout": 0, "secs": 0.0}
    guides = getattr(ranker, "guides", ranker.asks)

    def ask(fn: Any, *args: Any) -> Any:
        if ranker.asks and st["questions"] >= budget.questions:
            return None
        a = fn(*args)
        if ranker.asks:
            st["questions"] += 1
            for k, f in (("invalid", "invalid"), ("cap", "cap_hits"), ("calls", "calls"), ("tin", "tokens_in"),
                         ("tout", "tokens_out"), ("secs", "seconds")):
                st[k] += getattr(a, f)
        log.add("question", kind=a.kind, ranker=ranker.name, options=len(a.ids), options_sha=ids_sha(a.ids),
                answer=a.answer, valid=a.valid, invalid=a.invalid, fallback=a.fallback, reason=a.reason,
                calls=a.calls, tokens_in=a.tokens_in, tokens_out=a.tokens_out, cap_hits=a.cap_hits,
                prompt_sha256=a.prompt_sha256)
        return a

    site_by_id = {s.id: s for s in sites}
    tried: set[str] = set()

    def check(c: Candidate) -> str:
        """'accepted' | 'failed' | 'skipped' (the edit does not apply)."""
        tried.add(c.id)
        m = materialize(index, c)
        if m is None or not validate(m.new_source):
            log.add("check", candidate=c.id, applied=False)
            return "skipped"
        site = site_by_id[c.site]
        d = log.add("decision", id=f"d{len(log.entries)}", kind="fill", value=c.id, site=c.site, label=site.qualname,
                    template=c.template, fills=c.fills)
        st["compiles"] += 1
        with capture.substep("advisor-check", f"{site.qualname} {c.template} {c.id}") as cs:
            v = oracle.check(m.files())
            cs.metrics.update(ok=v.ok, seconds=round(v.seconds, 2))
            if not v.ok:
                cs.fail("public_case_fail" if v.first_failure != "compile" else "compile_error", str(v.first_failure))
        log.add("check", candidate=c.id, applied=True, ok=v.ok, first_failure=v.first_failure,
                seconds=round(v.seconds, 2))
        if v.ok:
            log.add("verdict", accepted=c.id, site=site.qualname, template=c.template, fills=c.fills,
                    compiles=st["compiles"], questions=st["questions"])
            return "accepted"
        check.last = (c, v, d)  # type: ignore[attr-defined]
        return "failed"

    def done(c: Candidate | None, why: str) -> Result:
        if c is None:
            log.add("verdict", accepted=None, compiles=st["compiles"], questions=st["questions"])
        return _result(c, st, log, why)

    cands = [c for c in cands if not TEMPLATES.get(c.template, {}).get("part") and c.template != "bundle"]
    if not cands:  # Phase 5: parts (keywords, checks, help items) are only stacked (advisor/stack.py)
        return done(None, "no candidates")
    if not guides:  # the heuristic: the generator's order
        for c in cands:
            if st["compiles"] >= budget.compiles:
                return done(None, "budget: compiles")
            if check(c) == "accepted":
                return done(c, "accepted")
        return done(None, "candidates exhausted")

    by_site: dict[str, list[Candidate]] = {}
    for c in cands:
        by_site.setdefault(c.site, []).append(c)
    site_seq = list(by_site)  # sites in the order of their best candidate in the generator's order
    top = [site_by_id[s] for s in site_seq][:max_sites]
    a = ask(ranker.locate, op_text, [{"id": s.id, "where": f"{s.path} {s.qualname} (line {s.line})",
                                      "snippet": site_lines(index, s, set(terms))} for s in top])
    a_locate = a is not None
    if a is not None:
        first = [x for x in a.answer[:5] if x in by_site]
        site_seq = first + [s for s in site_seq if s not in first]
        log.add("decision", id=f"d{len(log.entries)}", kind="site-order", value=first)
    t_order: dict[str, list[str]] = {}
    f_first: dict[tuple[str, str], list[str]] = {}
    seen_vals: dict[tuple[str, str], dict[str, int]] = {}  # P4-D20: fill values tried per (site, kind)
    diagnosed: set[str] = set()  # P4-D18: diagnose at most once per site
    while st["compiles"] < budget.compiles:
        progressed = False
        for s_id in list(site_seq):
            site = site_by_id[s_id]
            if s_id not in t_order:
                tmpls = list(dict.fromkeys(c.template for c in by_site[s_id]))
                if len(tmpls) > 1:
                    a = ask(ranker.template, op_text, site_text(index, site),
                            [{"id": t_, "what": TEMPLATE_WHAT.get(t_, t_)} for t_ in tmpls])
                    if a is not None:
                        tmpls = [x for x in a.answer if x in tmpls] + [x for x in tmpls if x not in a.answer]
                        log.add("decision", id=f"d{len(log.entries)}", kind="template-order", site=s_id,
                                value=tmpls[:templates_per_site])
                t_order[s_id] = tmpls
            leave_site = False
            deep = s_id == site_seq[0] and a_locate  # the model's (or random's) first site is searched deeper
            k_t, k_e = (templates_per_site + 1, per_template + 1) if deep else (templates_per_site, per_template)
            for tmpl in list(t_order[s_id]):
                pending = [c for c in by_site[s_id] if c.template == tmpl and c.id not in tried]
                if not pending:
                    continue
                key = (s_id, tmpl)
                seen = seen_vals.setdefault(key, {})

                def ask_fill(pool: list[Candidate]) -> None:
                    """P4-D20: the options are the block's most diverse untried edits; the answer ranks up to 3."""
                    opts = diverse(pool, fill_options, seen)
                    a = ask(ranker.fill, op_text, site_text(index, site),
                            "/".join(TEMPLATES[tmpl]["slots"]) or tmpl, [{"id": c.id, "text": fill_text(c)} for c in opts])
                    if a is not None:
                        f_first[key] = [x for x in a.answer[:3]]
                        log.add("decision", id=f"d{len(log.entries)}", kind="fill-choice", site=s_id, template=tmpl,
                                value=f_first[key])

                # P4-D18: the fill question only for a site's first two kinds (later kinds: no question)
                if key not in f_first and len(pending) > 1 and t_order[s_id].index(tmpl) < FILL_QUESTION_KINDS:
                    ask_fill(pending)
                n = 0
                leave_tmpl = False
                limit = k_e
                while True:
                    pending = [c for c in by_site[s_id] if c.template == tmpl and c.id not in tried]
                    if not pending:
                        break
                    if st["compiles"] >= budget.compiles:
                        return done(None, "budget: compiles")
                    picks = [x for x in f_first.get(key, []) if x not in tried]
                    by_id = {c.id: c for c in pending}
                    c = by_id[picks[0]] if picks and picks[0] in by_id else diverse(pending, 1, seen)[0]
                    r = check(c)
                    for v_ in c.fills.values():
                        seen[v_] = seen.get(v_, 0) + 1
                    if r == "skipped":
                        continue
                    progressed = True
                    n += 1
                    if r == "accepted":
                        return done(c, "accepted")
                    if n < limit:
                        continue
                    # P4-D18: diagnose once per site, when its first block ends without an accepted edit. "fill" keeps
                    # this kind open (P4-D20: and asks the fill question again over the untried edits); "template"
                    # moves on to the next kind; "site" leaves the site.
                    if s_id not in diagnosed:
                        diagnosed.add(s_id)
                        lc, v, d = check.last  # type: ignore[attr-defined]
                        a = ask(ranker.diagnose, op_text, public_failure(v),
                                [{"id": "site", "text": f"site: {site.qualname}"},
                                 {"id": "template", "text": f"edit kind: {TEMPLATE_WHAT.get(tmpl, tmpl)}"},
                                 {"id": "fill", "text": f"edit: {fill_text(c)}"}])
                        if a is not None:
                            log.add("decision", id=f"d{len(log.entries)}", kind="diagnose", value=a.answer[0],
                                    after=d["id"])
                            if a.answer[0] == "site":
                                leave_site = True
                            elif a.answer[0] == "template":
                                leave_tmpl = True
                            else:
                                limit += k_e  # the kind is right, the edit is not: more edits of this kind now
                                rest = [x for x in by_site[s_id] if x.template == tmpl and x.id not in tried]
                                if len(rest) > 1:
                                    ask_fill(rest)
                                continue
                    break
                if leave_site:
                    break
                if leave_tmpl:
                    t_order[s_id] = [x for x in t_order[s_id] if x != tmpl] + [tmpl]
                # only the first templates_per_site kinds of a site per round
                if t_order[s_id].index(tmpl) + 1 >= k_t:
                    break
            if leave_site:
                site_seq = [x for x in site_seq if x != s_id] + [s_id]
        if not progressed:
            break
    return done(None, "budget: compiles" if st["compiles"] >= budget.compiles else "candidates exhausted")


def diverse(cands: list[Candidate], k: int, seen: dict[str, int]) -> list[Candidate]:
    """P4-D20: up to ``k`` candidates, greedily the one whose fill values were tried (or picked) least often, ties in
    the generator's order. Stops a block from spending its edits on one value at many positions or with every
    helper (``ctx`` with five helpers, ``default_value`` at three positions)."""
    counts = dict(seen)
    left = list(cands)
    out: list[Candidate] = []
    while left and len(out) < k:
        best = min(range(len(left)), key=lambda i: (sum(counts.get(v, 0) for v in left[i].fills.values()), i))
        c = left.pop(best)
        out.append(c)
        for v in c.fills.values():
            counts[v] = counts.get(v, 0) + 1
    return out


class HeuristicFallback:
    """What a question becomes once the question budget is spent: the generator's order."""

    @staticmethod
    def call(name: str, *args: Any) -> Any:
        from repoforge.advisor.rankers import HeuristicRanker

        return getattr(HeuristicRanker(), name)(*args)


def _result(acc: Candidate | None, st: dict, log: Log, stopped: str) -> Result:
    return Result(acc, st["compiles"], st["questions"], st["invalid"], st["cap"], st["calls"], st["tin"],
                  st["tout"], round(st["secs"], 1), log, stopped)


def replay(log_entries: list[dict[str, Any]], index: Index, cands: list[Candidate]) -> Candidate | None:
    """Rebuild the accepted candidate from a decision log, with no model: every decision's value must exist in the
    regenerated lists, and the accepted candidate's edit is applied again."""
    by_id = {c.id: c for c in cands}
    verdict = next((e for e in reversed(log_entries) if e["type"] == "verdict"), None)
    if verdict is None or not verdict.get("accepted"):
        return None
    for e in log_entries:
        if e["type"] == "decision" and e["kind"] == "fill" and e["value"] not in by_id:
            raise ValueError(f"decision {e['id']}: candidate {e['value']} is not in the regenerated list")
        if e["type"] == "decision" and e["kind"] == "stack":
            missing = [p for p in e.get("parts") or [] if p not in by_id]
            if missing:
                raise ValueError(f"decision {e['id']}: part {missing[0]} is not in the regenerated list")
    if verdict.get("parts"):  # Phase 5: a bundle, rebuilt from its parts in order
        from repoforge.advisor.create import bundle_id
        from repoforge.advisor.templates import make_bundle

        parts = [by_id.get(p) for p in verdict["parts"]]
        if any(p is None for p in parts):
            raise ValueError("a part of the accepted bundle is not in the regenerated list")
        b = make_bundle(parts)
        if b.id != verdict["accepted"] or bundle_id(verdict["parts"]) != b.id:
            raise ValueError(f"bundle id {b.id} does not match the verdict's {verdict['accepted']}")
        return materialize(index, b)
    acc = by_id.get(verdict["accepted"])
    if acc is None:
        raise ValueError(f"accepted candidate {verdict['accepted']} is not in the regenerated list")
    return materialize(index, acc)
