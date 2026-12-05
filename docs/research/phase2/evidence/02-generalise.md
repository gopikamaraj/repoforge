# Stage 2: version eras, multi-site bindings, version-aware anchors

## 2.1 The click version is a spec input

- **IR.** A feature may carry `target: {repo, version}` (`models.Target`). The era is derived from the version by the adapter's ordered table (`src/repoforge/adapters/click_bindings/eras.py`), through a generic registry in core (`src/repoforge/ir/eras.py`, which names no repository). A spec without a target means the pin, exactly as before; every Phase 0 and Phase 1 pin spec is unchanged.
- **Baseline per era**: flag activation (`unset_flag_value`), the `default=True` sentinel, envvar reading, the unset default of a non-boolean flag, a `default_map` value of `True` on a non-boolean flag, whether a non-boolean flag is typed by its `flag_value`, `None`-default normalisation, and the help settings/renderings. A spec states only its feature's **delta**; every rule it leaves out comes from its era. The `activate` fields that used to name an older era's rule (`not_default`, `non-bool-truthy`, `flag_value_if_set`) are still accepted (backward compatible), but no migrated spec needs them.
- **Target version** = the release the commit ships in (lowest release tag containing it; P2-D8). A development commit's package version is often the previous release, which put 9caedb92 in the wrong era.
- **Era boundaries** (CHANGES entries, then refined by the laws; P2-D10): 7 (< 8.0), 8.0, 8.1, 8.2 (8.2.0–8.2.1), 8.2.2, 8.3 (8.3.0–8.3.2), 8.3.3 (to the pin).

### Era laws (`scripts/research/p2_era_laws.py`, `02/era-laws/`, log `02/era-laws.log`)

Three probe specs (`specs/click/era-probe/`: flags, None defaults, help records) whose rules all come from the era (no explicit values) are given `target.version = <release>`, and their generated tests (derived cases plus 40 differential rows, seed 20261127) run in Docker against the release tag. Black-box only (P2-D7).

| release | era | era-flags | era-defaults | era-help |
|---|---|---|---|---|
| 7.1.2 | 7 | 62/62 | **38/52** (known gap) | 68/68 |
| 8.0.0, 8.0.4 | 8.0 | 62/62 | 52/52 | 68/68 |
| 8.1.0, 8.1.8 | 8.1 | 62/62 | 52/52 | 68/68 |
| 8.2.0, 8.2.1 | 8.2 | 62/62 | 52/52 | 68/68 |
| 8.2.2 | 8.2.2 | 62/62 | 52/52 | 68/68 |
| 8.3.0, 8.3.1, 8.3.2 | 8.3 | 62/62 | 52/52 | 68/68 |
| 8.3.3, 8.4.0, 8.5.1 | 8.3.3 | 62/62 | 52/52 | 68/68 |

**41 of 42 law runs pass.** The one failure is era 7's known gap: at 7.1.2, a `multiple` option given a `default_map` list raises a composite-type `TypeError` (14 rows). It is recorded, not fixed, because era-stress is reported but not targeted.

How the table was reached (each round's raw output is kept in `02/era-probe-r1`, `-r2`, `-r3`, `-help-r1`, `-help-r2`, `-7-r2..r4`):
1. Round 1 used the Phase 1 values plus the CHANGES boundaries: 8.2.0 and 8.3.x already matched. 8.0/8.1 failed on non-boolean flag envvars (the text is passed verbatim, new rule `env: raw`) and on a flag's explicit `default=None` (it stays `None`). 8.2.2 failed 58 of 62: its rules differ from 8.2.0 in activation, sentinel and envvar reading, plus `unset_default: false`. So 8.2.2 became its own era.
2. Round 2 (13 releases): only 8.2.2 failed (6 rows). There, a `default_map` value `True` activates a non-boolean flag (`config_true: flag_value`), while a declared `default=True` does not.
3. Help round 1: 8.0 shows the default when **either** `Option.show_default` or `Context.show_default` is true (`settings_combine: or`); 8.1+ uses precedence, option over context.
4. Era 7 (three rounds): no typing of non-boolean flags by `flag_value`, sentinel `non-bool-truthy`, envvar `raw`.

### Migration (`scripts/research/p2_migrate.py`, P2-D9)

| spec set | mode | result |
|---|---|---|
| Phase 1 dev replay specs (17, `specs/click/replay/`, in place) | preserve | target added; explicit deltas left: **1** (6c4a77ba: the non-boolean-only sentinel, reverted before 8.3.0) |
| Phase 1 held-out specs (9, now dev; written to `specs/click/p2-dev/`, originals untouched) | native | target added; every explicit activation value dropped. 9caedb92 had four values from the Phase 1 author's era guess (`not_default`, `non-bool-truthy`); 06847da9 had `all-flags`, which equals its era's rule |

## 2.2 Multi-site bindings

`synth/compile.py` now fills each binding's holes **jointly**: at most **200** fillings per binding are enumerated (product order), and the search runs over the bindings' fillings in the same order a product over all holes would. A binding with ≤ 200 fillings is therefore searched exactly as in Phase 1. A template declares its anchors (at most **3**; more is `unresolved`). Every replay record now has `complete.compile.bindings[*]` with `space`, `bound` (200), `enumerated`, the chosen filling (`chosen.index`, `chosen.values`) and the anchor alternative resolved.

New multi-site template: `help:show-default-precedence` edits **2 anchors**, `Option.__init__` (keyword `show_default` defaults to `None`, via the new `SetKeywordDefault` edit) and the help extra (`self.show_default or ctx.show_default` becomes "option unless None, else context"). A parent that ORs the two settings is native when the spec's era ORs them (8.0), or when the equivalence filter cannot tell OR from precedence on the spec's fixture. Two further single-site help units are new: `help:hide-empty-default` (new `GuardStatementContaining` edit) and `help:bool-flag-false`. The Phase 1 units `help:dedent` and `help:empty-string` now fire only when their behaviour is observable (multi-line help text; an empty-string default). At 8.0-era parents they used to edit code that no test could see.

## 2.3 Version-aware anchors (`adapters/click_bindings/anchors.py`, history in `02/anchors.md`)

An anchor rule is an ordered list of alternatives tried at the parent; the first that resolves is used and recorded. `scripts/research/p2_anchor_history.py` derives the alternatives' history from the full clone: for each needle, `git log -S` over `src/click/core.py` and `click/core.py` (rename tracking across the move), and at every release from 7.0 to 8.5.1, the binding's own method-level resolution.

| rule | alternatives (in order) | resolves at |
|---|---|---|
| `flag-default-sentinel` | 1. `Option.get_default` if-test `value is True ... is_flag`; 2. `Option.__init__` statement holding `self.default = False` (alignment inserted after it) | alt 2 at 7.0–7.1.2 and 8.1.4–8.3.1; alt 1 at 8.3.2–8.4.2; **none** at 8.0.0–8.1.3 and 8.5.x (no binding there: the rule is only bound where an alternative exists) |
| `help-show-default` | 1. `Option.get_help_extra`; 2. `Option.get_help_record` (the OR of the two settings) | alt 2 at 7.1–8.1.8; alt 1 at 8.2.0–8.5.1 |

06847da9's parent resolves the sentinel rule by **alternative 2** (the commit itself added that alignment in `Option.__init__`; Phase 1's binding knew only alternative 1). bb7be1f6 still resolves by alternative 1.

## 2.4 Pipeline consistency

`synth.cases.OBSERVERS` lists every observation kind a generated module checks (invocation, declaration, help) and its deriver. The renderer (`tests_render`) and the mutant-equivalence filter (`synth.mutants.equivalent`) both look derivers up there. The filter now also compares **guard** cases, on the plain feature of the original and of the mutant (Phase 1's filter skipped them). `tests/research/test_phase2_pipeline.py`:
- spies on the registry: the renderer and the filter consult the same derivers, for specs covering help, declaration and guard cases;
- for **every** checked-in spec, the filter compares at least as many observations of each kind as the renderer turns into tests.

53 tests, all passing.

## 2.5 Regression and targets

### The 7 in-family Phase 1 held-out failures (now dev; `02/replay-p2dev-r1` era only, `02/replay-p2dev-r2` era + bindings)

| commit | Phase 1 | era only | era + Stage 2 bindings | class now | evidence |
|---|---|---|---|---|---|
| 2cc7244b | not-yet (spec error: era activation) | faithful-only | **encodable** | – | C 45/45, P 4 fail; 2 upstream f2p; unit `help:bool-flag-false` |
| 06847da9 | faithful-only (anchor missing) | faithful-only | **encodable** | – | 17 f2p; sentinel by anchor alternative 2 |
| 8967b81b | faithful-only (one-site help) | faithful-only | **encodable** | – | 1 f2p; unit `help:hide-empty-default`; the OR parent is native for the 8.0 era |
| 9caedb92 | not-yet (activation rule) | **faithful-only** | faithful-only | **binding gap** | faithful at C (37/37) and 24 fail at P, so the era model now describes it. The real change edits about six sites across `core.py` and `types.py` (flag default and flag_value in `__init__`, `get_default`, two envvar methods, `consume_value`, `str_to_bool`): over the 3-anchor bound |
| 1c20dc6e | not-yet (spec error + broad arbitration) | not-yet | not-yet | spec error + missing merge policy | 1 row fails at C (merge policy); the arbitration template regresses 70 parent tests. The commit defers UNSET normalisation (a later member replaces an UNSET slot): a merge-policy library entry (Stage 5) |
| 1a4d8c1b | not-yet (message misread) | not-yet | not-yet | spec error + IR gap | 2 help tests fail at C (metavar from the choices' types) |
| c53d3732 | not-yet (omitted extra) | not-yet | not-yet | spec error + IR gap | 4 help tests fail at C (`required` extra); envvar as a list is not in the IR |

**3 of 7 encodable after Stage 2 (target ≥ 5: missed).** Two more (9caedb92 and 2cc7244b's activation) are now **faithful**, i.e. the era model describes them correctly. 9caedb92 then fails on a binding bound: its change spans more than three anchors. The three spec-error commits are not version or binding problems. bb7be1f6 (encodable in Phase 1) stays encodable. 3d029e03 (count value domain, not in the 7) stays not-yet.

### Phase 1 dev replays (17 specs; `00-baseline-replay`, `02/replay-dev-migrated`, `02/replay-dev-r2`)

| | Phase 1 | Phase 2 baseline (Stage 0) | migrated | migrated + Stage 2 bindings |
|---|---|---|---|---|
| encodable | 14 | 14 | 13 (6c4a77ba: sentinel ops disagree) | **15** (+144f3701) |
| faithful-only | 3 | 3 | 4 | 2 (684b3f5b Argument help keyword; b64ea071 whole-suite rewrite) |

### Calibration, golden synthesis, Phase 0 mutant tables (`02/regression/`)

Run by `scripts/research/p2_regress.sh` at d6275ed (clean tree; no foreign containers). Raw output: `02/regression/run.log`.

| check | Phase 1 freeze | Stage 2 |
|---|---|---|
| calibration (conflicts-with 91 + duration 81 IR tests on the hand-written references) | 172/172 | **172/172** |
| synthesis: conflicts-with hand tests on the synthesised patch | 27/27 (15 tries) | **27/27** (15 tries, determinism 100%) |
| synthesis: duration hand tests | 27/29 | **27/29** (the same two known spec-vs-hand-test differences) |
| Phase 0 mutant tables (killed / generated, equivalent filtered, no binding, survived) | conflicts-with 9/9; duration 13/14 +1 eq; all-or-none 5/5; max-uses 9/9; key-value 5/6 +1 eq; together-with 5/5; 0 no-binding | **identical**: 9/9; 13/14 +1 eq; 5/5; 9/9; 5/6 +1 eq; 5/5; **0 no-binding, 0 survivors** |
| Phase 1 dev replays | 14 encodable | **15 encodable** (+144f3701) |
| research tests | 74 | 139 (+53 pipeline-consistency, +12 era/migration spec validations) |

**Golden synthesis unchanged; Phase 0 and Phase 1 tables unchanged or better.**
