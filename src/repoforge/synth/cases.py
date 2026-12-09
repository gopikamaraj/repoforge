"""Boundary derivation: IR operations -> concrete test cases, each with the interpreter's expected outcome.

Rules (Stage 5 §1), all in code:
  * a range limit n gives n-1, n, n+1;
  * a one-of set gives each member plus one outsider;
  * a precedence list gives every single source and every pair of sources;
  * a conflict set gives every pair (both orders), plus each member alone, plus non-explicit pairs;
  * a require_together set gives each member alone, all of them, none, and mixed sources;
  * accumulate gives max-1, max and max+1 uses;
  * a grammar gives its valid forms and one case per invalid class its parameters imply.
Every case's outcome comes from the interpreter (the oracle); nothing here decides pass/fail by hand.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field, replace
from typing import Any

from repoforge.ir.interpreter import Interpreter, Invocation, Outcome, Unsupported, compact
from repoforge.ir.models import Feature, ParamSpec

FEATURE_OPS = frozenset({"conflict", "require_together", "accumulate", "validate", "parse", "transform"})


@dataclass
class Case:
    op_id: str
    kind: str
    label: str
    inv: Invocation
    outcome: Outcome | None = None
    plain: bool = False  # guard: the fixture without the new API keywords
    public: bool = False
    case_id: str = ""
    tags: list[tuple[str, str]] = field(default_factory=list)


def _key(inv: Invocation, plain: bool) -> tuple:
    return (tuple(inv.argv), tuple(sorted(inv.env.items())), tuple(sorted((k, repr(v)) for k, v in inv.config.items())),
            tuple(sorted((k, repr(v)) for k, v in inv.defaults.items())), plain, tuple(inv.input))


class Deriver:
    def __init__(self, feature: Feature) -> None:
        self.f = feature
        self.interp = Interpreter(feature)
        self.cases: list[Case] = []

    # --- vocabulary: how to supply a value for a param through each source ----------------------

    def grammar(self, p: ParamSpec) -> Any:
        return next((o.grammar for o in self.f.ops if o.op == "parse" and o.param == p.name
                     and o.grammar.kind == "number_with_units"), None)

    def text_for(self, p: ParamSpec, n: int) -> str:
        g = self.grammar(p)
        return compact(n, g.units) if g is not None else str(n)

    def samples(self, p: ParamSpec) -> list[Any]:
        """Valid value texts for p, as accepted by the interpreter on the command line."""
        if p.nargs != 1:  # Phase 3: tuples of single values
            one = self.samples(p.model_copy(update={"nargs": 1, "kind": "option",
                                                    "decls": p.decls or ("--x",)})) or ["alpha"]
            one = (one + ["alpha", "beta", "gamma", "delta"])[:4]
            if p.nargs > 1:
                return [tuple(one[(k + j) % len(one)] for j in range(p.nargs)) for k in range(2)]
            return [tuple(one[:1]), tuple(one[:2]), tuple(one[1:4])]
        for ext, _o, a in self.interp.ext.get(p.name, ()):  # Phase 2 Stage 7: an extension's value domain
            r = ext.samples(self, p, a)
            if r is not None:
                return r
        if p.kind in ("flag", "help", "exit"):
            return [True]
        cands: list[str] = []
        g = self.grammar(p)
        if g is not None:
            for o in self.f.ops:
                if o.op == "validate" and o.param == p.name and o.predicate.kind == "range":
                    for b in (o.predicate.min, o.predicate.max):
                        if b is not None:
                            cands += [self.text_for(p, b)]
            cands += [f"{n}{u}" for u, _ in reversed(g.units) for n in (1, 2, 5, 10, 45)]
        elif any(o.op == "parse" and o.param == p.name and o.grammar.kind == "key_value" for o in self.f.ops):
            cands += ["alpha=1", "beta=two", "gamma=3"]
        elif vm := next((o.grammar for o in self.f.ops if o.op == "parse" and o.param == p.name
                         and o.grammar.kind == "value_map"), None):  # v1.9 E5: the table's names
            cands += [k for k, _ in vm.entries]
        else:
            if p.type == "Choice":  # Phase 2: a Choice type's own values come first
                cands += [str(c) for c in p.type_args.get("choices", [])]
            if p.type in ("int", "float", "IntRange"):  # Phase 3 (P3-D13): a number type is sampled with numbers
                cands += ["1", "2", "3", "5"]
            for o in self.f.ops:
                if o.op == "validate" and o.param == p.name and o.predicate.kind == "one_of":
                    cands += list(o.predicate.values)
                if o.op == "validate" and o.param == p.name and o.predicate.kind == "suffix":  # v1.9 E6
                    cands += [f"{stem}{v}" for v in o.predicate.values for stem in ("notes", "report")]
            cands += ["alpha", "beta", "gamma", "delta"]
        out = []
        for c in cands:
            try:
                res = self.interp.run(Invocation(argv=self.cli(p, [c])))
            except Unsupported:
                continue
            if res.ok and c not in out:
                out.append(c)
        return out or cands[:1]

    def cli(self, p: ParamSpec, values: list[Any]) -> tuple[str, ...]:
        toks: list[str] = []
        for v in values:
            ext_toks = next((r for ext, _o, a in self.interp.ext.get(p.name, ())
                             if (r := ext.cli(self, p, v, a)) is not None), None)
            if ext_toks is not None:  # Phase 2 Stage 7: the extension's command-line form
                toks += list(ext_toks)
            elif p.kind in ("help", "exit"):
                toks.append(p.decls[-1])
            elif p.kind == "flag":
                toks.append(p.decls[-1] if v is not False else (p.secondary[-1] if p.secondary else p.decls[-1]))
            elif p.kind == "argument" and p.nargs == -1:  # Phase 3: a variadic argument's values
                toks += [str(x) for x in (v if isinstance(v, (list, tuple)) else [v])]
            elif p.kind == "argument":
                toks.append(str(v))
            elif p.nargs > 1:  # Phase 3: one occurrence, N values
                toks += [p.decls[-1], *[str(x) for x in v]]
            else:
                toks += [p.decls[-1], str(v)]
        return tuple(toks)

    def env_text(self, p: ParamSpec, v: Any) -> str:
        if p.kind == "flag":
            return "1" if v else "0"
        if p.nargs != 1 and isinstance(v, (list, tuple)):  # Phase 3: values separated by spaces
            return " ".join(str(x) for x in v)
        return str(v)

    def supply(self, p: ParamSpec, source: str, v: Any) -> Invocation:
        if source == "cli":
            return Invocation(argv=self.cli(p, [v]))
        if source == "env":
            return Invocation(env={p.envvar: self.env_text(p, v)})
        value = bool(v) if p.kind == "flag" else ([v] if p.multiple else v)
        if p.nargs != 1:  # Phase 3
            value = list(v)
            if source == "default" and p.nargs == -1:
                return Invocation()  # a variadic argument cannot declare a default
        if source == "config":
            return Invocation(config={p.key: value})
        return Invocation(defaults={p.name: value})

    @staticmethod
    def merge(*invs: Invocation) -> Invocation:
        argv: list[str] = []
        env: dict[str, str] = {}
        cfg: dict[str, Any] = {}
        dfl: dict[str, Any] = {}
        for i in invs:
            argv += list(i.argv)
            env.update(i.env)
            cfg.update(i.config)
            dfl.update(i.defaults)
        return Invocation(argv=tuple(argv), env=env, config=cfg, defaults=dfl)

    def add(self, op_id: str, kind: str, label: str, inv: Invocation, plain: bool = False) -> None:
        self.cases.append(Case(op_id=op_id, kind=kind, label=label, inv=inv, plain=plain))

    # --- per operation -------------------------------------------------------------------------

    def derive(self) -> list[Case]:
        for o in self.f.ops:
            getattr(self, f"_d_{o.op}", lambda _o: None)(o)
        self._nargs_cases()
        self._guards()
        return self.finish()

    def _nargs_cases(self) -> None:
        """Phase 3: the boundaries of nargs: every count around N from each non-command-line source, and a variadic
        argument given on the command line, by its envvar, by both, and by neither."""
        for p in self.f.command.params:
            if p.nargs == 1:
                continue
            op_id = next((o.id for o in self.f.ops if getattr(o, "param", None) == p.name), "nargs")
            words = ["alpha", "beta", "gamma", "delta", "omega"]
            if p.nargs > 1:
                for k in sorted({1, p.nargs - 1, p.nargs, p.nargs + 1} - {0}):
                    vals = words[:k]
                    if p.envvar:
                        self.add(op_id, "nargs", f"env-{k}-values", Invocation(env={p.envvar: " ".join(vals)}))
                    self.add(op_id, "nargs", f"config-{k}-values", Invocation(config={p.key: vals}))
                    self.add(op_id, "nargs", f"default-{k}-values", Invocation(defaults={p.name: vals}))
                self.add(op_id, "nargs", "cli-n-values", Invocation(argv=self.cli(p, [tuple(words[:p.nargs])])))
                self.add(op_id, "nargs", "none", Invocation())
            else:
                self.add(op_id, "nargs", "none", Invocation())
                for k in (1, 3):
                    self.add(op_id, "nargs", f"cli-{k}-values", Invocation(argv=tuple(words[:k])))
                if p.envvar:
                    self.add(op_id, "nargs", "env-2-values", Invocation(env={p.envvar: "alpha beta"}))
                    self.add(op_id, "nargs", "env-empty", Invocation(env={p.envvar: ""}))
                    self.add(op_id, "nargs", "cli-and-env", Invocation(argv=("gamma",), env={p.envvar: "alpha beta"}))

    def _d_config_lookup(self, o: Any) -> None:
        """v1.9 E1 (DESIGN.md §3): each lookup alone; each against the parameter's own key; an intermediate value
        that is not a mapping; a section without the parameter's key; both lookups (the order decides); the
        environment, the command line and a default override against a config value; and a config value each later
        check of the same parameter rejects."""
        p = self.f.param(o.param)
        vals = self.samples(p)
        a, b, c = (vals * 3)[0], (vals * 3)[1], (vals * 3)[2]
        if len(set(vals)) >= 3:
            a, b, c = vals[0], vals[1], vals[2]
        own = {p.key: c}
        add = lambda kind, label, *parts: self.add(o.id, kind, label, _nest_merge(*parts))  # noqa: E731
        if o.path:
            path_a = _nest(o.path, a)
            add("path", "path-only", Invocation(config=path_a))
            add("path-vs-own", "path-and-own-key", Invocation(config=path_a), Invocation(config=own))
            add("path-vs-own", "path-own-and-default", Invocation(config=path_a), Invocation(config=own),
                Invocation(defaults={p.name: b}))
            add("path-absent", "own-key-when-path-absent", Invocation(config=own))
            add("path-blocked", "path-through-a-text", Invocation(config={o.path[0]: "plain-text"}))
            if len(o.path) > 1:
                add("path-partial", "path-prefix-without-key", Invocation(config=_nest(o.path[:-1] + ("other",), a)))
        if o.section is not None:
            sec_b = {o.section: {p.key: b}}
            add("section", "section-only", Invocation(config=sec_b))
            add("section-vs-own", "section-and-own-key", Invocation(config=sec_b), Invocation(config=own))
            add("section-vs-own", "section-own-and-default", Invocation(config=sec_b), Invocation(config=own),
                Invocation(defaults={p.name: a}))
            add("section-absent", "section-without-the-key", Invocation(config={o.section: {"other_key": b}}))
            add("section-blocked", "section-is-a-text", Invocation(config={o.section: "plain-text"}))
        if o.path and o.section is not None:
            add("order", "path-and-section", Invocation(config=_nest(o.path, a)), Invocation(config={o.section: {p.key: b}}))
            add("order", "path-section-and-own", Invocation(config=_nest(o.path, a)),
                Invocation(config={o.section: {p.key: b}}), Invocation(config=own))
        first = _nest(o.path, a) if o.path else {o.section: {p.key: a}}
        if p.envvar:
            add("precedence", "env-over-config", Invocation(env={p.envvar: self.env_text(p, b)}), Invocation(config=first))
        add("precedence", "cli-over-config", Invocation(argv=self.cli(p, [b])), Invocation(config=first))
        add("precedence", "config-over-default", Invocation(defaults={p.name: b}), Invocation(config=first))
        bad = next((x for x in ("zz-outsider", "!!", "a" * 40, "-5", "") if self._config_value_fails(p, o, x)), None)
        if bad is not None:
            if o.path:
                add("checked", "path-value-checked", Invocation(config=_nest(o.path, bad)))
                add("own-checked", "path-accepted-own-rejected", Invocation(config=_nest(o.path, a)),
                    Invocation(config={p.key: bad}))
            if o.section is not None:
                add("checked", "section-value-checked", Invocation(config={o.section: {p.key: bad}}))
                add("own-checked", "section-accepted-own-rejected", Invocation(config={o.section: {p.key: b}}),
                    Invocation(config={p.key: bad}))
            if o.path and o.section is not None:  # the order decides which value is checked
                add("order-checked", "path-rejected-section-accepted", Invocation(config=_nest(o.path, bad)),
                    Invocation(config={o.section: {p.key: b}}))
                add("order-checked", "path-accepted-section-rejected", Invocation(config=_nest(o.path, a)),
                    Invocation(config={o.section: {p.key: bad}}))

    def _d_default_rule(self, o: Any) -> None:
        """v1.9 E3 (DESIGN.md §5): nothing given; one and three values given; values from the environment and the
        configuration; a default override with a given value; a given value equal to a default item."""
        p = self.f.param(o.param)
        vals = self.samples(p)
        v0, v1, v2 = (vals * 3)[0], (vals * 3)[1], (vals * 3)[2]
        d = tuple(p.default or ())
        self.add(o.id, "extend-none", "nothing-given", Invocation())
        self.add(o.id, "extend-one", "one-given", Invocation(argv=self.cli(p, [v0])))
        self.add(o.id, "extend-many", "three-given", Invocation(argv=self.cli(p, [v0, v1, v2])))
        if p.envvar:
            self.add(o.id, "extend-env", "given-from-env", Invocation(env={p.envvar: self.env_text(p, [v1, v0])}))
        self.add(o.id, "extend-config", "given-from-config", Invocation(config={p.key: [v2]}))
        self.add(o.id, "extend-override", "default-override-and-given",
                 Invocation(argv=self.cli(p, [v0]), defaults={p.name: [v1]}))
        if d:
            self.add(o.id, "extend-dup", "given-equals-a-default-item", Invocation(argv=self.cli(p, [d[0]])))

    def _config_value_fails(self, p: ParamSpec, o: Any, value: str) -> bool:
        inv = Invocation(config=_nest(o.path, value) if o.path else {o.section: {p.key: value}})
        try:
            res = self.interp.run(inv)
        except Unsupported:
            return False
        return res.error is not None

    def _d_extension(self, o: Any) -> None:  # Phase 2 Stage 7: the extension's own boundary cases
        from repoforge.ir import extensions

        ext = extensions.get(o.ext)
        ext.derive(self, o, ext.parse_args(o.args))

    def _d_activate(self, o: Any) -> None:
        """Phase 1: what an occurrence stands for. Nothing given (the declared default, maybe a sentinel); one
        occurrence; for a flag with an envvar a truthy, a falsy and an arbitrary word; for an optional-value
        option a bare occurrence at the end, a bare one followed by another option, and one with a value."""
        p = self.f.param(o.param)
        self.add(o.id, "activation", "nothing-given", Invocation())
        if p.kind == "flag":
            self.add(o.id, "activation", "given", Invocation(argv=(p.decls[-1],)))
            if p.secondary:
                self.add(o.id, "activation", "secondary-given", Invocation(argv=(p.secondary[-1],)))
            if p.envvar:
                for label, text in (("env-truthy", "1"), ("env-falsy", "0"), ("env-word", "yes")):
                    self.add(o.id, "activation-env", label, Invocation(env={p.envvar: text}))
            return
        if p.has_flag_value:
            other = next((q for q in self.f.command.params if q.name != p.name and q.kind == "option"
                          and not q.has_flag_value), None)
            bare = (p.decls[-1],)
            self.add(o.id, "optional-value", "bare-at-end", Invocation(argv=bare))
            if other is not None:
                self.add(o.id, "optional-value", "bare-before-option",
                         Invocation(argv=bare + self.cli(other, [self.samples(other)[0]])))
            self.add(o.id, "optional-value", "with-value", Invocation(argv=(p.decls[-1], "given")))
            if p.multiple:
                self.add(o.id, "optional-value", "bare-value-bare",
                         Invocation(argv=bare + (p.decls[-1], "given") + bare))

    def _d_help_option(self, o: Any) -> None:
        """Phase 2 (Stage 4): each eager name alone (the implicit help option's names, declared help options, exit
        options); every ordered pair of two different eager parameters; the implicit help option before and after
        an ordinary option with a value."""
        from repoforge.ir.interpreter import help_names

        eager = [(n, (n,)) for n in help_names(self.f)]
        eager += [(p.name, (p.decls[-1],)) for p in self.f.command.params if p.kind in ("help", "exit")]
        for label, argv in eager:
            self.add(o.id, "eager", f"only-{label.strip('-')}", Invocation(argv=argv))
        firsts = {}
        for label, argv in eager:  # one representative per parameter (the implicit option counts as one)
            key = "help" if label.startswith("-") else label
            firsts.setdefault(key, (label, argv))
        reps = list(firsts.values())
        for (la, a), (lb, b) in itertools.permutations(reps, 2):
            self.add(o.id, "eager-order", f"{la.strip('-')}-then-{lb.strip('-')}", Invocation(argv=a + b))
        hn = help_names(self.f)
        other = next((q for q in self.f.command.params if q.kind == "option" and not q.has_flag_value), None)
        if hn and other is not None:
            val = self.cli(other, [self.samples(other)[0]])
            self.add(o.id, "eager-vs-value", "help-after-value", Invocation(argv=val + (hn[0],)))
            self.add(o.id, "eager-vs-value", "help-before-value", Invocation(argv=(hn[0],) + val))

    def _d_prompt(self, o: Any) -> None:
        """Phase 2 (Stage 5): nothing given and an answer typed; nothing given and an empty answer (the default);
        a value from the command line, the environment or the default map (no prompt)."""
        p = self.f.param(o.param)
        v = self.samples(p)[0]
        prompting = [q.name for q in self.f.command.params if q.attrs.get("prompt")]

        def answers(mine: str | None) -> tuple[str, ...]:
            # every other prompt (declaration order) takes its default with an empty answer
            return tuple(("" if q != p.name else mine) for q in prompting if q != p.name or mine is not None)

        typed = v if p.type == "Choice" else "typed"
        self.add(o.id, "prompt", "answer-typed", Invocation(input=answers(typed)))
        self.add(o.id, "prompt", "empty-answer", Invocation(input=answers("")))
        self.add(o.id, "prompt", "config-is-prompt-default", replace(self.supply(p, "config", v), input=answers("")))
        for source in ("cli", "env"):
            if source == "env" and not p.envvar:
                continue
            inv = self.supply(p, source, v)
            self.add(o.id, "no-prompt", f"{source}-given", replace(inv, input=answers(None)))

    def _d_resolve_precedence(self, o: Any) -> None:
        p = self.f.param(o.param)
        vals = self.samples(p)
        per_source = {s: vals[i % len(vals)] for i, s in enumerate(o.order)}
        if p.kind == "flag":  # alternate values so the winning source is visible in the output
            per_source = {s: (s == "cli" or i % 2 == 0) for i, s in enumerate(o.order)}
        for s in o.order:
            if s == "default" and p.nargs == -1:  # Phase 3: a variadic argument cannot declare a default
                self.add(o.id, "single-source", "default-only", Invocation())
            elif s == "default":
                self.add(o.id, "single-source", "default-only", Invocation(defaults={p.name: per_source[s]}
                                                                           if p.kind != "flag" else {}))
            else:
                self.add(o.id, "single-source", f"{s}-only", self.supply(p, s, per_source[s]))
        for a, b in itertools.combinations(o.order, 2):
            if "default" in (a, b) and p.kind == "flag":
                continue
            self.add(o.id, "source-pair", f"{a}-and-{b}", self.merge(self.supply(p, a, per_source[a]),
                                                                    self.supply(p, b, per_source[b])))

    def _d_merge(self, o: Any) -> None:
        """Phase 1: a shared destination. Nothing given; each member alone; every ordered pair on the command
        line; each member from env; the destination from default_map, alone and against each member."""
        ps = [self.f.param(n) for n in o.params]
        self.add(o.id, "none", "none-given", Invocation())
        for p in ps:
            self.add(o.id, "alone", f"only-{p.name}", self.supply(p, "cli", self.samples(p)[0]))
            if p.envvar:
                self.add(o.id, "env", f"{p.name}-from-env", self.supply(p, "env", self.samples(p)[0]))
        for a, b in itertools.permutations(ps, 2):
            self.add(o.id, "pair", f"{a.name}-then-{b.name}",
                     self.merge(self.supply(a, "cli", self.samples(a)[0]), self.supply(b, "cli", self.samples(b)[0])))
            if a.envvar:
                self.add(o.id, "pair-source", f"{a.name}-env-{b.name}-cli",
                         self.merge(self.supply(a, "env", self.samples(a)[0]),
                                    self.supply(b, "cli", self.samples(b)[0])))
        sample = self.samples(ps[0])[0]
        cfg = bool(sample) if ps[0].kind == "flag" else sample
        self.add(o.id, "config", "dest-from-config", Invocation(config={ps[0].key: cfg}))
        for p in ps:
            self.add(o.id, "config", f"config-and-{p.name}",
                     self.merge(Invocation(config={p.key: cfg}), self.supply(p, "cli", self.samples(p)[0])))

    def _d_record_state(self, o: Any) -> None:
        p = self.f.param(o.param)
        v = self.samples(p)[0]
        sources = [x.source for x in self.f.ops if x.op == "read_source" and x.param == p.name] or ["cli", "default"]
        for s in sources:
            inv = Invocation() if s == "default" else self.supply(p, s, v)
            self.add(o.id, "state", f"source-{s}", inv)

    def _explicit_ways(self, p: ParamSpec, sources: tuple[str, ...]) -> list[tuple[str, Invocation]]:
        v = self.samples(p)[0]
        ways = [("cli", self.supply(p, "cli", v))]
        if "env" in sources and p.envvar:
            ways.append(("env", self.supply(p, "env", v)))
            if p.kind == "flag":
                ways.append(("env-false", Invocation(env={p.envvar: "0"})))
        if p.secondary:
            ways.append(("cli-secondary", Invocation(argv=(p.secondary[-1],))))
        return ways

    def _non_explicit(self, p: ParamSpec) -> list[tuple[str, Invocation]]:
        v = self.samples(p)[0]
        return [("config", self.supply(p, "config", v)), ("default", self.supply(p, "default", v))]

    def _d_conflict(self, o: Any) -> None:
        ps = [self.f.param(n) for n in o.params]
        for p in ps:
            self.add(o.id, "alone", f"{p.name}-alone", self.supply(p, "cli", self.samples(p)[0]))
        for a, b in itertools.combinations(ps, 2):
            ia, ib = self.supply(a, "cli", self.samples(a)[0]), self.supply(b, "cli", self.samples(b)[0])
            self.add(o.id, "pair", f"{a.name}-then-{b.name}", self.merge(ia, ib))
            self.add(o.id, "pair", f"{b.name}-then-{a.name}", self.merge(ib, ia))
            for (wa, xa), (wb, xb) in itertools.product(self._explicit_ways(a, o.explicit_sources),
                                                        self._explicit_ways(b, o.explicit_sources)):
                if wa == wb == "cli":
                    continue
                self.add(o.id, "pair-source", f"{a.name}-{wa}-{b.name}-{wb}", self.merge(xa, xb))
            for (wa, xa), (wb, xb) in [*((x, ("cli", ib)) for x in self._non_explicit(a)),
                                       *((("cli", ia), y) for y in self._non_explicit(b))]:
                self.add(o.id, "non-explicit", f"{a.name}-{wa}-{b.name}-{wb}", self.merge(xa, xb))

    def _d_require_together(self, o: Any) -> None:
        ps = [self.f.param(n) for n in o.params]
        self.add(o.id, "none", "none-given", Invocation())
        everyone = self.merge(*(self.supply(p, "cli", self.samples(p)[0]) for p in ps))
        self.add(o.id, "all", "all-given", everyone)
        self.add(o.id, "all", "all-given-reversed", self.merge(*(self.supply(p, "cli", self.samples(p)[0])
                                                                 for p in reversed(ps))))
        for p in ps:
            self.add(o.id, "alone", f"only-{p.name}", self.supply(p, "cli", self.samples(p)[0]))
            others = [q for q in ps if q is not p]
            self.add(o.id, "missing", f"all-but-{p.name}",
                     self.merge(*(self.supply(q, "cli", self.samples(q)[0]) for q in others)))
            if p.envvar and "env" in o.explicit_sources:
                self.add(o.id, "mixed-source", f"{p.name}-from-env",
                         self.merge(self.supply(p, "env", self.samples(p)[0]),
                                    *(self.supply(q, "cli", self.samples(q)[0]) for q in others)))
            for way, inv in self._non_explicit(p):
                self.add(o.id, "non-explicit", f"{p.name}-from-{way}",
                         self.merge(inv, *(self.supply(q, "cli", self.samples(q)[0]) for q in others)))

    def _d_accumulate(self, o: Any) -> None:
        p = self.f.param(o.param)
        if o.max_count is None:
            # Phase 1: an unbounded accumulate collects every occurrence (none, one, repeated, mixed)
            vals = self.samples(p)
            self.add(o.id, "repeat", "two-uses", Invocation(argv=self.cli(p, [vals[0], vals[-1]])))
            self.add(o.id, "repeat", "three-uses", Invocation(argv=self.cli(p, [vals[0]] * 3)))
            if p.kind == "flag" and p.secondary:
                self.add(o.id, "repeat", "primary-and-secondary", Invocation(argv=self.cli(p, [True, False])))
                self.add(o.id, "repeat", "secondary-then-primary", Invocation(argv=self.cli(p, [False, True])))
            return
        vals = self.samples(p)
        for n in (o.max_count - 1, o.max_count, o.max_count + 1):
            if n < 0:
                continue
            items = [vals[i % len(vals)] for i in range(n)]
            self.add(o.id, f"max{n - o.max_count:+d}".replace("+0", "").replace("max", "max" if n != o.max_count
                                                                                  else "max"),
                     f"{n}-uses", Invocation(argv=self.cli(p, items) if not p.count else self.cli(p, [True] * n)))
            if "env" in o.count_sources and p.envvar and not p.count:
                self.add(o.id, "env-uses", f"{n}-uses-from-env",
                         Invocation(env={p.envvar: self._env_list(p, items)}))

    def _env_list(self, p: ParamSpec, items: list[str]) -> str:
        sep = next((x.grammar.separator for x in self.f.ops if x.op == "parse" and x.param == p.name
                    and x.grammar.kind == "list_with_separator" and "env" in x.grammar.sources), " ")
        return sep.join(items)

    def _d_validate(self, o: Any) -> None:
        p = self.f.param(o.param)
        pr = o.predicate
        if pr.kind == "range":
            for which, b in (("min", pr.min), ("max", pr.max)):
                if b is None:
                    continue
                for d in (-1, 0, 1):
                    n = b + d
                    if n < 0:
                        continue
                    self.add(o.id, f"{which}{'n-1' if d < 0 else 'n+1' if d > 0 else 'n'}".replace("minn", "min-n")
                             .replace("maxn", "max-n"), f"{which}-{n}", Invocation(argv=self.cli(p, [self.text_for(p, n)])))
        elif pr.kind == "one_of":
            for v in pr.values:
                self.add(o.id, "member", f"member-{v}", Invocation(argv=self.cli(p, [v])))
            self.add(o.id, "outsider", "outsider", Invocation(argv=self.cli(p, ["zz-outsider"])))
        elif pr.kind == "length" and pr.applies_to == "value":
            # Phase 5 (P5-D5): the length of one string value (no existing spec uses it; ``items`` is unchanged).
            # Strings of n-1, n and n+1 characters at each bound; when the same parameter is stripped first, the
            # interaction: a padded value too short once stripped, and a padded value long enough.
            stripped = any(x.op == "transform" and x.param == p.name and x.fn.kind == "strip" for x in self.f.ops)
            for which, b in (("min", pr.min), ("max", pr.max)):
                if b is None:
                    continue
                for d in (-1, 0, 1):
                    n = b + d
                    if n < 0:
                        continue
                    self.add(o.id, f"{which}-n{d:+d}".replace("+0", ""), f"{which}-{n}-chars",
                             Invocation(argv=self.cli(p, ["abcdefghijklmnopqrstuvwxyz"[:n] or "z" * n])))
                if stripped and b > 0:
                    short = "  " + "q" * (b - 1 if which == "min" else b + 1) + "  "
                    self.add(o.id, f"{which}-padded", f"{which}-padded-{len(short.strip())}-chars",
                             Invocation(argv=self.cli(p, [short])))
                    if p.envvar:
                        self.add(o.id, f"{which}-padded-env", f"{which}-padded-env",
                                 Invocation(env={p.envvar: short}))
            if pr.skip_when_default:
                self.add(o.id, "default", "nothing-given", Invocation())
        elif pr.kind == "length":
            vals = self.samples(p)
            for which, b in (("min", pr.min), ("max", pr.max)):
                if b is None:
                    continue
                for d in (-1, 0, 1):
                    n = b + d
                    if n < 0:
                        continue
                    items = [vals[i % len(vals)] for i in range(n)]
                    self.add(o.id, f"{which}-n{d:+d}".replace("+0", ""), f"{which}-{n}-items",
                             Invocation(argv=self.cli(p, items)))
            if pr.skip_when_default:
                self.add(o.id, "default", "nothing-given", Invocation())
        elif pr.kind == "suffix":  # v1.9 E6 (DESIGN.md §8)
            first, last = pr.values[0], pr.values[-1]
            for v in pr.values:
                self.add(o.id, "suffix-hit", f"ends-{v.lstrip('.')}", Invocation(argv=self.cli(p, [f"notes{v}"])))
            self.add(o.id, "suffix-case", "upper-case-extension", Invocation(argv=self.cli(p, [f"NOTES{first.upper()}"])))
            self.add(o.id, "suffix-case", "mixed-case-extension",
                     Invocation(argv=self.cli(p, [f"notes{last[:2].upper()}{last[2:]}"])))
            self.add(o.id, "suffix-bare", "only-the-extension", Invocation(argv=self.cli(p, [first])))
            self.add(o.id, "suffix-miss", "extension-with-more", Invocation(argv=self.cli(p, [f"notes{first}x"])))
            self.add(o.id, "suffix-miss", "extension-in-the-middle",
                     Invocation(argv=self.cli(p, [f"notes{first}.bak"])))
            self.add(o.id, "suffix-miss", "extension-without-dot", Invocation(argv=self.cli(p, [f"notes{first[1:]}"])))
            self.add(o.id, "suffix-miss", "no-dot", Invocation(argv=self.cli(p, ["notes"])))
            self.add(o.id, "suffix-miss", "other-extension", Invocation(argv=self.cli(p, ["notes.exe"])))
            self.add(o.id, "suffix-miss", "empty", Invocation(argv=self.cli(p, [""])))
            if p.envvar:
                self.add(o.id, "suffix-env", "extension-from-env", Invocation(env={p.envvar: f"env{last}"}))
                self.add(o.id, "suffix-env", "miss-from-env", Invocation(env={p.envvar: "env.exe"}))
            if p.kind == "option" and not p.multiple:
                self.add(o.id, "suffix-config", "extension-from-config", Invocation(config={p.key: f"cfg{first}"}))
                self.add(o.id, "suffix-config", "miss-from-config", Invocation(config={p.key: "cfg.exe"}))
            if any(x.op == "transform" and x.param == p.name and x.fn.kind == "strip" for x in self.f.ops):
                self.add(o.id, "suffix-strip", "padded-extension", Invocation(argv=self.cli(p, [f"  notes{first}  "])))
        elif pr.kind == "regex":
            # SG2-D17: the mismatch must fail at this node, not at an earlier validate of the same value (a minimum
            # length of 3 rejects "!!" first and leaves the pattern dead). "!!" stays first, so specs where it
            # already decides keep exactly the same case.
            cands = ["!!"] + ["!" * n for n in range(3, 13)] + ["#" * n for n in range(2, 13)]
            pick = next((c for c in cands if self._fails_at(p, c, o.id)), "!!")
            self.add(o.id, "mismatch", "mismatch", Invocation(argv=self.cli(p, [pick])))

    def _fails_at(self, p: ParamSpec, value: str, op_id: str) -> bool:
        try:
            res = self.interp.run(Invocation(argv=self.cli(p, [value])))
        except Unsupported:
            return False
        return res.error is not None and res.error.op_id == op_id

    def _d_transform(self, o: Any) -> None:
        p = self.f.param(o.param)
        fn = o.fn
        if fn.kind == "lower":
            self.add(o.id, "mixed-case", "mixed-case", Invocation(argv=self.cli(p, ["MiXeD"])))
            # as for strip (SG2-D11): with a membership check, only an upper-cased *accepted* value shows the lower
            known = [v for x in self.f.ops if x.op == "validate" and x.param == p.name
                     and x.predicate.kind == "one_of" for v in x.predicate.values]
            if self.f.provenance == "world-gap" and known and known[0] != known[0].upper():  # older runs replay
                self.add(o.id, "mixed-member", f"upper-{known[0]}", Invocation(argv=self.cli(p, [known[0].upper()])))
        elif fn.kind == "strip":
            self.add(o.id, "padded", "padded", Invocation(argv=self.cli(p, ["  padded  "])))
            # SG2-D11: with a membership check on the same parameter, only a padded *accepted* value shows the strip
            # (a padded unknown word is rejected either way)
            members = [v for x in self.f.ops if x.op == "validate" and x.param == p.name
                       and x.predicate.kind == "one_of" for v in x.predicate.values]
            if members:
                self.add(o.id, "padded-member", f"padded-{members[0]}",
                         Invocation(argv=self.cli(p, [f"  {members[0]}  "])))
        else:
            for b in (fn.min, fn.max):
                if b is not None:
                    for d in (-1, 0, 1):
                        self.add(o.id, f"clamp-n{d:+d}".replace("+0", ""), f"clamp-{b + d}",
                                 Invocation(argv=self.cli(p, [str(b + d)])))

    def _d_parse(self, o: Any) -> None:
        p = self.f.param(o.param)
        g = o.grammar
        add = lambda kind, label, text: self.add(o.id, kind, label, Invocation(argv=self.cli(p, [text])))  # noqa: E731
        if g.kind == "number_with_units":
            syms = [u for u, _ in g.units]
            for u in syms:
                add("valid-unit", f"unit-{u}", f"1{u}")
            add("valid-all-units", "all-units", "".join(f"{i + 1}{u}" for i, u in enumerate(syms)))
            if len(syms) >= 3:
                add("valid-skip-unit", "skip-middle-units", f"1{syms[0]}5{syms[-1]}")
            if g.bare_number_unit:
                add("valid-bare", "bare-number", "90")
                add("valid-bare", "bare-zero", "0")
            add("valid-leading-zero", "leading-zero", f"007{syms[-2] if len(syms) > 1 else syms[0]}")
            add("valid-zero", "zero", f"0{syms[-1]}")
            add("valid-overfull", "count-exceeds-next-unit", f"90{syms[-2] if len(syms) > 1 else syms[0]}")
            if g.strip:
                add("valid-whitespace", "surrounding-whitespace", f"  1{syms[1 % len(syms)]} \t")
            if g.descending and len(syms) >= 2:
                add("invalid-order", "units-out-of-order", f"30{syms[-2]}1{syms[-3] if len(syms) > 2 else syms[0]}")
                add("invalid-order", "smallest-first", f"5{syms[-1]}1{syms[0]}")
            if g.each_once:
                add("invalid-repeat", "repeated-unit", f"1{syms[1 % len(syms)]}1{syms[1 % len(syms)]}")
            if g.case_sensitive and any(u.isalpha() for u in syms):
                add("invalid-case", "uppercase-unit", f"1{syms[1 % len(syms)].upper()}")
            add("invalid-space", "internal-whitespace", f"1{syms[0]} 30{syms[-2] if len(syms) > 1 else syms[0]}")
            add("invalid-sign", "negative", f"-5{syms[-1]}")
            add("invalid-sign", "plus-sign", f"+5{syms[-1]}")
            add("invalid-decimal", "decimal", f"1.5{syms[1 % len(syms)]}")
            unknown = next(c for c in "wxyzqk" if c not in syms)
            add("invalid-unit", "unknown-unit", f"1{unknown}")
            add("invalid-tail", "unit-less-tail", f"1{syms[1 % len(syms)]}30")
            add("invalid-tail", "unit-without-number", syms[1 % len(syms)])
            add("invalid-empty", "empty", "")
            if g.strip:
                add("invalid-empty", "blank", "   ")
            if g.ascii_digits_only:
                add("invalid-digits", "non-ascii-digits", f"١٢{syms[-1]}")
            if g.max_total is not None and g.bare_number_unit:
                add("invalid-overflow", "too-large", str(g.max_total + 1))
        elif g.kind == "value_map":  # v1.9 E5 (DESIGN.md §7)
            names = [k for k, _ in g.entries]
            for k in names:
                add("map-name", f"name-{k}", k)
            add("map-case", "upper-case-name", names[0].upper())
            add("map-case", "mixed-case-name", names[-1][:1].upper() + names[-1][1:])
            add("map-space", "padded-name", f"  {names[0]} ")
            add("map-miss", "unknown-name", "zz-unknown")
            add("map-miss", "name-prefix", names[0][:-1] or "x")
            add("map-miss", "name-with-suffix", names[0] + "x")
            add("map-miss", "empty", "")
            add("map-miss", "number-text", str(g.entries[0][1]))
            if p.envvar:
                self.add(o.id, "map-env", "name-from-env", Invocation(env={p.envvar: names[1]}))
            self.add(o.id, "map-config", "name-from-config", Invocation(config={p.key: names[-1]}))
            self.add(o.id, "map-config", "number-from-config", Invocation(config={p.key: g.entries[1][1]}))
            self.add(o.id, "map-config", "unmapped-number-from-config",
                     Invocation(config={p.key: max(v for _, v in g.entries) + 1}))
            self.add(o.id, "map-default", "name-as-default", Invocation(defaults={p.name: names[0]}))
        elif g.kind == "key_value":
            add("valid", "pair", "name=value")
            add("valid", "empty-value", "name=")
            add("valid", "separator-in-value", f"name=a{g.separator}b")
            if g.strip:
                add("valid", "padded", "  name=value ")
            add("invalid", "no-separator", "novalue")
            add("invalid", "empty-key", f"{g.separator}value")
            add("invalid", "bad-key", f"1name{g.separator}value")
            add("invalid", "empty", "")
        elif g.kind == "list_with_separator" and p.envvar and "env" in g.sources:
            s = g.separator
            pool = self.samples(p)
            a, b = pool[0], pool[1 % len(pool)]
            for label, text in (("two-items", f"{a}{s}{b}"), ("spaces", f" {a} {s} {b} "),
                                ("empty-item", f"{a}{s}{s}{b}"), ("one-item", a), ("trailing", f"{a}{s}")):
                self.add(o.id, "env-list", label, Invocation(env={p.envvar: text}))

    # --- guards: the fixture without the new keywords behaves as before ---------------------------

    def _guards(self) -> None:
        if not any(a.kind == "new_parameter" for a in self.f.api):
            return
        violating = [c for c in self.cases if not c.plain]
        cfg_ops = {o.id for o in self.f.ops if o.op in ("config_lookup", "default_rule")}
        if cfg_ops:  # v1.9 E1, E3: the keywords switch on only the lookup (the extension): only its cases are guarded
            violating = [c for c in violating if c.op_id in cfg_ops]
        picked = 0
        for c in violating:
            try:
                out = self.interp.run(c.inv)
            except Unsupported:
                continue
            if out.ok:
                continue
            self.add(c.op_id, "guard", f"without-keyword-{c.label}", c.inv, plain=True)
            picked += 1
            if picked >= 3:
                break
        self._transform_guards()
        self._config_guards()
        self._default_guards()

    def _default_guards(self) -> None:
        """v1.9 E3: without its keyword a repeatable option's given values replace the default, so each extend case
        whose outcome differs on the fixture without the keyword is guarded (an implementation that always
        extends fails it). Two at most."""
        dops = [o.id for o in self.f.ops if o.op == "default_rule"]
        if not dops:
            return
        plain = Interpreter(self.plain_feature())
        picked = 0
        for c in [c for c in self.cases if not c.plain and c.op_id in dops and c.kind in ("extend-one", "extend-env")]:
            try:
                full, bare = self.interp.run(c.inv), plain.run(c.inv)
            except Unsupported:
                continue
            if (bare.values, bare.error) != (full.values, full.error) and picked < 2:
                self.add(c.op_id, "guard", f"without-keyword-{c.label}", c.inv, plain=True)
                picked += 1

    def _config_guards(self) -> None:
        """v1.9 E1: without its keywords a parameter reads only its own key, so each lookup's own case, run on the
        fixture without the keywords, gives the declared default (an implementation that always reads the path or
        the section fails it)."""
        cops = [o.id for o in self.f.ops if o.op == "config_lookup"]
        if not cops:
            return
        plain = Interpreter(self.plain_feature())
        for op_id in cops:
            for c in [c for c in self.cases if not c.plain and c.op_id == op_id and c.kind in ("path", "section")]:
                try:
                    full, bare = self.interp.run(c.inv), plain.run(c.inv)
                except Unsupported:
                    continue
                if (bare.values, bare.error) != (full.values, full.error):
                    self.add(op_id, "guard", f"without-keyword-{c.label}", c.inv, plain=True)

    def _transform_guards(self) -> None:
        """SG2-D19: a transform the new keyword switches on is guarded too: its own case, run without the keyword,
        must leave the value as given. The guards above come only from rejected inputs, so a transform-only feature
        had none, and an implementation that always transforms passed every feature test. One per transform op;
        only where the outcome without the keyword differs (where it does not, no implementation can be caught). The
        expected outcome is the fixture's without the keyword: for a Choice, a padded member is rejected."""
        tops = [o.id for o in self.f.ops if o.op == "transform"]
        if not tops:
            return
        plain = Interpreter(self.plain_feature())
        guarded = {repr(c.inv) for c in self.cases if c.plain}  # an input already guarded is not a new guard
        for op_id in tops:
            for c in [c for c in self.cases if not c.plain and c.op_id == op_id and c.kind != "guard"
                      and repr(c.inv) not in guarded]:
                try:
                    full, bare = self.interp.run(c.inv), plain.run(c.inv)
                except Unsupported:
                    continue
                if (bare.values, bare.error) != (full.values, full.error):
                    self.add(op_id, "guard", f"without-keyword-{c.label}", c.inv, plain=True)
                    break

    # --- finish: oracle outcomes, de-duplication, public selection ------------------------------

    def plain_feature(self) -> Feature:
        data = self.f.model_dump(mode="json")
        # Phase 5 (P5-D5): a transform on a parameter that declared new keywords is that keyword's behaviour, so the
        # fixture without the keywords does not transform (no spec before Phase 5 has a transform op)
        keyworded = {p["name"] for p in data["command"]["params"] if p.get("api_args")}
        # SG2-D15: a command-level keyword owned by another class (a context setting) gates every parameter's
        # transform; without it (plain) nothing is transformed and the setting is not passed
        foreign = {a["name"] for a in data.get("api") or [] if a.get("kind") == "new_parameter"
                   and a.get("owner") not in ("Command", None) and a["name"] in (data["command"].get("api_args") or {})}
        if foreign:
            keyworded |= {p["name"] for p in data["command"]["params"]}
            data["command"]["api_args"] = {k: v for k, v in data["command"]["api_args"].items() if k not in foreign}
        # v1.9 E1: with a configuration lookup the only keywords are the lookup's; a new type's own behaviour (its
        # parse, checks and transforms) holds without them, so the fixture without the keywords keeps it
        typed_v19: set[str] = set()
        if any(o["op"] in ("config_lookup", "default_rule") for o in data["ops"]):
            new_types = {a["name"] for a in data.get("api") or [] if a.get("kind") == "new_type"}
            typed_v19 = {p["name"] for p in data["command"]["params"] if p.get("type") in new_types}
            keyworded -= typed_v19
        data["ops"] = [o for o in data["ops"] if not (o["op"] == "transform" and o.get("param") in keyworded)]
        data["command"]["params"] = [{**p, "api_args": {}} for p in data["command"]["params"]]
        # Phase 2 Stage 7: an extension op stays (its semantics read the keyword from api_args, cleared above)
        keep = {"read_source", "resolve_precedence", "record_state", "transform", "extension"}
        # Stage 7: a check the declared type or attributes already imply (Choice membership, required=True)
        # is the library's own behaviour, so it holds without the new keyword too; keep it and its error.
        params = {p["name"]: p for p in data["command"]["params"]}

        def implied(o: dict) -> bool:
            if o["op"] != "validate":
                return False
            p, pred = params.get(o["param"], {}), o["predicate"]
            if pred["kind"] == "required":
                return bool(p.get("attrs", {}).get("required"))
            return pred["kind"] == "one_of" and p.get("type") == "Choice"                 and list((p.get("type_args") or {}).get("choices", [])) == list(pred["values"])                 and pred.get("case_sensitive", True) == (p.get("type_args") or {}).get("case_sensitive", True)

        kept_checks = [o for o in data["ops"] if implied(o)
                       or (o.get("param") in typed_v19 and o["op"] in ("parse", "validate", "transform"))]
        errors = {o.get("on_error") for o in kept_checks}
        data["ops"] = [o for o in data["ops"] if o["op"] in keep or o in kept_checks
                       or (o["op"] == "format_error" and o["id"] in errors)]
        ids = {o["id"] for o in data["ops"]}
        for o in data["ops"]:
            if "after" in o:
                o["after"] = [a for a in o["after"] if a in ids]
        for o in data["ops"]:  # Phase 1: without the new API the library resolves sources in its standard order
            if o["op"] == "resolve_precedence":
                o["order"] = [s for s in ("cli", "env", "config", "default") if s in o["order"]]
        if not data["ops"]:  # a feature needs one op: read every source of the first param (= the implicit order)
            first = data["command"]["params"][0]
            sources = [s for s in ("cli", "env", "config", "default") if s != "env" or first.get("envvar")]
            data["ops"] = [{"id": f"plain_{s}", "op": "read_source", "param": first["name"], "source": s}
                           for s in sources]
        data["api"] = [a for a in data.get("api") or [] if typed_v19 and a.get("kind") == "new_type"]
        return Feature.model_validate(data)

    def finish(self) -> list[Case]:
        plain = Interpreter(self.plain_feature())
        seen: dict[tuple, Case] = {}
        out: list[Case] = []
        for c in self.cases:
            try:
                c.outcome = (plain if c.plain else self.interp).run(c.inv)
            except Unsupported:
                continue
            k = _key(c.inv, c.plain)
            if k in seen:
                seen[k].tags.append((c.op_id, c.kind))
                continue
            c.tags = [(c.op_id, c.kind)]
            seen[k] = c
            out.append(c)
        for n, c in enumerate(out, 1):
            c.case_id = f"c{n:03d}"
        # one public case per rule (op): prefer a case where that op's error is the outcome
        for op_id in dict.fromkeys(c.op_id for c in out):
            mine = [c for c in out if c.op_id == op_id and not c.plain]
            pick = next((c for c in mine if c.outcome and c.outcome.error and c.outcome.error.op_id == op_id), None)
            pick = pick or (mine[0] if mine else None)
            if pick is not None:
                pick.public = True
        return out


def derive_cases(feature: Feature) -> list[Case]:
    return Deriver(feature).derive()


def _nest(path: tuple[str, ...], value: Any) -> dict[str, Any]:
    """v1.9 E1: ``{k1: {k2: ... value}}`` for a key path."""
    node: Any = value
    for key in reversed(path):
        node = {key: node}
    return node


def _deep_merge(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    out = dict(a)
    for k, v in b.items():
        out[k] = _deep_merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def _nest_merge(*invs: Invocation) -> Invocation:
    """v1.9 E1: invocations merged, with nested configuration mappings merged key by key."""
    argv: list[str] = []
    env: dict[str, str] = {}
    cfg: dict[str, Any] = {}
    dfl: dict[str, Any] = {}
    for i in invs:
        argv += list(i.argv)
        env.update(i.env)
        cfg = _deep_merge(cfg, dict(i.config))
        dfl.update(i.defaults)
    return Invocation(argv=tuple(argv), env=env, config=cfg, defaults=dfl)


# Phase 2 Stage 2.4: every kind of observation a generated test module checks, and the deriver of its cases. The
# test renderer (adapters) and the mutant-equivalence filter (synth.mutants) both look derivers up here, so the
# filter can never compare fewer observations than the tests check (Phase 1 surprise 2). Looked up by name so a
# spy or a replacement in this module is seen by both consumers.
OBSERVERS: dict[str, str] = {"invocation": "derive_cases", "declaration": "derive_decl_cases",
                             "help": "derive_help_cases"}


def deriver(kind: str):  # noqa: ANN201 - returns one of the derive_* functions
    return globals()[OBSERVERS[kind]]


def plain_feature(feature: Feature) -> Feature:
    """The fixture without the feature's new API (what guard cases run against)."""
    return Deriver(feature).plain_feature()


@dataclass
class DeclCase:
    """Phase 1: one declaration (constructor attributes) and the interpreter's verdict on it."""

    op_id: str
    label: str
    attrs: dict[str, Any]
    error_class: str | None
    message: str | None
    case_id: str = ""
    decls: tuple[str, ...] = ("--opt",)  # Phase 3: the option strings declared


def _violate(t: Any, attrs: dict[str, Any]) -> Any:
    if t.lt is not None:
        return int(t.lt) - 1
    if t.gt_attr is not None:
        return (attrs.get(t.gt_attr) or 0) + 1
    return t.is_


def _satisfy_not(t: Any, attrs: dict[str, Any]) -> Any:
    if t.lt is not None:
        return int(t.lt)
    if t.gt_attr is not None:
        return attrs.get(t.gt_attr) or 0
    if t.is_ is None:
        return "APP_SET"  # the attribute given (any value)
    return (not t.is_) if isinstance(t.is_, bool) else None


def derive_decl_cases(feature: Feature) -> list[DeclCase]:
    """Each declare_check gives its violating declaration and one near miss per test (that test not holding).
    Expected verdicts come from the interpreter's declaration phase (repoforge.ir.interpreter.declare)."""
    from repoforge.ir.interpreter import declare

    out: list[DeclCase] = []
    seen: set[tuple] = set()
    for o in feature.ops:
        if o.op != "declare_check":
            continue
        if o.decls_rule is not None:  # Phase 3: the offending strings, and near misses that are fine
            variants = {"bare-name": [("violates", ("name",)), ("dashed", ("--name",)), ("name-and-option", ("name", "--name"))],
                        "same-flag": [("violates", ("--foo/--foo",)), ("distinct-pair", ("--foo/--no-foo",)),
                                      ("plain-flag", ("--foo",))]}[o.decls_rule]
            for label, decls in variants:
                attrs = dict(o.base)
                key = (decls, tuple(sorted((k, repr(v)) for k, v in attrs.items())))
                if key in seen:
                    continue
                seen.add(key)
                d = declare(feature, decls, attrs)
                out.append(DeclCase(op_id=o.id, label=label, attrs=attrs, error_class=d.error_class,
                                    message=d.message, decls=decls))
            continue
        bad = dict(o.base)
        for t in o.when:
            if t.gt_attr is not None and t.gt_attr not in bad:
                bad[t.gt_attr] = 1
        for t in o.when:
            bad[t.attr] = _violate(t, bad)
        variants = [("violates", bad)]
        for t in o.when:
            near = dict(bad)
            v = _satisfy_not(t, near)
            if v is None:
                near.pop(t.attr, None)
            else:
                near[t.attr] = v
            variants.append((f"without-{t.attr}", near))
        for label, attrs in variants:
            key = tuple(sorted((k, repr(v)) for k, v in attrs.items()))
            if key in seen:
                continue
            seen.add(key)
            d = declare(feature, ("--opt",), attrs)
            out.append(DeclCase(op_id=o.id, label=label, attrs=attrs, error_class=d.error_class, message=d.message))
    for n, c in enumerate(out, 1):
        c.case_id = f"d{n:03d}"
    return out


def differential_rows(feature: Feature, *, seed: int = 20261125, count: int = 40) -> list[Case]:
    """Random invocations (fixed seed, capped) with the interpreter's outcome: the differential table."""
    d = Deriver(feature)
    rng = random.Random(seed)
    interp = d.interp
    pools: dict[str, list[Any]] = {}
    for p in feature.command.params:
        if p.kind in ("help", "exit"):
            continue
        base = d.samples(p)
        extra: list[Any] = []
        g = d.grammar(p)
        if g is not None:
            extra = ["1x", "", "0", "59s", "1h1s", f"1{g.units[0][0].upper()}"]
        pools[p.name] = base + extra
    rows: list[Case] = []
    seen: set[tuple] = set()
    attempts = 0
    while len(rows) < count and attempts < count * 50:
        attempts += 1
        parts: list[Invocation] = []
        exposed = [q for q in feature.command.params if q.kind not in ("help", "exit")]  # Phase 2: eager exits
        for p in rng.sample(exposed, k=len(exposed)):
            for source in ("cli", "env", "config", "default"):
                if rng.random() < (0.45 if source == "cli" else 0.25):
                    if source == "env" and not p.envvar:
                        continue
                    if p.kind == "flag" and p.multiple:
                        # Phase 1: a multiple flag takes a list of activations (never a scalar)
                        if source == "env":
                            continue
                        k = rng.randint(1, 3)
                        v = [True if not p.secondary else rng.choice([True, False]) for _ in range(k)]
                        if source == "cli":
                            parts.append(Invocation(argv=d.cli(p, v)))
                        else:
                            parts.append(Invocation(config={p.key: v}) if source == "config"
                                         else Invocation(defaults={p.name: v}))
                        continue
                    if p.kind == "flag":
                        v: Any = rng.choice([True, False]) if source != "cli" else True
                        if source == "cli" and p.secondary and rng.random() < 0.3:
                            v = False
                    elif p.multiple:
                        k = rng.randint(1, 3)
                        v = [rng.choice(pools[p.name]) for _ in range(k)]
                        if source == "cli":
                            parts.append(Invocation(argv=d.cli(p, v)))
                            continue
                        if source == "env":
                            parts.append(Invocation(env={p.envvar: d._env_list(p, [str(x) for x in v])}))
                            continue
                        parts.append(Invocation(config={p.key: v}) if source == "config"
                                     else Invocation(defaults={p.name: v}))
                        continue
                    else:
                        v = rng.choice(pools[p.name])
                    if source == "env" and p.kind == "flag":
                        parts.append(Invocation(env={p.envvar: rng.choice(["1", "0", "true", "no"])}))
                    else:
                        parts.append(d.supply(p, source, v))
        inv = d.merge(*parts)
        k = _key(inv, False)
        if k in seen:
            continue
        try:
            outcome = interp.run(inv)
        except Unsupported:
            continue
        seen.add(k)
        rows.append(Case(op_id="*", kind="differential", label=f"row{len(rows)}", inv=inv, outcome=outcome,
                         case_id=f"d{len(rows):03d}"))
    return rows


def with_outcome(case: Case, outcome: Outcome) -> Case:
    return replace(case, outcome=outcome)



@dataclass
class HelpCase:
    """Phase 1: one fixture parameter's help record under one context, with the oracle's expected pair."""

    param_index: int
    param: str
    op_id: str
    label: str
    show_default: Any
    default_map: dict[str, Any]
    expected: Any  # (left, right) or None
    case_id: str = ""


def derive_help_cases(feature: Feature) -> list[HelpCase]:
    """Each parameter with a help record, under Context.show_default None / True / False when a default extra
    exists, and with a default_map value (True and False for a flag) when the extra reads default_map."""
    from repoforge.ir.help import HelpContext, has_record, help_record

    out: list[HelpCase] = []
    for i, p in enumerate(feature.command.params):
        frags = [o for o in feature.ops if o.op == "help_fragment" and (not o.params or p.name in o.params)]
        if not frags or not (has_record(feature, p) or any(o.slot == "hidden" for o in frags)):
            continue
        op_id = frags[0].id
        defaults = [o for o in frags if o.slot == "extra" and o.key == "default"]
        ctxs: list[tuple[str, Any, dict[str, Any]]] = [("plain", None, {})]
        if defaults:
            ctxs += [("ctx-show-default", True, {}), ("ctx-hide-default", False, {})]
            if any(o.default_from == "default_map" for o in defaults):
                vals = [True, False] if p.kind == "flag" else ["mapped"]
                ctxs += [(f"default-map-{v}".lower(), None, {p.key: v}) for v in vals]
        for label, sd, dm in ctxs:
            exp = help_record(feature, p.name, HelpContext(show_default=sd, default_map=dm))
            out.append(HelpCase(param_index=i, param=p.name, op_id=op_id, label=label, show_default=sd,
                                default_map=dm, expected=exp))
    # Phase 2 (Stage 4): the help option records (the implicit one when its names have a fixed order; declared ones)
    if any(o.op == "help_option" for o in feature.ops):
        from repoforge.ir.help import help_names_ordered, help_option_record
        from repoforge.ir.interpreter import HELP

        op_id = next(o.id for o in feature.ops if o.op == "help_option")
        if help_option_record(feature) is not None and help_names_ordered(feature):
            out.append(HelpCase(param_index=-1, param=HELP, op_id=op_id, label="implicit", show_default=None,
                                default_map={}, expected=help_option_record(feature)))
        for i, p in enumerate(feature.command.params):
            if p.kind == "help":
                out.append(HelpCase(param_index=i, param=p.name, op_id=op_id, label="declared", show_default=None,
                                    default_map={}, expected=help_record(feature, p.name, HelpContext())))
    for n, c in enumerate(out, 1):
        c.case_id = f"h{n:03d}"
    return out
