# Stage 6: families (`nargs` / variadic, and option-string checks)

Two recurring gaps from the Phase 2 dev and blind batches were added to the deterministic layers: the IR, the interpreter, the case deriver, the test renderer, the mutant filter and the instruction. No hand binding was written for either. Code is left to the model rung, and the replay's code checks decide acceptance.

| family | what was added | commits it opens (dev, Phase 2 batches) |
|---|---|---|
| **nargs / variadic** | `ParamSpec.nargs`; era rules `variadic_env` (never / replace-cli / when-empty), `nargs_unset_default`, `nargs_check`, `nargs_message`; a new era, 8.0.1; `Feature.rules` for commit-time deltas; `_LibFail` library errors; a tokenizer for `nargs` and variadic arguments; element-wise conversion; variadic arguments optional | 3d3ea9c6 (B1), 25a88794 (B3), 83af9bb5 (B3) |
| **option-string checks** | `DeclareCheck.decls_rule` (`bare-name`, `same-flag`); declaration cases carry their option strings (`DeclCase.decls`) | e389b5ee (B1), 7de47088 (B3) |

Laws, with no model needed: `tests/research/test_nargs.py` (13) and `tests/research/test_decls_rule.py` (3). Commits: 4475ba3, 1ac89af, ab86e3a.

**Stopping rule** (a new op or library entry must unblock at least 2 dev commits). Met by both: 3 and 2 commits are now **faithful**, meaning the spec's tests pass at C and the behaviour tests fail at the parent. No other family met it, so no others were added.

## Replays (full ladder, `--model`; `06/replay/`)
| commit | title | faithful (C / parent) | verdict | rung | rounds |
|---|---|---|---|---|---|
| e389b5ee | Declaring an option with only a bare name suggests the dashed form | 23 pass / 1 fail | **encodable** | llm | 1 (overlap 0.0) |
| 25a88794 | Parameters with nargs need no default | 33 pass / 7 fail | faithful-only: model patch accepted, f2p 1/1, **3 regressions** | llm | 1 (overlap 0.0) |
| 7de47088 | A boolean option with the same flag for true and false is rejected | 23 pass / 1 fail | faithful-only | unresolved | did not apply ×2, then a repeated prompt |
| 3d3ea9c6 | A variadic argument reads its envvar | 26 pass / 20 fail | faithful-only | unresolved | 4 rounds (did not apply; tests failed ×2; malformed, at the output cap) |
| 83af9bb5 | A variadic argument prefers its command-line values over its envvar | 26 pass / 9 fail | faithful-only | unresolved | 4 rounds (tests failed; did not apply; malformed, at the output cap; did not apply) |

**Faithful 5/5. Encodable 1/5.** Each of 3d3ea9c6 and 83af9bb5 was run twice: before the parser anchors (P3-D18, `06/replay-first/`) and after. They produced no patch in either run.

25a88794's regressions are real failures of the model's patch in the parent's own suite:
- `test_arguments::test_nargs_envvar[-1--0-len 0]`;
- `test_termui::test_choices_list_in_prompt`;
- `test_testing::test_prompts`.

One further failure, `test_nargs_envvar[2--2-…]`, also fails with the commit's own code, so it is not counted (P2-D4). The patch changes what an unset `nargs` default resolves to everywhere, including prompts, while upstream confines the change. Our tests cover the spec's behaviour, not the prompt path, so only the parent suite caught it, which is what it is for.

7de47088's binding rung stopped first: `Option.__init__` has no `super().__init__` call at this commit, so the declaration-check binding has no site. The model rung then failed to apply twice.

## Cost
20 model calls, 344,274 / 26,380 tokens in/out, 224 s of model time. That includes the re-runs of 3d3ea9c6 and 83af9bb5.

## What this shows
- Families can be added to the deterministic layers without touching bindings, and their specs replay faithfully at commits from three batches and two eras (8.0.0 and 8.0.1, the latter added for 83af9bb5).
- The code side is the bottleneck. Variadic arguments live in the parser, and the model's edits there did not apply or did not pass in 4 rounds.
