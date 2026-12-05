# Phase 4 evaluation sets (fixed before any model call)

Built by `scripts/research/p4_sets.py` from Phase 3's evidence and the trace index (`.repoforge/traces/index.sqlite`); machine-readable copy: `sets.json`. Split per set: ids sorted, shuffled with `random.Random(20261201)`, the first round(2n/3) are **dev**, the rest **held-out**. Held-out results are not opened until Stage 5.

| set | what | items | dev | held-out |
|---|---|---|---|---|
| E1 | Phase 3 Stage 2's 27 encodable dev specs (model only, format 2: 10/27) | 27 | 18 | 9 |
| E2 | faithful replays where no binding compiled (trace index: ever faithful + binding_missing, never later encodable without the model) plus Phase 3's 5 binding-gap commits | 13 | 9 | 4 |
| E3 | the 3 failed Phase 3 factory specs + the golden multi-site specs | 5 | 3 | 2 |
| E4 | Phase 3 mutants with no accepted deterministic wrong patch (tasks and dev) | 35 | 23 | 12 |

Baselines are Phase 3's own records (outcome, rounds, calls, tokens of the model rung). The trace index's per-unit call count is kept in `sets.json` (`trace`); where it is higher than the record's, the unit also collected calls of later runs that sent the same prompt (prompt-hash linking).

## E1: Phase 3 Stage 2's 27 encodable dev specs (model only, format 2: 10/27)

| id | split | spec / task | Phase 3 outcome | rounds | calls | tokens in / out |
|---|---|---|---|---|---|---|
| `00393594` | dev | `specs/click/replay/00393594.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 61,883 / 1,334 |
| `047adef2` | dev | `specs/click/p2-dev/047adef2.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 66,620 / 3,494 |
| `06847da9` | held-out | `specs/click/p2-dev/06847da9.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 73,492 / 12,422 |
| `0b7a9acc` | dev | `specs/click/p2-dev/0b7a9acc.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 68,472 / 8,060 |
| `0f71fe77` | held-out | `specs/click/replay/0f71fe77.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 36,232 / 12,000 |
| `144f3701` | held-out | `specs/click/replay/144f3701.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 71,175 / 14,719 |
| `17874977` | held-out | `specs/click/replay/17874977.ir.yaml` | faithful-only (unresolved) | 3 | 3 | 54,659 / 12,224 |
| `1b0e19f5` | held-out | `specs/click/replay/1b0e19f5.ir.yaml` | encodable (llm) | 1 | 1 | 17,654 / 282 |
| `271effb3` | dev | `specs/click/replay/271effb3.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 72,522 / 7,615 |
| `28082793` | dev | `specs/click/p2-dev/28082793.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 72,486 / 6,921 |
| `2c70a0c1` | dev | `specs/click/replay/2c70a0c1.ir.yaml` | encodable (llm) | 1 | 1 | 17,176 / 214 |
| `2cc7244b` | dev | `specs/click/p2-dev/2cc7244b.ir.yaml` | encodable (llm) | 1 | 1 | 18,183 / 255 |
| `3d029e03` | dev | `specs/click/p2-dev/3d029e03.ir.yaml` | encodable (llm) | 1 | 1 | 17,754 / 132 |
| `4271fe28` | dev | `specs/click/replay/4271fe28.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 34,796 / 690 |
| `607316f9` | dev | `specs/click/p2-dev/607316f9.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 65,133 / 7,982 |
| `61f8101f` | dev | `specs/click/replay/61f8101f.ir.yaml` | encodable (llm) | 2 | 2 | 35,397 / 684 |
| `6c4a77ba` | dev | `specs/click/replay/6c4a77ba.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 34,588 / 1,989 |
| `70c673d3` | dev | `specs/click/p2-dev/70c673d3.ir.yaml` | faithful-only (unresolved) | 3 | 3 | 49,517 / 14,649 |
| `8967b81b` | dev | `specs/click/p2-dev/8967b81b.ir.yaml` | encodable (llm) | 1 | 1 | 17,889 / 523 |
| `985ca165` | dev | `specs/click/p2-b1/985ca165.ir.yaml` | encodable (llm) | 1 | 1 | 17,335 / 599 |
| `a6e0d293` | held-out | `specs/click/p2-dev/a6e0d293.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 57,958 / 3,879 |
| `aa6f3601` | dev | `specs/click/replay/aa6f3601.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 72,631 / 10,022 |
| `b36e3ede` | dev | `specs/click/replay/b36e3ede.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 68,708 / 14,335 |
| `bb7be1f6` | held-out | `specs/click/p2-dev/bb7be1f6.ir.yaml` | encodable (llm) | 1 | 1 | 17,400 / 455 |
| `bf1e8be9` | dev | `specs/click/replay/bf1e8be9.ir.yaml` | encodable (llm) | 1 | 1 | 16,788 / 362 |
| `c653ec82` | held-out | `specs/click/replay/c653ec82.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 34,578 / 1,535 |
| `daa2d8e4` | held-out | `specs/click/replay/daa2d8e4.ir.yaml` | encodable (llm) | 1 | 1 | 17,476 / 477 |

## E2: faithful replays where no binding compiled (trace index: ever faithful + binding_missing, never later encodable without the model) plus Phase 3's 5 binding-gap commits

| id | split | spec / task | Phase 3 outcome | rounds | calls | tokens in / out |
|---|---|---|---|---|---|---|
| `25a88794` | dev | `specs/click/p3-dev/25a88794.ir.yaml` | faithful-only (llm) | 1 | 1 | 16,916 / 485 |
| `32eec714` | dev | `specs/click/p2-b3/32eec714.ir.yaml` | encodable (llm) | 1 | 1 | 17,109 / 203 |
| `3d3ea9c6` | held-out | `specs/click/p3-dev/3d3ea9c6.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 70,070 / 8,040 |
| `684b3f5b` | held-out | `specs/click/replay/684b3f5b.ir.yaml` | not attempted by the model rung | – | – | – |
| `7de47088` | dev | `specs/click/p3-dev/7de47088.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 34,076 / 932 |
| `83af9bb5` | dev | `specs/click/p3-dev/83af9bb5.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 72,753 / 7,701 |
| `94cc293e` | dev | `specs/click/p2-b1/94cc293e.ir.yaml` | faithful-only (unresolved) | 4 | 4 | 68,709 / 7,290 |
| `985ca165` | dev | `specs/click/p2-b1/985ca165.ir.yaml` | encodable (deterministic) | – | – | – |
| `9caedb92` | dev | `specs/click/p2-dev/9caedb92.ir.yaml` | faithful-only (unresolved) | 3 | 3 | 52,092 / 1,998 |
| `b64ea071` | dev | `specs/click/replay/b64ea071.ir.yaml` | not attempted by the model rung | – | – | – |
| `d314f45b` | dev | `specs/click/p2-b1/d314f45b.ir.yaml` | faithful-only (unresolved) | 2 | 2 | 34,771 / 1,638 |
| `e389b5ee` | held-out | `specs/click/p3-dev/e389b5ee.ir.yaml` | encodable (llm) | 1 | 1 | 16,768 / 157 |
| `f1a41de4` | held-out | `specs/click/p2-b2/f1a41de4.ir.yaml` | encodable (llm) | 3 | 3 | 48,846 / 2,028 |

## E3: the 3 failed Phase 3 factory specs + the golden multi-site specs

| id | split | spec / task | Phase 3 outcome | rounds | calls | tokens in / out |
|---|---|---|---|---|---|---|
| `conflicts-with` | dev | `specs/click/golden/conflicts-with.ir.yaml` | golden calibration (Stage 2): no patch in either format | – | – | – |
| `count-cap` | held-out | `specs/click/new-p3/count-cap.ir.yaml` | reference unresolved, no patch | 4 | 4 | 68,370 / 7,824 |
| `duration` | dev | `specs/click/golden/duration.ir.yaml` | golden calibration (Stage 2): no patch in either format | – | – | – |
| `max-value` | dev | `specs/click/new-p3/max-value.ir.yaml` | reference unresolved, no patch | 4 | 4 | 73,357 / 3,057 |
| `variadic-min` | held-out | `specs/click/new-p3/variadic-min.ir.yaml` | reference llm | 1 | 1 | 18,368 / 1,295 |

## E4: Phase 3 mutants with no accepted deterministic wrong patch (tasks and dev)

| id | split | spec / task | Phase 3 outcome | rounds | calls | tokens in / out |
|---|---|---|---|---|---|---|
| `1b0e19f5/m4-drop-validate-foo-req` | dev | `1b0e19f5 (drop-validate)` | not accepted (det. compiled: False) | 2 | 2 | 36,286 / 12,000 |
| `2c70a0c1/m1-flip-precedence-text-src` | held-out | `2c70a0c1 (flip-precedence)` | not accepted (det. compiled: False) | 2 | 2 | 35,076 / 12,000 |
| `2cc7244b/m1-flip-precedence-verbose-src` | held-out | `2cc7244b (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 55,864 / 6,342 |
| `3d029e03/m1-flip-precedence-verbose-src` | dev | `3d029e03 (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 54,217 / 658 |
| `61f8101f/m1-flip-precedence-limit-src` | held-out | `61f8101f (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 54,113 / 18,000 |
| `8967b81b/m1-flip-precedence-tags-src` | held-out | `8967b81b (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 55,384 / 7,132 |
| `985ca165/m1-drop-help-fragment-help-default` | held-out | `985ca165 (drop-help-fragment)` | not accepted (det. compiled: False) | 3 | 3 | 53,706 / 7,776 |
| `bb7be1f6/m1-flip-precedence-cache-src` | held-out | `bb7be1f6 (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 54,035 / 1,103 |
| `bf1e8be9/m1-flip-precedence-name-src` | dev | `bf1e8be9 (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 52,099 / 1,074 |
| `conflicts-with/m1-flip-precedence-json-src` | held-out | `conflicts-with (flip-precedence)` | not accepted (det. compiled: True) | 2 | 2 | 41,210 / 12,000 |
| `conflicts-with/m3-flip-precedence-out-src` | held-out | `conflicts-with (flip-precedence)` | not accepted (det. compiled: True) | 2 | 2 | 41,208 / 12,000 |
| `count-range/m1-drop-help-fragment-help-default` | dev | `count-range (drop-help-fragment)` | not accepted (det. compiled: False) | 3 | 3 | 55,755 / 6,286 |
| `count-range/m2-alter-help-template-help-default` | dev | `count-range (alter-help-template)` | not accepted (det. compiled: False) | 3 | 3 | 55,851 / 6,286 |
| `daa2d8e4/m1-drop-declare-check-count-multiple` | dev | `daa2d8e4 (drop-declare-check)` | not accepted (det. compiled: True) | 2 | 2 | 35,341 / 3,169 |
| `default-context/m1-flip-precedence-user-src` | held-out | `default-context (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 51,742 / 9,232 |
| `default-context/m2-flip-precedence-mode-src` | held-out | `default-context (flip-precedence)` | not accepted (det. compiled: False) | 2 | 2 | 34,308 / 3,224 |
| `default-context/m3-flip-precedence-tag-src` | dev | `default-context (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 51,489 / 4,636 |
| `env-presence/m3-flip-precedence-quiet-src` | dev | `env-presence (flip-precedence)` | not accepted (det. compiled: False) | 2 | 2 | 34,684 / 662 |
| `env-presence/m4-flip-activate-env-upper-act` | dev | `env-presence (flip-activate-env)` | not accepted (det. compiled: True) | 3 | 3 | 52,111 / 1,053 |
| `env-presence/m5-flip-activate-env-shout-act` | dev | `env-presence (flip-activate-env)` | accepted (det. compiled: True) | 2 | 2 | 34,518 / 1,122 |
| `envvar-default/m1-flip-precedence-color-src` | dev | `envvar-default (flip-precedence)` | not accepted (det. compiled: True) | 3 | 3 | 59,827 / 10,943 |
| `envvar-default/m2-flip-precedence-pager-src` | dev | `envvar-default (flip-precedence)` | not accepted (det. compiled: True) | 3 | 3 | 59,799 / 3,662 |
| `envvar-default/m3-flip-precedence-fast-src` | dev | `envvar-default (flip-precedence)` | not accepted (det. compiled: False) | 2 | 2 | 39,846 / 5,119 |
| `envvar-default/m4-flip-activate-env-color-act` | dev | `envvar-default (flip-activate-env)` | not accepted (det. compiled: False) | 3 | 3 | 59,363 / 4,802 |
| `envvar-default/m5-flip-activate-env-pager-act` | dev | `envvar-default (flip-activate-env)` | not accepted (det. compiled: True) | 3 | 3 | 59,016 / 2,860 |
| `envvar-first/m2-flip-precedence-zone-src` | dev | `envvar-first (flip-precedence)` | not accepted (det. compiled: False) | 3 | 3 | 55,015 / 3,697 |
| `option-example/m1-flip-precedence-timeout-src` | dev | `option-example (flip-precedence)` | not accepted (det. compiled: True) | 3 | 3 | 64,540 / 6,577 |
| `option-example/m10-alter-help-template-help-default` | dev | `option-example (alter-help-template)` | accepted (det. compiled: False) | 3 | 3 | 64,439 / 6,261 |
| `option-example/m2-flip-precedence-user-src` | held-out | `option-example (flip-precedence)` | not accepted (det. compiled: True) | 3 | 3 | 64,318 / 18,000 |
| `option-example/m4-flip-precedence-plain-src` | dev | `option-example (flip-precedence)` | not accepted (det. compiled: False) | 2 | 2 | 42,870 / 12,000 |
| `option-example/m5-drop-validate-mode-choice` | dev | `option-example (drop-validate)` | not accepted (det. compiled: True) | 3 | 3 | 61,200 / 12,265 |
| `option-example/m6-alter-error-field-bad-mode-value` | dev | `option-example (alter-error-field)` | not accepted (det. compiled: False) | 3 | 3 | 64,435 / 12,160 |
| `option-example/m7-drop-help-fragment-help-envvar` | dev | `option-example (drop-help-fragment)` | not accepted (det. compiled: False) | 3 | 3 | 64,242 / 6,358 |
| `option-example/m8-alter-help-template-help-envvar` | dev | `option-example (alter-help-template)` | accepted (det. compiled: False) | 3 | 3 | 64,432 / 6,390 |
| `option-example/m9-drop-help-fragment-help-default` | held-out | `option-example (drop-help-fragment)` | not accepted (det. compiled: False) | 3 | 3 | 64,303 / 9,853 |

## Notes

- **E1** is Phase 3 Stage 2's list (`docs/research/phase3/evidence/02-specs.txt`): bindings compile all 27 (Phase 0-2), Phase 3's model-only rung accepted 10. 271effb3's baseline is its re-run after P3-D15.
- **E2** from the trace index: a commit whose replay was faithful with `binding_missing` at least once and that no later non-model replay made encodable (10), plus Phase 3's binding-gap set (985ca165, 94cc293e, d314f45b, f1a41de4, 32eec714). Not faithful, so excluded: c53d3732, 81930b58, af24c8de. 985ca165 is in E1 too (a Stage 5 hand binding compiles it); in E2 it counts against its upstream diff.
- **E3**: Phase 3 Stage 7's failed factory specs (variadic-min had a model reference but no contract: 1 of 5 mutants) and the golden multi-site specs (no patch in Phase 3 Stage 2).
- **E4**: every Phase 3 mutant (tasks and dev) whose deterministic wrong patch was not accepted.
