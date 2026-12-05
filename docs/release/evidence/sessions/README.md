# `repoforge sessions verify`: one captured session per tier

Run on `release/submission` with `--no-rerun` (capture only). Docker was busy with Stage 3 validation, and re-running would have competed with it for the daemon. Re-runnable and reproducible were therefore **not checked** (UNVERIFIED), not passed.

| Tier | Session | What it captured | Steps captured | Output |
|---|---|---|---|---|
| LLM-first flow (Step 3) | `20261130T032210Z-cli-task-build-60cae6` | `repoforge task build` of `generated/format-test-result` | 1 of 1 | `verify-llm-first.txt` |
| Reference examples (Step 2) | `20261130T051549Z-cli-task-build-098821` | `repoforge task build` of `conflicts-with` | 1 of 1 | `verify-step2-reference.txt` |
| Spec-compiled | `20261130T025410Z-script-pipeline-09574c` | `pipeline.py specs/click/new/max-uses.ir.yaml` (contract rebuild) | 9 of 9 | `verify-spec-compiled.txt` |
| Phase 5 (advisor) | `20261130T023106Z-script-pipeline-52bc38` | `pipeline.py specs/click/new-p5/value-pattern.ir.yaml --advisor heuristic` | 9 of 9 | `verify-phase5.txt` |
| Generated (specgen round 2) | `20261130T035206Z-script-pipeline-102c64` | `pipeline.py specs/click/specgen/strip-value.ir.yaml --advisor heuristic` | 9 of 9 | `verify-specgen.txt` |

The step kind "model" in the pipeline output names the step's category (the reference rung may use a model). These sessions' capture records `model_calls: 0`, as do all 142 sessions captured during the release.
