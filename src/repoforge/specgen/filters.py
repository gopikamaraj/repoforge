"""Static filters over enumerated shapes, in order, each with a reason code when it rejects (no model).

1. ``schema``: the spec validates (models, graph problems) and passes the adapter's lint.
2. ``interpreter``: the interpreter runs every derived case and differential row (none is outside its domain).
3. ``reachability``: every rule-bearing node changes some derived case's observed outcome when it is dropped.
4. ``interaction`` (2-3 rules): every rule changes the outcome of some input together with another rule. On that
   one input, dropping either of the two changes what a test observes.
5. ``novelty``: each keyword name is absent from the library at the pin, from its upstream history after the pin,
   and from the keywords of existing tasks. Names that fail are removed from their slot; a slot left empty rejects.
6. ``duplicate``: two measures against every existing task, both with threshold 0.5:
   - IR structure: Jaccard of the labelled rule nodes and the parameter's domain;
   - predicted touched sites: Jaccard of the functions the code rung could edit against the functions the
     existing references touch (D7). The rung's ranker picks the site, so the prediction takes the first
     ``SITE_OPTIONS`` distinct sites of each needed kind (generator order) and rejects when any combination
     reaches the threshold (SG-D16).
7. ``feasibility``: reported, never used to reject. It says whether every op has a binding or a candidate kind
   that creates its code, and whether Lean covers every op.

Each filter is a function ``(ctx, shape-or-candidate) -> (ok, reason, detail)`` over a concrete spec, the shape
with its slots' default (first) options.
"""

from __future__ import annotations

import importlib
import itertools
import json
import re
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.specgen import enumerate as E

THRESHOLD = 0.5
SITE_OPTIONS = 3  # distinct sites per code kind the prediction considers (SG-D16)
RULE_OPS = {"validate", "transform", "accumulate", "conflict", "require_together", "parse", "activate",
            "declare_check"}


@dataclass
class Verdict:
    shape: str
    passed: list[str] = field(default_factory=list)
    rejected_by: str | None = None
    reason: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


def feature_of(spec: dict[str, Any]) -> Any:
    from repoforge.ir.models import Feature

    return Feature.model_validate(spec)


# --- 1. schema, graph, lint ----------------------------------------------------------------------------------------


def f_schema(ctx: "Context", spec: dict[str, Any]) -> tuple[bool, str | None, dict]:
    from repoforge.ir.validation import problems

    try:
        f = feature_of(spec)
    except Exception as exc:  # noqa: BLE001
        return False, "schema_invalid", {"error": str(exc)[:300]}
    pr = problems(f)
    if pr:
        return False, "graph_problem", {"problems": pr[:5]}
    lint = ctx.lint(f)
    if lint:
        return False, "lint", {"findings": lint[:5]}
    return True, None, {}


# --- 2. the interpreter runs the derived cases -------------------------------------------------------------------


def _inputs(f: Any) -> list[Any]:
    from repoforge.synth.cases import derive_cases, differential_rows

    return [c.inv for c in derive_cases(f) if not c.plain] + [r.inv for r in differential_rows(f, count=40)]


def f_interpreter(ctx: "Context", spec: dict[str, Any]) -> tuple[bool, str | None, dict]:
    from repoforge.ir.interpreter import Interpreter, Unsupported

    f = feature_of(spec)
    try:
        invs = _inputs(f)
    except Exception as exc:  # noqa: BLE001
        return False, "deriver_error", {"error": f"{type(exc).__name__}: {exc}"[:300]}
    it = Interpreter(f)
    errors, unsupported = [], 0
    for inv in invs:
        try:
            it.run(inv)
        except Unsupported:
            unsupported += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {exc}"[:200])
    if errors:
        return False, "interpreter_error", {"errors": errors[:3]}
    if not invs:
        return False, "no_cases", {}
    return True, None, {"inputs": len(invs), "unsupported": unsupported}


# --- 3/4. reachability and interaction -----------------------------------------------------------------------------


def _obs(o: Any) -> tuple:
    return (o.values, None if o.error is None else (o.error.error_class, o.error.message, o.error.exit_code), o.exit)


def _help_obs(f: Any) -> list[Any]:
    from repoforge.ir.help import HelpContext, help_record
    from repoforge.synth.cases import derive_help_cases

    out = []
    for c in derive_help_cases(f):
        if c.param_index >= 0 and c.param in {p.name for p in f.command.params}:
            out.append(help_record(f, c.param, HelpContext(show_default=c.show_default, default_map=c.default_map)))
    return out


def _observations(f: Any, invs: list[Any]) -> list[Any]:
    from repoforge.ir.interpreter import Interpreter, Unsupported

    it = Interpreter(f)
    out = []
    for inv in invs:
        try:
            out.append(_obs(it.run(inv)))
        except Unsupported:
            out.append("<unsupported>")
    return out


def rule_nodes(f: Any) -> list[str]:
    return [o.id for o in f.ops if o.op in RULE_OPS or (o.op == "help_fragment" and o.slot == "extra")]


def _dropped(spec: dict[str, Any], node: str) -> Any:
    from repoforge.lean.spec_to_lean import drop_node

    return drop_node(feature_of(spec), node)


def _changes(spec: dict[str, Any], f: Any, base: list[Any], base_help: list[Any], invs: list[Any],
             node: str) -> tuple[set[int], bool]:
    """(indices of inputs whose outcome changes, whether some help record changes) when ``node`` is dropped."""
    g = _dropped(spec, node)
    if g is None:
        return set(), False
    obs = _observations(g, invs)
    changed = {i for i, (a, b) in enumerate(zip(base, obs)) if a != b}
    names = {p.name for p in g.command.params}
    help_changed = _help_obs(g) != base_help if names == {p.name for p in f.command.params} else True
    return changed, help_changed


def f_reachability(ctx: "Context", spec: dict[str, Any]) -> tuple[bool, str | None, dict]:
    f = feature_of(spec)
    invs = _inputs(f)
    base, base_help = _observations(f, invs), _help_obs(f)
    detail = {}
    for node in rule_nodes(f):
        changed, help_changed = _changes(spec, f, base, base_help, invs, node)
        detail[node] = {"inputs": len(changed), "help": help_changed}
        if not changed and not help_changed:
            return False, "dead_rule", {"node": node}
    ctx.cache[E.digest(spec)] = (invs, base, base_help)
    return True, None, detail


def _without(spec: dict[str, Any], nodes: list[str]) -> Any:
    from repoforge.lean.spec_to_lean import drop_node

    f = feature_of(spec)
    for n in nodes:
        if f is None:
            return None
        f = drop_node(f, n)
    return f


def f_interaction(ctx: "Context", spec: dict[str, Any]) -> tuple[bool, str | None, dict]:
    """Two rules interact on an input when neither one's effect is the same with and without the other: with the
    outcomes full, without a, without b and without both, it is not the case that (full == -b and -a == -ab), i.e.
    b irrelevant, nor that (full == -a and -b == -ab), i.e. a irrelevant. Every rule needs a partner (SG-D5)."""
    f = feature_of(spec)
    nodes = rule_nodes(f)
    if len(nodes) < 2:
        return True, None, {"rules": len(nodes)}
    invs = _inputs(f)
    full = _observations(f, invs)
    minus = {}
    for n in nodes:
        g = _without(spec, [n])
        minus[(n,)] = _observations(g, invs) if g is not None else None
    partners: dict[str, list[str]] = {n: [] for n in nodes}
    witness = {}
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            g = _without(spec, [a, b])
            both = _observations(g, invs) if g is not None else None
            ma, mb = minus[(a,)], minus[(b,)]
            if ma is None or mb is None or both is None:
                continue
            for k in range(len(invs)):
                b_irrelevant = full[k] == mb[k] and ma[k] == both[k]
                a_irrelevant = full[k] == ma[k] and mb[k] == both[k]
                if not b_irrelevant and not a_irrelevant:
                    partners[a].append(b)
                    partners[b].append(a)
                    witness[f"{a}+{b}"] = list(invs[k].argv)
                    break
    alone = [n for n, p in partners.items() if not p]
    if alone:
        return False, "rules_do_not_interact", {"alone": alone}
    return True, None, {"partners": partners, "witness": witness}


# --- 5. novelty and contamination ----------------------------------------------------------------------------------


def f_novelty(ctx: "Context", cand: E.Candidate) -> tuple[bool, str | None, dict]:
    """Removes keyword names that are not new from their slots (in place); rejects when a slot is left empty."""
    removed = {}
    for s in cand.slots:
        if not s.id.startswith("kw"):
            continue
        keep = [o for o in s.options if ctx.novel(o["id"])]
        removed[s.id] = sorted({o["id"] for o in s.options} - {o["id"] for o in keep})
        s.options = keep
        if not keep:
            return False, "no_novel_name", {"slot": s.id, "removed": removed[s.id]}
    return True, None, {"removed": removed}


# --- 6. duplicates -------------------------------------------------------------------------------------------------


def structure(f: Any) -> set[str]:
    """IR structure: labelled rule nodes and their edges, and the value domain of each parameter they act on."""
    out = set()
    ops = {o.id: o for o in f.ops}

    def label(o: Any) -> str:
        if o.op == "validate":
            return f"validate:{o.predicate.kind}"
        if o.op == "transform":
            return f"transform:{o.fn.kind}"
        if o.op == "parse":
            return f"parse:{o.grammar.kind}"
        if o.op == "help_fragment":
            return f"help:{o.slot}:{o.key}"
        return o.op

    for o in f.ops:
        if o.op in RULE_OPS or (o.op == "help_fragment" and o.slot == "extra") or (
                o.op == "resolve_precedence" and list(o.order) != sorted(o.order, key=["cli", "env", "config",
                                                                                     "default"].index)):
            out.add(label(o))
            for a in getattr(o, "after", ()) or ():
                src = ops.get(a)
                if src is not None and (src.op in RULE_OPS or src.op == "transform"):
                    out.add(f"{label(src)}->{label(o)}")
            p = next((x for x in f.command.params if x.name == getattr(o, "param", None)), None)
            if p is not None:
                dom = "items" if (p.multiple or p.nargs == -1) else ("count" if p.count else p.type)
                out.add(f"{label(o)}@{p.kind}:{dom}")
    return out


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def site_options(ctx: "Context", f: Any, k: int = SITE_OPTIONS) -> dict[str, list[str]]:
    """Per needed code kind, the first ``k`` distinct functions its candidates edit, in the generator's order (no
    model). A new keyword has one site, its owner's ``__init__``."""
    from repoforge.advisor import create
    from repoforge.advisor.run import _site_name, generate

    A = ctx.advisor_adapter
    index, sites, cands = generate(f, ctx.checkout, A)
    decls = create.declarations(f, A)
    need = {"new-kwarg": len(decls.kwargs), "check-attr": len(decls.checks), "transform-attr": len(decls.transforms),
            "help-append": len(getattr(decls, "helps", []) or [])}
    from repoforge.adapters.click_bindings import v19  # v1.9: the new ops' hand-written units (DESIGN.md §2)

    v19_sites = v19.predicted_sites(f)
    if v19_sites and any(a.kind == "new_type" for a in f.api):
        # a new type's checks and transforms are its own methods (in v19_sites), not keyword checks on the option
        need = {"new-kwarg": need["new-kwarg"]}
    out: dict[str, list[str]] = {}
    for kind, n in need.items():
        if n == 0:
            continue
        seen: list[str] = []
        for c in cands:
            if c.template != kind:
                continue
            path = getattr(c, "path", "") or ""
            name = _site_name(c, sites, index)
            site = f"{path}::{name}" if path else name
            if site not in seen:
                seen.append(site)
            if len(seen) == (1 if kind == "new-kwarg" else k):
                break
        out[kind] = seen
    if any(o.op == "help_fragment" and o.slot == "extra" for o in f.ops) and not need["help-append"]:
        out["help"] = ["<help: no candidate kind>"]
    out.update(v19_sites)
    return out


def site_sets(opts: dict[str, list[str]]) -> list[set[str]]:
    """Every combination of one site per kind: the function sets the code rung could produce."""
    return [set(combo) for combo in itertools.product(*opts.values())] if opts else [set()]


def predicted_sites(ctx: "Context", f: Any) -> set[str]:
    """The first site of each kind (the generator's own order): the optimistic prediction, kept for reporting."""
    return {v[0] for v in site_options(ctx, f).values() if v}


def _nearest(sites: set[str], existing: dict[str, set[str]]) -> tuple[float, str]:
    return max(((jaccard(sites, s), name) for name, s in existing.items()), default=(0.0, ""))


def f_duplicate(ctx: "Context", spec: dict[str, Any]) -> tuple[bool, str | None, dict]:
    f = feature_of(spec)
    st = structure(f)
    worst_struct = max(((jaccard(st, s), name) for name, s in ctx.existing_structures().items()), default=(0.0, ""))
    opts = site_options(ctx, f)
    scored = sorted(((_nearest(ss, ctx.existing_sites()), sorted(ss)) for ss in site_sets(opts)),
                    key=lambda x: (x[0][0], x[1]))
    (best_s, best_n), best_sites = scored[0]
    (worst_s, worst_n), worst_sites = scored[-1]
    detail = {"structure": {"nearest": worst_struct[1], "similarity": round(worst_struct[0], 3)},
              "sites": {"options": opts, "predicted": worst_sites, "nearest": worst_n,
                        "similarity": round(worst_s, 3),
                        "best": {"sites": best_sites, "nearest": best_n, "similarity": round(best_s, 3)}}}
    if worst_struct[0] >= 1.0:  # SG-D7: only an identical structure rejects on structure alone
        return False, "duplicate_structure", detail
    if worst_s >= THRESHOLD:  # SG-D16: some site the rung could pick duplicates an existing task
        return False, "duplicate_sites", detail
    return True, None, detail


# --- 7. feasibility (reported) ---------------------------------------------------------------------------------------


def feasibility(f: Any) -> dict[str, Any]:
    code = {"read_source": "binding", "resolve_precedence": "binding", "format_error": "binding",
            "record_state": "none needed", "validate": "check-attr", "transform": "transform-attr",
            "help_fragment": "help-append / help binding", "accumulate": "binding", "conflict": "binding",
            "require_together": "binding", "activate": "binding", "declare_check": "binding", "parse": "binding"}
    lean = {"read_source", "resolve_precedence", "format_error", "record_state", "validate", "help_fragment", "transform",
            "accumulate", "conflict", "require_together", "activate", "declare_check", "parse"}
    ops = sorted({o.op for o in f.ops})
    return {"code": {op: code.get(op, "none") for op in ops}, "lean_covers_all": all(op in lean for op in ops),
            "lean_missing": [op for op in ops if op not in lean]}


# --- the context and the chain -------------------------------------------------------------------------------------


GEN_RUN = re.compile(r"^# Generated by repoforge\.specgen \(run (?P<run>\S+), attempt \d+\)\.")


def _run_of(spec: Path) -> str | None:
    with spec.open(encoding="utf-8") as fh:
        m = GEN_RUN.match(fh.readline())
    return m["run"] if m else None


def _adapter_of(contract: Path) -> str | None:
    """The ``[repo] adapter`` a contract.toml names (None when it names none)."""
    return (tomllib.loads(contract.read_text(encoding="utf-8")).get("repo") or {}).get("adapter")


class Context:
    def __init__(self, root: Path = E.ROOT, before_run: str | None = None) -> None:
        """``before_run`` (SG2-D18): novelty and structures see only the tasks that existed when that run began. A
        spec generated by that run or a later one (its header names the run; run ids start with their UTC start
        time, so they sort in time) is left out, so a run and its replay see the same keyword set at any later date."""
        self.root = root
        self.before_run = before_run
        self.checkout = root / "workspace" / f"{E.PIN['adapter']}-pin"
        self.full = root / "workspace" / f"{E.PIN['adapter']}-full"
        self.advisor_adapter = importlib.import_module(f"repoforge.adapters.{E.PIN['adapter']}_bindings.advisor")
        self.cache: dict[str, Any] = {}
        self._pin_words: set[str] | None = None
        self._novel: dict[str, bool] = {}
        self._structures: dict[str, set[str]] | None = None
        self._sites: dict[str, set[str]] | None = None

    def lint(self, f: Any) -> list[str]:
        from repoforge.ir import policy

        own = policy.secret_echo(f)  # FM-D2: repository-agnostic spec lint, before the adapter's own
        try:
            mod = importlib.import_module(f"repoforge.adapters.{E.PIN['adapter']}_bindings.lint")
        except ImportError:
            return own
        fn = getattr(mod, "lint", None) or getattr(mod, "check", None)
        return own + ([str(x) for x in (fn(f) or [])] if fn else [])

    def pin_words(self) -> set[str]:
        if self._pin_words is None:
            out = subprocess.run(["git", "-C", str(self.checkout), "grep", "-h", "-o", "-w", "-E",
                                  r"[A-Za-z_][A-Za-z0-9_]*", E.PIN["commit"], "--", "src"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
            self._pin_words = set(out.stdout.split())
        return self._pin_words

    def _specs(self) -> list[Path]:
        out = []
        for spec in sorted(self.root.glob("contracts/**/spec.ir.yaml")):
            run = _run_of(spec) if self.before_run else None
            if run is not None and run >= self.before_run:
                continue
            out.append(spec)
        return out

    def existing_keywords(self) -> set[str]:
        if getattr(self, "_keywords", None) is not None:
            return self._keywords
        out = set()
        for spec in self._specs():
            import yaml

            d = yaml.safe_load(spec.read_text(encoding="utf-8")) or {}
            out.update(a.get("name") for a in d.get("api") or [] if a.get("name"))
        self._keywords = out
        return out

    def novel(self, name: str) -> bool:
        """Absent at the pin (as an identifier in the package), from every upstream commit's added lines, and from
        existing tasks' keywords."""
        if name not in self._novel:
            ok = name not in self.pin_words() and name not in self.existing_keywords()
            if ok and self.full.exists():
                out = subprocess.run(["git", "-C", str(self.full), "log", "--all", "--format=%H", "-G",
                                      rf"\b{re.escape(name)}\b", "--", "src"],
                                     capture_output=True, text=True, check=False)
                ok = not out.stdout.strip()
            self._novel[name] = ok
        return self._novel[name]

    def existing_structures(self) -> dict[str, set[str]]:
        if self._structures is None:
            from repoforge.ir.validation import load_feature

            self._structures = {}
            for spec in self._specs():
                try:
                    self._structures[spec.parent.name] = structure(load_feature(spec))
                except Exception:  # noqa: BLE001
                    continue
        return self._structures

    def existing_sites(self) -> dict[str, set[str]]:
        """The functions every existing task's reference touches (packaging.variation.measure), cached on disk."""
        if self._sites is None:
            cache = self.root / ".repoforge" / "specgen-existing-sites.json"
            if cache.is_file():
                self._sites = {k: set(v) for k, v in json.loads(cache.read_text(encoding="utf-8")).items()}
            else:
                from repoforge.packaging.variation import measure

                # only the pinned repository's contracts: another repository's reference does not apply to its checkout
                dirs = sorted({c.parent for c in self.root.glob("contracts/**/contract.toml")
                               if _adapter_of(c) == E.PIN["adapter"]})
                rows = measure(dirs, self.checkout)
                self._sites = {r.name: set(r.functions) for r in rows}
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps({k: sorted(v) for k, v in sorted(self._sites.items())}, indent=1),
                                 encoding="utf-8")
        return self._sites

    def add_site_set(self, name: str, functions: set[str]) -> None:
        """A task generated in this run joins the duplicate gate."""
        self.existing_sites()[name] = set(functions)


CHAIN = [("schema", f_schema), ("interpreter", f_interpreter), ("reachability", f_reachability),
         ("interaction", f_interaction)]


def run_filters(ctx: Context, cand: E.Candidate) -> Verdict:
    v = Verdict(cand.shape.id)
    for name, fn in CHAIN:
        spec = E.fill(cand, E.default_choices(cand))
        ok, why, det = fn(ctx, spec)
        v.detail[name] = det
        if not ok:
            v.rejected_by, v.reason = name, why
            return v
        v.passed.append(name)
    ok, why, det = f_novelty(ctx, cand)
    v.detail["novelty"] = det
    if not ok:
        v.rejected_by, v.reason = "novelty", why
        return v
    v.passed.append("novelty")
    spec = E.fill(cand, E.default_choices(cand))
    ok, why, det = f_duplicate(ctx, spec)
    v.detail["duplicate"] = det
    if not ok:
        v.rejected_by, v.reason = "duplicate", why
        return v
    v.passed.append("duplicate")
    v.detail["feasibility"] = feasibility(feature_of(spec))
    return v
