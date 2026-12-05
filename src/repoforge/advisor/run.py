"""One advisor run for one spec on one checkout: candidates (code), questions (the ranker), checks (the oracle).

``advise`` builds the index, sites and candidates, writes the op description the questions use (the spec's own text
and the public cases that fail on the unchanged code: the delta), runs the controller and returns a record plus the
accepted files. The adapter (``adapters/<repo>_bindings/advisor.py``) supplies entries, terms, error helpers and the
package files.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repoforge.advisor.candidates import Index, list_sites
from repoforge.advisor.controller import Budget, Result, search
from repoforge.advisor.oracle import Oracle, Verdict
from repoforge.advisor.templates import enumerate_candidates
from repoforge.stepper import capture


@dataclass
class Advice:
    result: Result
    files: dict[str, str] | None
    record: dict[str, Any]
    patch: str | None = None


def _site_name(c: Any, sites: list, index: Index) -> str:
    if c.template == "bundle":
        return " + ".join(dict.fromkeys(_site_name(p, sites, index) for p in c.parts))
    s = next((s.qualname for s in sites if s.id == c.site), None)
    if s is not None:
        return s
    f = index.funcs.get(c.func) if c.func else None
    return f.qualname if f else c.path


def describe_case(c: Any) -> str:
    inv = c.inv
    parts = [f"args {list(inv.argv)}"]
    if inv.env:
        parts.append(f"env {dict(inv.env)}")
    if inv.config:
        parts.append(f"config {dict(inv.config)}")
    if inv.input:
        parts.append(f"typed input {list(inv.input)}")
    o = c.outcome
    if o is None:
        exp = "(see help)"
    elif o.error is not None:
        exp = f"error ({o.error.error_class}, exit {o.error.exit_code}): {o.error.message}"
    elif o.exit is not None:
        exp = f"exits: {str(o.exit)[:300]}"
    else:
        exp = f"values {o.values}" + (f", sources {o.sources}" if o.sources else "")
    tags = {k: v for k, v in (c.tags or [])}
    if "help" in str(tags) or c.kind.startswith("help"):
        exp = f"help: {str(tags)[:300]}" if tags else exp
    return f"[{c.label}] {'; '.join(parts)} -> expected {exp}"[:700]


def failing_ops(tests_src: str, names: list[str]) -> list[str]:
    """The spec op ids of failing tests, from each test's ``@rule(op_id, kind, case_id)`` tag (ids only: no inputs,
    no expected values)."""
    import re

    out: list[str] = []
    tag: list[str] = []
    for ln in tests_src.splitlines():
        m = re.match(r"@rule\((['\"])(.+?)\1", ln)
        if m:
            tag.append(m.group(2))
            continue
        d = re.match(r"def (test_\w+)\(", ln)
        if d:
            if any(n == d.group(1) or n.startswith(d.group(1) + "[") for n in names):
                for op in tag:
                    if op not in out:
                        out.append(op)
            tag = []
    return out


def op_text(feature: Any, failing_public: list[Any], broken_ops: list[str] | None = None) -> str:
    ops = []
    for o in feature.ops:
        d = o.model_dump(mode="json", exclude_none=True)
        if d.get("op") == "read_source":
            continue
        d.pop("after", None)
        ops.append(f"- {d.pop('id')}: {d.pop('op')} " + ", ".join(f"{k}={v}" for k, v in d.items())[:240])
    params = "; ".join(f"{p.name} ({p.kind}{', ' + ', '.join(f'{k}={v}' for k, v in (p.attrs or {}).items()) if p.attrs else ''})"
                       for p in feature.command.params)
    text = (f"Behaviour to implement: {feature.title}\n{feature.summary}\n\nThe command's parameters: {params}\n\n"
            f"Operations of the spec:\n" + "\n".join(ops[:25]))
    if broken_ops:
        text += ("\n\nSpec rules the unchanged library breaks now (operation ids above): " + ", ".join(broken_ops[:12]))
    if failing_public:
        text += ("\n\nWhat the unchanged library gets wrong (public cases that fail now):\n" +
                 "\n".join("- " + describe_case(c) for c in failing_public[:4]))
    return text


def generate(feature: Any, checkout: Path, adapter: Any, *, sites_limit: int = 50) -> tuple[Index, list, list]:
    """The index, the ranked sites and the ordered candidates: everything code lists before any question (replay
    regenerates exactly this)."""
    index = Index(adapter.package_files(checkout))
    ents, always = adapter.entries(feature)
    terms = adapter.terms(feature)
    sites = list_sites(index, ents, terms, limit=sites_limit, always=always)
    cands = enumerate_candidates(index, sites, feature, terms, adapter.raise_fills(feature))
    if hasattr(adapter, "raise_forms"):  # Phase 5: kinds that create code, from the spec's declarations
        from repoforge.advisor import create

        cands = cands + create.generate(index, sites, create.declarations(feature, adapter), adapter)
    return index, sites, cands


PHASE4_COMPILES = 25  # Phase 5: Phase 4's single-edit search keeps its budget; stacking gets the rest


def _search(feature: Any, adapter: Any, index: Index, sites: list, cands: list, oracle: Any, ranker: Any, text: str,
            budget: Budget, public_failure: Any, stacking: bool, gate: Any) -> Result:
    """Phase 5 order: a spec that declares new code (a keyword) is stacked from the start (no single edit can pass);
    otherwise Phase 4's single-edit search runs first and stacking gets the compiles left."""
    from repoforge.advisor import create
    from repoforge.advisor.controller import Log
    from repoforge.advisor.stack import stack_search

    decls = create.declarations(feature, adapter) if hasattr(adapter, "raise_forms") else None
    can_stack = stacking and hasattr(oracle, "vector")
    missing = sorted({c.fills["name"] for c in cands if c.template == "new-kwarg"})
    if can_stack and decls is not None and missing:
        # the code lacks a keyword the spec declares: no single edit can pass. (A mutant run starts from the
        # reference, where the keywords exist: Phase 4's single-edit search first, e.g. drop-raise for drop-validate.)
        capture.record("advisor.mode", mode="stack", why="the code lacks keywords the spec declares", kwargs=missing)
        return stack_search(index, sites, cands, oracle, ranker, text, budget=budget, decls=decls, gate=gate)
    first = Budget(compiles=min(budget.compiles, PHASE4_COMPILES) if can_stack else budget.compiles,
                   questions=budget.questions)
    res = search(index, sites, cands, oracle, ranker, text, budget=first, public_failure=public_failure,
                 terms=adapter.terms(feature))
    if res.accepted is not None and gate is not None:
        ok, why = gate(res.accepted.files())
        res.log.add("check", candidate=res.accepted.id, applied=True, ok=ok, full=True, gate=True, why=why[:200])
        if not ok:  # Phase 5 Stage 3: the strict gate rejects it; the search goes on by stacking
            res = Result(None, res.compiles, res.questions, res.invalid, res.cap_hits, res.calls, res.tokens_in,
                         res.tokens_out, res.model_seconds, res.log, "gate rejected: " + why[:100])
    if res.accepted is not None or not can_stack or res.compiles >= budget.compiles:
        return res
    capture.record("advisor.mode", mode="stack", why="no single edit passed", compiles_left=budget.compiles
                   - res.compiles)
    st = {"compiles": res.compiles, "questions": res.questions, "invalid": res.invalid, "cap": res.cap_hits,
          "calls": res.calls, "tin": res.tokens_in, "tout": res.tokens_out, "secs": res.model_seconds}
    return stack_search(index, sites, cands, oracle, ranker, text, budget=budget, decls=decls, gate=gate,
                        log=res.log, st=st)


def advise(feature: Any, checkout: Path, adapter: Any, ranker: Any, *, budget: Budget | None = None,
           sites_limit: int = 50, oracle: Oracle | None = None, workers: int = 4, scratch: Path | None = None,
           context: dict[str, Any] | None = None, stacking: bool = True, gate: Any = None) -> Advice:
    from repoforge.synth.cases import derive_cases, differential_rows

    t0 = time.monotonic()
    budget = budget or Budget()
    capture.record("advisor.setup", **(context or {}), feature=feature.id, sites_limit=sites_limit,
                   ranker=getattr(ranker, "name", "?"), budget={"compiles": budget.compiles,
                                                                "questions": budget.questions})
    index, sites, cands = generate(feature, checkout, adapter, sites_limit=sites_limit)
    cases = derive_cases(feature)
    rows = differential_rows(feature, count=20)
    tests = adapter.render_tests(feature, cases, rows)
    own = oracle is None
    oracle = oracle or Oracle(checkout, tests, slots=workers)
    public = [c for c in cases if c.public]
    by_id = {c.case_id: c for c in cases if c.case_id}
    try:
        pub_oracle = Oracle(checkout, adapter.render_tests(feature, public, []), slots=1)
        try:
            failing_names = pub_oracle.failing()
        finally:
            pub_oracle.close()
        failing_public = [c for c in public if any(n.endswith("_" + c.case_id) for n in failing_names if c.case_id)]
        broken: list[str] = []
        if hasattr(oracle, "failing"):  # which spec rules fail on the unchanged code (op ids only)
            broken = failing_ops(tests, oracle.failing())
            kinds = {o.id: o.op for o in feature.ops}
            if any(kinds.get(b) in ("help_fragment", "help_option") for b in broken):  # help tests carry one op id
                broken += [o.id for o in feature.ops if o.op in ("help_fragment", "help_option") and o.id not in broken]
        text = op_text(feature, failing_public, broken)
        capture.record("advisor.delta", failing_public=[c.case_id for c in failing_public], broken_ops=broken,
                       public=len(public), cases=len(cases))

        def public_failure(v: Verdict) -> str:
            name = v.first_failure or ""
            if name == "compile":
                return "the patched module does not compile"
            cid = name.rsplit("_", 1)[-1] if "_" in name else ""
            c = by_id.get(cid)
            if c is not None and c.public:
                return "public case failed: " + describe_case(c)
            return "a hidden check failed (details are not shown)"

        with capture.substep("advisor", f"{getattr(ranker, 'name', '?')} ranker") as st:
            res = _search(feature, adapter, index, sites, cands, oracle, ranker, text, budget, public_failure,
                          stacking, gate)
            st.metrics.update(compiles=res.compiles, questions=res.questions, invalid=res.invalid,
                              accepted=res.accepted is not None, cap_hits=res.cap_hits, calls=res.calls)
            if res.accepted is None:
                st.fail("advisor_exhausted", res.stopped)
    finally:
        if own:
            oracle.close()
    acc = res.accepted
    record = {"ranker": getattr(ranker, "name", "?"), "accepted": acc is not None, "stopped": res.stopped,
              "compiles": res.compiles, "questions": res.questions, "invalid": res.invalid, "cap_hits": res.cap_hits,
              "calls": res.calls, "tokens_in": res.tokens_in, "tokens_out": res.tokens_out,
              "model_seconds": res.model_seconds, "sites": len(sites), "candidates": len(cands),
              "failing_public": [c.case_id for c in failing_public], "seconds": round(time.monotonic() - t0, 1),
              "winner": None if acc is None else {"id": acc.id, "site": _site_name(acc, sites, index),
                                                  "template": acc.template, "fills": acc.fills, "path": acc.path,
                                                  "parts": [{"id": p.id, "template": p.template,
                                                             "site": _site_name(p, sites, index), "fills": p.fills}
                                                            for p in acc.parts]},
              "log": res.log.entries}
    patch = None
    if acc is not None and scratch is not None:
        from repoforge.synth.compile import git_diff_patch

        patch = git_diff_patch(checkout, acc.files(), scratch)
        import hashlib

        record["patch_sha256"] = hashlib.sha256(patch.encode()).hexdigest()
        capture.record("advisor.patch", sha256=record["patch_sha256"], patch=patch, candidate=acc.id)
    return Advice(res, acc.files() if acc is not None else None, record, patch)
