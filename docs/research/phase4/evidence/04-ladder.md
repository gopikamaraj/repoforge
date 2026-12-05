# Stage 4: the ladder, new tasks, re-validation

## The ladder

`scripts/research/pipeline.py <spec> --model --advisor model` compiles the reference through four rungs:

1. binding;
2. search;
3. advisor-guided search (gemma4:26b, 25 compiles, 12 questions);
4. the Phase 3 model writer (4 rounds).

If all four fail, the spec goes to a human.

The spec mutants (wrong patches) climb the same ladder: binding, then the advisor on the mutated spec from the reference applied at the pin (P4-D22), then the Phase 3 mutant writer. Every artefact records its rung in `pipeline.json` (`reference.rung`, `mutants[].rung`, plus the advisor's and writer's records).

Runner: `scratchpad p4_ladder.sh` (environment: `P4_STAGE=04`, `RESEARCH_EVIDENCE_ROOT=docs/research/phase4/evidence/04`, `RESEARCH_PIPELINE_SUBDIR=ladder`; the writer's call log goes to `evidence/04/llm/`). Records: `evidence/04/ladder/<id>/pipeline.json`.

The E3 dev specs were run first, then all five once the code was locked (tag `p4-locked`). The second run includes the capture fix for the pipeline's step state (see the end). Results:

| Spec (E3) | Split | Reference rung | Advisor | Writer | Mutants (killed / compiled) | Contract |
|---|---|---|---|---|---|---|
| conflicts-with | dev | **search** | not needed | not needed | 9 / 9 (all by search) | `contracts/research-ir/conflicts-with` |
| duration | dev | **search** | not needed | not needed | 13 / 13, 1 filtered as equivalent | `contracts/research-ir/duration` |
| max-value | dev | unresolved | 25 compiles, 12 questions, no patch | 2 calls, stopped: repeated prompt | – | none |
| variadic-min | held-out | unresolved | 25 compiles, 12 questions, no patch | 4 rounds, no patch | – | none |
| count-cap | held-out | unresolved | 25 compiles, 12 questions, no patch | 4 rounds, no patch | – | none |

- **variadic-min reproduced worse than in Phase 3.** Phase 3 retry 2 had a writer reference for it in one call. With the same model and seed, the writer found none in 4 rounds here; Phase 3's writer outputs were not reproducible (2/5 byte-identical). It had no contract then either: 1 of 5 mutants compiled.
- **The second run reproduced the first.** Its conflicts-with and duration contracts are byte-identical to the first run's (`git status` shows no change).
- **Calls in Stage 4:** 48 advisor, 14 writer.

**What the advisor could not do here.** max-value, variadic-min and count-cap each need:
- a new keyword on `Option` or `Argument` (an `__init__` parameter and an attribute);
- a check where the value is processed;
- for max-value, a help fragment as well.

That is three or more sites with new code. No single candidate can express it (failures by cause in `03-dev.md`).

## New tasks through the full Harbor matrix

`repoforge factory run` (oracle, nop, wrong patches, oracle repeat) on the ladder's contracts. Report: `evidence/04/harbor-ladder-e3dev.md`. Validations: `workspace/p4-harbor/validations/`.

| Task | Verdict | Oracle | Nop | Wrong patches | Repeat | Provenance |
|---|---|---|---|---|---|---|
| conflicts-with | **ACCEPTED** | 1 (behaviour 88/88, guards 3/3) | 0 (0/88, guards 3/3) | 4, all 0 | 1 | spec `specs/click/golden/conflicts-with.ir.yaml` (golden, multi-site); reference: search rung; wrong patches: search rung |
| duration | **ACCEPTED** | 1 (behaviour 81/81) | 0 (0/81) | 4, all 0 | 1 | spec `specs/click/golden/duration.ir.yaml` (golden, multi-site); reference: search rung; wrong patches: search rung |

**Caveat.** Both are new packages, compiled by code from a spec with no model and no hand edits. Phase 3's model-only calibration had failed on them ("no patch in either format"). But they implement the same features as the hand-written Step 1/2 tasks (`tasks/click-conflicts-with`, the Step 2 factory's `duration`), so they are not new behaviour. No task came from the advisor rung.

## Re-validation of the 11 accepted tasks

`repoforge factory run` on the 11 accepted contracts. Report: `evidence/04/revalidate-11.md`. Validations: `workspace/p4-revalidate/validations/`.

- **10 of 11 ACCEPTED in the first run:**
  - argument-envvar-help, argument-hint, count-range, default-context, env-presence, envvar-first, key-value, max-uses, option-example, option-hint;
  - each with oracle 1, nop 0, every wrong patch 0, and repeat 1.
- **all-or-none was UNVERIFIED** because of infrastructure. One wrong-patch trial failed with "Docker daemon is not running"; its oracle, nop and other wrong patches were correct.
- **Re-run alone, all-or-none is ACCEPTED** (`evidence/04/revalidate-all-or-none-rerun.md`): oracle 1 (66/66, guards 3/3), nop 0, 4 wrong patches all 0, repeat 1.

**11 / 11 re-validated.**

## Capture fix in the ladder (after the lock, pipeline only)

The first ladder run put the advisor options, including a live ranker object, into the pipeline's step state. `repoforge sessions verify` then reported "state not stored: advisor" for 7 of 8 steps. The mutant step now rebuilds the options from `argv`. The five ladder sessions of the second run capture every step: 8/8 for conflicts-with and duration, 2/2 for the three that stop at the reference. This changes only `scripts/research/pipeline.py`; the advisor code measured in Stage 5 is untouched.
