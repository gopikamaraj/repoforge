# Stage 7: four new tasks through the full pipeline

**Result: 4 of 4 ACCEPTED by `repoforge task validate` (Harbor 0.25). The determinism ratio is 100% for all four.**

Every task went through the same chain: spec (`specs/click/new-p1/<id>.ir.yaml`, human-authored by this session) → `scripts/research/pipeline.py` → `repoforge task build` → `repoforge task validate`. The driver is `scripts/research/p1_stage7.sh`, with the Docker etiquette applied: foreign containers were checked before each Harbor step, and none were running (`07/docker-waits.log`).

| Task | Prompt slot | Shape (ops) | Verdict | Harbor matrix | Wrong patches (spec mutants) | Determinism | Build / validate |
|---|---|---|---|---|---|---|---|
| option-example | help feature | help_fragment ×5 (names, help, extras envvar / default / attr `example`) + Choice validate + format_error | **ACCEPTED** | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 4/4 compiled mutants killed (1 equivalent filtered, 7 no binding: native help extras and Choice) | 100% (3 holes, all deterministic) | 54.9 s / 574.6 s |
| env-presence | flag activation | activate(env: flag_value_if_set) ×2 + declare_check | **ACCEPTED** | oracle 1, nop 0, 2 wrong 0, repeat 1 | 2 in contract; 2/2 compiled-and-different killed (2 equivalent, 1 no binding, 2 identical to the reference: see below) | 100% (4 holes: 2 deterministic, 2 search) | 38.6 s / 417.1 s |
| envvar-first | declaration check + invocation | read_source ×4 → resolve_precedence [env, cli, config, default] + declare_check | **ACCEPTED** | oracle 1, nop 0, 2 wrong 0, repeat 1 | 2 in contract; 2/2 killed (1 no binding: the zone parameter has no keyword) | 100% (3 holes: 2 deterministic, 1 search) | 58.8 s / 478.3 s |
| envvar-default | interacting: env + activation + precedence + help | per flag: read_source ×4 → resolve_precedence [cli, config, env, default] → activate(flag_value_if_set); help_fragment extra `default from <ENVVAR>` (conditional on the keyword) | **ACCEPTED** | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 5/6 compiled killed, **1 survivor** (m1 flip-precedence color: cli ↔ config; the tests miss it) | 100% (7 holes: 6 deterministic, 1 search) | 38.9 s / 541.2 s |

Feature tests per task, from the validate reports:
| Task | behaviour | guards |
|---|---|---|
| option-example | 79 | 2 |
| env-presence | 66 | 0 |
| envvar-first | 63 | 0 |
| envvar-default | 68 | 1 (a help record of the keyword-less `--fast` flag) |

Regression is 2434 / 0 in every run.

## Attempts and retries (≤ 2 per spec)
| Task | Attempt 1 | Retry 1 | Retry 2 |
|---|---|---|---|
| option-example | pipeline crashed (instruction renderer `KeyError: choices.repr`); a guard test failed on the reference | ACCEPTED | – |
| env-presence | reference failed 3 differential rows (oracle error); < 2 killed mutants | spec gained a declaration rule; ACCEPTED | – |
| envvar-first | < 2 killed mutants (declaration mutant wrongly filtered as equivalent) | ACCEPTED | – |
| envvar-default | reference failed 2 differential rows (oracle error); `task build` refused the dirty clone | `task build` refused: a guard test with no `guard_note` | ACCEPTED |

The causes were fixed in the generators, the interpreter and the pipeline, never in the evidence or the generated files (P1-D13). The attempt 1 and 2 records are kept in `07/attempt1/` and `07/attempt2/`.

**No hand edits.** Nothing under `contracts/research-ir/` or `tasks/research-ir/` was edited by hand, so `MANUAL_EDITS.md` needs no entry.

## Mutants worth noting
- **env-presence, per-flag flips compile to the reference patch.** One keyword turns presence activation on for every flag that sets it, so "presence for `--upper` but not for `--shout`" cannot be written as different code. The search's public cases do not separate the two, and the compiled mutant equals the reference. These mutants are reported as `identical`, not killed. A joint mutant was added ("presence never activates"), and it is killed.
- **envvar-default m1 survived.** The interpreter separates "cli over config" from "config over cli" for `--color`, but no generated test fails on the compiled mutant. This is a test-generation gap: flag precedence cases alternate True/False per source, and for a non-boolean flag (`flag_value='always'`) the alternation does not reach the cli-vs-config pair. Survivors are never used as wrong patches. This one is listed under limitations.

## Novelty, contamination and duplicates
`repoforge.generation.novelty.check` (`07/novelty.json`): none of the four new keywords exists at the pin or was added upstream later.
| Task | New public name | Exists at pin | Added upstream later |
|---|---|---|---|
| option-example | `click.Option(example=)` | no | no |
| env-presence | `click.Option(env_presence=)` | no | no |
| envvar-first | `click.Option(envvar_first=)` | no | no |
| envvar-default | `click.Option(envvar_default=)` | no | no |

**D7 anchor overlap, measured before building** (`scripts/research/p1_overlap.py`, `07/overlap.json`). This is the functions-touched Jaccard of each candidate's compiled reference against every contract in `contracts/click`, `contracts/research-ir` and `contracts/click/generated`:
| Task | Functions touched | Max Jaccard vs existing tasks |
|---|---|---|
| option-example | Option.__init__, Option.get_help_record | 0.25 (click-max-uses) |
| env-presence | Option.__init__, Option.value_from_envvar | 0.25 (click-max-uses) |
| envvar-first | Option.__init__, Parameter.consume_value | 0.25 (click-max-uses) |
| envvar-default | Option.__init__, Option.get_help_record, Option.value_from_envvar, Parameter.consume_value | 0.167 (click-max-uses) |

All four are below 0.5 against every task that existed before Stage 7.

Among the four themselves, the first three are 0.333 pairwise. envvar-default is exactly **0.5** against each of the other three. It is the interacting task, so its function set is by construction the union of the other three's. This is recorded as an open item (BLOCKERS, P1-D14).

## Provenance
- spec: `human-authored`;
- reference: `deterministic+search`;
- tests, instruction and contract: `deterministic`;
- wrong patches: `deterministic+search`.

This is recorded in each contract's `[extensions.repoforge_ir]`. Validation evidence is in `repoforge-data/research-validations/click-<id>/` (git-ignored, as in Phase 0), and the validate reports are copied to `07/<id>/task-validate.txt`.
