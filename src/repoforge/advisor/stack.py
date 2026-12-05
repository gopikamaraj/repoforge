"""Phase 5: stacking partial edits into a bundle, guided by per-test vectors.

Phase 4 accepted a candidate only when the whole oracle passed, so a fix that needs edits at two sites (or a new
keyword plus a check plus a help item) was never found: no single candidate passes. Here each check runs the whole
test module (no ``-x``) and returns a pass/fail vector. A candidate is *useful* on top of a state when it makes at
least one failing test pass and breaks no test that passed in that state. Useful candidates are stacked:

* a **state** is a bundle (its parts, in order) and its vector; the start state is the unchanged code;
* best-first: the state with the most passing tests (then the fewest parts) is expanded next, with the next
  ``batch`` candidates of its pool, checked in parallel; a useful child becomes a state;
* at most ``width`` states are kept per depth, and a bundle has at most ``depth`` parts;
* the **pool** of a state is every candidate whose hunks do not overlap the state's, ordered by what the spec still
  needs: the declared keyword first, then the checks and help items that read it, then reorders, then Phase 4's
  candidates (``part`` kinds never stand alone, so a state without the keyword skips the checks that read it);
* a child whose vector passes every test is re-checked with the full oracle (``oracle.check``, the same module, and the
  mutant oracle's second condition when it is a mutant oracle) and, when given, the acceptance ``gate`` (Phase 5
  Stage 3: upstream fail-to-pass and guard tests); only then is it accepted.

Questions (a guiding ranker only, within the question budget): ``assign`` once (which located site each check or help
op belongs to: its candidates at that site come first), and ``fill`` once per (state depth, need): a ranking of up to
3 of the 24 most diverse options, checked first. The vectors only guide; acceptance is the full oracle.

Every expansion is a ``decision`` (kind ``stack``: the bundle id, its parts and the parent), every check a ``check``
(passes, fixed and broken counts), and the verdict names the accepted bundle and its parts, so ``controller.replay``
rebuilds it with no model.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from repoforge.advisor import create
from repoforge.advisor.candidates import Index, Site
from repoforge.advisor.controller import Budget, Log, Result, diverse, ids_sha, _result
from repoforge.advisor.templates import TEMPLATES, Candidate, make_bundle, materialize, validate
from repoforge.stepper import capture


@dataclass
class State:
    parts: list[Candidate]
    files: dict[str, str]
    vec: dict[str, bool]
    tried: set[str] = field(default_factory=set)

    @property
    def passes(self) -> int:
        return sum(1 for v in self.vec.values() if v)

    @property
    def id(self) -> str:
        return create.bundle_id([p.id for p in self.parts]) if self.parts else "base"


def useful(child: dict[str, bool], parent: dict[str, bool]) -> tuple[bool, list[str], list[str]]:
    """(useful, fixed, broken): a child is useful when it fixes a failing test and breaks none that passed."""
    fixed = sorted(t for t, ok in child.items() if ok and not parent.get(t, False))
    broken = sorted(t for t, ok in parent.items() if ok and not child.get(t, False))
    return bool(fixed) and not broken, fixed, broken


def need_key(c: Candidate) -> str:
    """What a part provides: one part per need in a bundle (one keyword, one check per op, one edit per site)."""
    f = c.fills
    if c.template in ("new-kwarg", "class-attr", "module-const"):
        return f"{c.template}:{f.get('name')}"
    if c.template in ("check-attr", "help-append", "transform-attr"):
        return f"{c.template}:{f.get('op')}"
    return f"site:{c.site}"


def priority(c: Candidate, have: set[str], new_attrs: set[str]) -> int | None:
    """The need order for a state: None when the candidate cannot help it (a check reading a keyword the state does
    not have yet, or a need the state already meets)."""
    if need_key(c) in have:
        return None
    t = c.template
    if t == "new-kwarg":
        return 0
    if t in ("check-attr", "help-append", "transform-attr"):
        attr = _attr_of(c)
        if attr in new_attrs and f"new-kwarg:{attr}" not in have:
            return None
        return 1 if t in ("check-attr", "transform-attr") else 2
    if t == "reorder":
        return 3
    if t == "class-attr":
        return 4
    if t == "module-const":
        return 6
    return 5


def _attr_of(c: Candidate) -> str:
    import re

    m = re.search(r"self\.(\w+)|getattr\(self, '(\w+)'", c.fills.get("gate", ""))
    return (m.group(1) or m.group(2)) if m else ""


def merge_vectors(a: dict[str, bool], b: dict[str, bool]) -> dict[str, bool]:
    """A test passes in the merge when it passes in both (the conservative estimate of two edits together)."""
    return {t: a.get(t, False) and b.get(t, False) for t in set(a) | set(b)}


def stack_search(index: Index, sites: list[Site], cands: list[Candidate], oracle: Any, ranker: Any, op_text: str, *,
                 budget: Budget, decls: create.Decls | None = None, width: int = 5, depth: int = 4, batch: int = 4,
                 gate: Callable[[dict[str, str]], tuple[bool, str]] | None = None, log: Log | None = None,
                 st: dict | None = None, pool_limit: int = 400, fill_options: int = 24) -> Result:
    log = log or Log()
    st = st if st is not None else {"compiles": 0, "questions": 0, "invalid": 0, "cap": 0, "calls": 0, "tin": 0,
                                    "tout": 0, "secs": 0.0}
    guides = getattr(ranker, "guides", ranker.asks)
    site_by_id = {s.id: s for s in sites}
    # keywords the code still lacks (a mutant run starts from the reference, where they exist already)
    new_attrs = {c.fills["name"] for c in cands if c.template == "new-kwarg"}

    def ask(fn: Any, *args: Any) -> Any:
        if not guides or (ranker.asks and st["questions"] >= budget.questions):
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
                prompt_sha256=a.prompt_sha256, stage="stack")
        return a

    # assign: which located site each check / help op belongs to
    assigned: dict[str, list[str]] = {}
    ops = []
    if decls:
        ops = [{"id": c.op, "text": f"check: {c.compare.replace('V', 'value').replace('A', c.attr)} raises "
                                    f"{c.error_class} ({c.template[:60]})"} for c in decls.checks]
        ops += [{"id": h.op, "text": f"help item from {h.attr}: {h.template}"} for h in decls.helps]
        ops += [{"id": t.op, "text": f"transform: {t.expr.replace('V', 'value').replace('A', t.attr)} when {t.attr} "
                                     f"is set"} for t in decls.transforms]
        ops = list({o["id"]: o for o in ops}.values())
    hosts = list(dict.fromkeys(c.site for c in cands if c.template in ("check-attr", "help-append",
                                                                        "transform-attr")))
    if ops and len(hosts) > 1 and hasattr(ranker, "assign"):
        top = [site_by_id[s] for s in hosts if s in site_by_id][:20]
        a = ask(ranker.assign, op_text, ops, [{"id": s.id, "where": f"{s.path} {s.qualname} (line {s.line})"}
                                              for s in top])
        if a is not None:
            for op, s in a.answer:
                assigned.setdefault(op, []).append(s)
            log.add("decision", id=f"d{len(log.entries)}", kind="assign", value=[list(x) for x in a.answer])

    order = {c.id: i for i, c in enumerate(cands)}
    # every declared keyword at once: a command that declares two new keywords fails to build until both exist, so
    # no single keyword fixes a test (one seed per way of storing them, in the generator's order)
    kw = [c for c in cands if c.template == "new-kwarg"]
    seeds: list[Candidate] = []
    if len({c.fills["name"] for c in kw}) > 1:
        for store in dict.fromkeys(c.fills["store"] for c in kw):
            group = [c for c in kw if c.fills["store"] == store]
            if len({c.fills["name"] for c in group}) == len({c.fills["name"] for c in kw}):
                seeds.append(make_bundle(group))
    for i, c in enumerate(seeds):
        order[c.id] = -len(seeds) + i

    def pool(S: State) -> list[Candidate]:
        have = {need_key(p) for p in S.parts}
        out = []
        if not any(p.template == "new-kwarg" for p in S.parts):
            out += [(-1, 0, 0, order[c.id], c) for c in seeds if c.id not in S.tried]
        nth: dict[str, int] = {}
        for c in cands:
            if c.id in S.tried:
                continue
            pr = priority(c, have, new_attrs)
            if pr is None:
                continue
            op = c.fills.get("op", "")
            pref = 0 if op in assigned and c.site in assigned[op] else 1
            # needs of the same priority take turns (a check and a transform: the first of each, then the second
            # of each), so one need's thousands of candidates cannot starve another's
            k = need_key(c) if pr in (1, 2) else ""
            i = nth[k] = nth.get(k, -1) + 1
            out.append((pr, pref, i if k else 0, order[c.id], c))
        out.sort(key=lambda t: t[:4])
        return [t[4] for t in out[:pool_limit]]

    picks: dict[tuple[int, int], list[str]] = {}

    def prio(c: Candidate, S: State) -> int | None:
        return -1 if c.template == "bundle" else priority(c, {need_key(x) for x in S.parts}, new_attrs)

    def next_batch(S: State) -> list[Candidate]:
        p = [c for c in pool(S) if n_sites(S.parts + flat(c)) <= depth]
        if not p:
            return []
        lead = prio(p[0], S)
        same = [c for c in p if prio(c, S) == lead]
        key = (len(S.parts), lead)
        if key not in picks and len(same) > 1:  # fill: rank the most diverse options of the leading need
            picks[key] = []
            opts = diverse(same, fill_options, {})
            a = ask(ranker.fill, op_text, f"(adding to a bundle of {len(S.parts)} edit(s))", "edit",
                    [{"id": c.id, "text": create.describe(c) if c.template in create.KINDS else
                      f"{c.template} {c.snippet[:60]} {c.fills}"[:160]} for c in opts])
            if a is not None:
                picks[key] = [x for x in a.answer[:3]]
                log.add("decision", id=f"d{len(log.entries)}", kind="fill-choice", stage="stack", depth=len(S.parts),
                        value=picks[key])
        by = {c.id: c for c in p}
        first = [by[x] for x in picks.get(key, []) if x in by]
        rest = [c for c in p if c not in first]
        return (first + rest)[:batch]

    base_vec = oracle.vector({})
    S0 = State([], {}, base_vec)
    log.add("check", candidate="base", applied=True, ok=all(base_vec.values()) if base_vec else False,
            passes=S0.passes, total=len(base_vec))
    states: list[State] = [S0]

    def evaluate(S: State, c: Candidate) -> tuple[Candidate, Candidate | None, dict[str, bool] | None]:
        b = make_bundle(S.parts + flat(c))
        m = materialize(index, b)
        if m is None or any(not validate(t) for t in m.files().values()):
            return c, None, None
        return c, m, oracle.vector(m.files())

    with ThreadPoolExecutor(max(1, batch)) as tp:
        while st["compiles"] < budget.compiles:
            live = [S for S in states if n_sites(S.parts) <= depth]
            if not live:
                break
            live.sort(key=lambda S: (-S.passes, len(S.parts)))
            S = None
            chunk: list[Candidate] = []
            for cand_state in live:
                chunk = next_batch(cand_state)
                if chunk:
                    S = cand_state
                    break
            if S is None:
                break
            chunk = chunk[:max(1, budget.compiles - st["compiles"])]
            for c in chunk:
                S.tried.add(c.id)
            results = list(tp.map(lambda c: evaluate(S, c), chunk))
            for c, b, vec in results:
                if b is None:
                    log.add("check", candidate=c.id, applied=False, base=S.id)
                    continue
                st["compiles"] += 1
                d = log.add("decision", id=f"d{len(log.entries)}", kind="stack", value=b.id,
                            parts=[p.id for p in b.parts], base=S.id, template=c.template,
                            label=_label(c, site_by_id, index))
                ok_vec, fixed, broken = useful(vec, S.vec)
                all_pass = bool(vec) and all(vec.values())
                with capture.substep("advisor-check", f"stack {b.id} +{c.template}") as cs:
                    cs.metrics.update(passes=sum(vec.values()), total=len(vec), fixed=len(fixed), broken=len(broken))
                    if not all_pass:
                        cs.fail("partial", f"{sum(vec.values())}/{len(vec)} pass")
                log.add("check", candidate=b.id, applied=True, ok=all_pass, passes=sum(vec.values()), total=len(vec),
                        fixed=len(fixed), broken=len(broken), decision=d["id"])
                if all_pass:
                    v = oracle.check(b.files())
                    why = "" if v.ok else str(v.first_failure)
                    if v.ok and gate is not None:
                        ok_g, why = gate(b.files())
                        v.ok = ok_g
                    log.add("check", candidate=b.id, applied=True, ok=v.ok, full=True, why=why[:200])
                    if v.ok:
                        log.add("verdict", accepted=b.id, parts=[p.id for p in b.parts], site="bundle",
                                template="bundle", fills=b.fills, compiles=st["compiles"], questions=st["questions"])
                        return _result(b, st, log, "accepted")
                if ok_vec:
                    states.append(State(list(b.parts), b.files(), vec))
                    same_depth = sorted([x for x in states if len(x.parts) == len(b.parts)],
                                        key=lambda x: (-x.passes, len(x.parts)))
                    for drop in same_depth[width:]:
                        states.remove(drop)
    log.add("verdict", accepted=None, compiles=st["compiles"], questions=st["questions"], stage="stack")
    return _result(None, st, log, "budget: compiles" if st["compiles"] >= budget.compiles else "candidates exhausted")


def flat(c: Candidate) -> list[Candidate]:
    """A seed bundle adds its parts; any other candidate adds itself."""
    return list(c.parts) if c.template == "bundle" else [c]


def n_sites(parts: list[Candidate]) -> int:
    """How many sites a bundle edits (``depth`` bounds this, not the number of parts)."""
    return len({p.func or p.site for p in parts})


def _label(c: Candidate, site_by_id: dict[str, Site], index: Index) -> str:
    s = site_by_id.get(c.site)
    if s is not None:
        return s.qualname
    f = index.funcs.get(c.func) if c.func else None
    return f.qualname if f else c.path
