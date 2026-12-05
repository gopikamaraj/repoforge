# Stage 9: task diversity and the open Phase 1 items

## 9.1 Finer D7: changed-line Jaccard (P2-D14), alongside the function-level measure
The measure, the threshold (0.5) and the choice of the changed-line level were fixed in `DECISIONS.md` (P2-D14) before any pair was scored.

`scripts/research/p2_d7.py docs/research/phase2/evidence/09` scores every pair of the 18 task contracts in `contracts/click`, `contracts/research-ir` and `contracts/click/generated`, 153 pairs in all. The full table is in `09/d7.md` (pairs where both measures are 0 are omitted) and the raw data in `09/d7.json`.

Every pair at or above 0.5 on either measure:
| task A | task B | function Jaccard (D7) | changed-line Jaccard (P2-D14) |
|---|---|---|---|
| click-conflicts-with | click-together-with | **0.5** | 0.094 |
| click-env-presence | click-envvar-default | **0.5** | 0.174 |
| click-envvar-default | click-envvar-first | **0.5** | **0.652** |
| click-envvar-default | click-option-example | **0.5** | 0.08 |

The finer measure resolves three of the four function-level ties: the tasks touch the same functions with different edits. One pair is a duplicate under both measures.

## 9.2 envvar-default: excluded (P2-D15)
It is still a duplicate of envvar-first: changed-line Jaccard 0.652, the same guarded `Parameter.consume_value` precedence block under another keyword. It is marked excluded in `docs/research/phase2/excluded-tasks.json` and **not deleted**; its contract and package stay unedited. together-with keeps its Phase 0 exclusion (0.094 here; the threshold is not revisited after the fact).

## 9.3 The surviving envvar-default mutant: equivalent as compiled (shown with the interpreter)
`scripts/research/p2_survivor.py` → `09/survivor.json`.

**The IR mutant (m1, flip-precedence on `--color`: config over cli) is distinguishable.** The interpreter separates it from the spec: on `--color` with `default_map={'color': False}`, the spec gives `always` and the mutant `False`. That case is already a generated test (`test_color_src_cli_and_config_c005`), so **no deriver case is missing** and adding one could not kill it.

**The compiled mutant patch is equivalent to the reference.** The precedence binding emits one `if getattr(self, 'envvar_default', None):` block per resolve_precedence op, in this order:
1. `[cli, config, env, default]`;
2. `[config, cli, env, default]`, the flipped order.

Both blocks have the same guard, so only the first can run. The feature the code realises gives every keyword option the first block's order. It is equivalent to the spec under `synth.mutants.equivalent`: 1,052 compared observations (1,046 invocations, including 500+500 seeded rows, and 6 help records).

Recorded as **proved equivalent (as compiled)**. The defect is in the binding: per-option orders under one shared keyword cannot be different code, and it should not emit dead code. Fixing it would turn the killed m2 into "no binding", a worse Phase 1 mutant table, so it is left for Phase 3.

## 9.4 Two new tasks from Stage 2–5 capabilities: **blocked** (BLOCKERS B-1)
At the pin (8.5.1, the newest era) every Stage 2–5 binding is native. They add a later era's behaviour to an older parent, so none produces a patch at the pin. A change task that reverts to an earlier era's rule would fail click's own suite. A new keyword switch would be a new capability, not "only Stage 2–5 capabilities".

The two tasks built in Phase 2 are Stage 7's. They are reported here in the Phase 1 per-task format, under both D7 measures.

| Task | Prompt slot | Shape (ops) | Verdict | Harbor matrix | Wrong patches (spec mutants) | Determinism | Build / validate |
|---|---|---|---|---|---|---|---|
| count-range | extension `count_value` + help | read_source ×10 + extension(count_value) ×3 (keyword `show_count_range`) + help_fragment names / help / extra default | **ACCEPTED** | oracle 1, nop 0, 2 wrong 0, repeat 1 | 2 in contract; 2/2 compiled killed (2 no binding: native help extras) | 100% (2 holes, both deterministic) | 42.9 s / 452.3 s |
| default-context | extension `callable_default` (value) | read_source ×13 + resolve_precedence ×3 (standard order) + extension(callable_default) ×4 (`pass_ctx: one-param`) | **ACCEPTED** | oracle 1, nop 0, 2 wrong 0, repeat 1 | 2 in contract; 2/2 compiled killed (3 no binding: flip-precedence without a keyword) | 100% (1 hole, deterministic) | 37.4 s / 432.0 s |

| Task | behaviour tests | guards | regression | functions touched | max function Jaccard | max changed-line Jaccard |
|---|---|---|---|---|---|---|
| count-range | 70 | 1 | 2434 / 0 | Option.__init__, Option.get_help_extra | 0.333 (env-presence, envvar-first, option-example) | 0.25 (env-presence) |
| default-context | 40 | 27 | 2434 / 0 | Option.get_default | 0.0 | 0.0 |

Both are **below both D7 thresholds** against every existing task and against each other (0.0 / 0.0).
