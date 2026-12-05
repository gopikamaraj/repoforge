# Stage 1–3: kinds that create code, stacking, the strict gate

## Stage 0 baseline

Suite at 3e89cfd (without Docker- and network-marked tests): 697 passed, 1 skipped, 29 deselected (`00/suite.txt`).

The baseline ladder ran model-free (binding, search, then the advisor with the heuristic ranker). All three factory specs still end at the human rung. Evidence: `00/ladder/<id>/pipeline.json`.

| Spec | Session | Reference | Why |
|---|---|---|---|
| max-value | `20261128T130549Z-script-pipeline-aab086` | unresolved | no binding for `validate w_max`; advisor: 25 compiles, no patch |
| variadic-min | `20261128T130650Z-script-pipeline-f1cf8b` | unresolved | `new_parameter on Argument: only Option is bound`; advisor: 25 compiles, no patch |
| count-cap | `20261128T130751Z-script-pipeline-7872a4` | unresolved | no binding for `validate v_max`; advisor: 25 compiles, no patch |

## Stage 1: what the new kinds produce

Model-free probes at the pin (`advise` with the heuristic ranker, 40 compiles). Every reference is a bundle; none can be one candidate:

| Spec | Bundle (parts) | Compiles | Questions |
|---|---|---|---|
| max-value | `new-kwarg` (Option) + `check-attr` (`Parameter.process_value`) + `help-append` (`Option.get_help_record`) | 9 | 0 |
| variadic-min | `new-kwarg` (Argument) + `check-attr` (`len(value) < self.min_values`) | 5 | 0 |
| count-cap | `new-kwarg` (Option) + `check-attr` (UsageError with the option strings) | 5 | 0 |
| strip-length (new) | 2 × `new-kwarg` (seed bundle) + `transform-attr` (`Parameter.type_cast_value`) + `check-attr` | 9 | 0 |
| argument-lowercase (new) | `new-kwarg` (Argument) + `transform-attr` | 5 | 0 |
| value-pattern (new) | `new-kwarg` (Parameter, a base-class keyword) + `check-attr` (regex, adds `import re`) | 5 | 0 |

**The Stage 1 ladder** (model ranker for the reference, `01/ladder/`). Sessions: `20261128T134035Z-script-pipeline-f0f63f`, `20261128T134547Z-script-pipeline-bb2691` and `20261128T135206Z-script-pipeline-74f561`.

| Spec | Reference rung | Compiles / questions / calls | Wrong patches | Contract |
|---|---|---|---|---|
| max-value | **bundle** | 25 / 4 / 4 | 2 (bundle 1, deterministic 1) | yes |
| variadic-min | **bundle** | 8 / 3 / 3 | 1 killed | no ("fewer than 2 killed mutants") |
| count-cap | **bundle** | 6 / 3 / 3 | 2 (bundle 1, deterministic 1) | yes |

- **Fewer than 2 wrong patches.** Mutants compiled from the reference tree (Phase 4's route) can only add code. A drop-validate mutant needs code removed.
- **The fix (P5-D9).** Each mutant is first compiled from the pin by the advisor alone, as a reference is.
  - For variadic-min, 4 of 5 mutants then compile in 1 to 5 checks.
  - The flip-precedence mutant still does not: it reorders an option's sources only for that option.
- **The model and the heuristic.** On max-value, the model's answers took the search to 25 compiles. The generator's order alone needed 9.

## Stage 2: stacking

What the stacking pass added is in the table above: every accepted reference and wrong patch of the new kinds is a bundle of 2 to 4 parts. Two fixes came from the dev probes (P5-D4):
- **Seed bundles.** strip-length declares two keywords, so neither keyword alone fixes a test.
- **Turn-taking between needs.** Without it, 2,318 checks starved strip-length's transform. With it, the bundle is found in 9 compiles.

## Stage 3: the strict gate

`scripts/research/p5_strict.py` takes Phase 4's two oracle-accepted, replay-rejected patches. It rebuilds each from its decision log at the parent checkout and runs it through `advisor.gate.StrictGate` (guard modules plus the commit's fail-to-pass tests). Control: the upstream fix goes through the same gate. Evidence: `03/strict-gate.json`, `03/strict-gate.txt`; session `20261128T134816Z-script-capture-dcb520`.

| Item | Phase 4 replay | Phase 4 patch through the gate | Upstream fix through the gate |
|---|---|---|---|
| 3d029e03 | rejected: 4 regressions (`test_intrange_default_help_text[...]`) | **rejected**: the same 4 guard tests broken (222 → 219 passing) | passes (223 passing, fail-to-pass passes) |
| bb7be1f6 | rejected: parent-suite regressions | **rejected**: 20 guard tests broken (893 → 708 passing) | passes (894 passing) |

**A first run was wrong.** It reported "passed" for bb7be1f6 because every gate run collected 0 tests: the older checkouts' config turns warnings into errors, and the advisor's newer pytest warns while collecting. That run is superseded. The fix and the full account are in P5-D6.
