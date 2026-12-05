# Environment-dependent paths in Phase 4 and 5 (the P5-D17 pattern)

A session's re-run recipe is its argv. The session records the environment variables whose names start with `REPOFORGE_` or `RESEARCH_` (`stepper/capture.py`, `_safe_env`), but a re-run under `sessions verify` does not restore them. It also does not record `ADVISOR_*` or `P4_*`.

## Every path taken from the environment (`scripts/research/*.py`, `src/repoforge/advisor`, `src/repoforge/synth`)

| Script | Variable | What it locates | Default when unset | Recorded by the session? |
|---|---|---|---|---|
| `p3_common.py` | `RESEARCH_P3_EVIDENCE` | Phase 3 writer: evidence folder and call log | `docs/research/phase3/evidence` | yes (not restored on re-run) |
| `p3_common.py` | `RESEARCH_P3_DRAFTS` | Phase 3 writer: raw call records | `workspace/p3-drafts` | yes (not restored) |
| `p4_mutants.py` | `RESEARCH_MUTANTS_EV` (or `--ev`, P5-D17) | E4 evidence folder | `docs/research/phase4/evidence` | yes (not restored); `--ev` is in argv |
| `p4_mutants.py` | `ADVISOR_CALLS_LOG` | call log the cap counts | `<EV>/<stage>/model-calls.jsonl` | **no** |
| `p4_mutants.py` | `ADVISOR_COMPILES` | compile budget | 25 | no (the budget is in each `advisor.setup` event) |
| `pipeline.py` | `RESEARCH_EVIDENCE_ROOT`, `RESEARCH_PIPELINE_SUBDIR` | pipeline evidence folder | `phase0/evidence`, `06` | yes; the root is also kept in step state (`evidence_root`) |
| `pipeline.py` | `ADVISOR_CALLS_LOG`, `P4_STAGE` | advisor call log | `phase4/evidence/<P4_STAGE>/model-calls.jsonl` | **no** |
| `pipeline.py` | `P4_CALLS`, `ADVISOR_COMPILES`, `ADVISOR_STRICT`, `ADVISOR_MUTANT_RANKER`, `ADVISOR_MUTANT_WRITER`, `ADVISOR_MUTANT_FROM_PIN` | cap, budget, gate, mutant ranker and routes | 1000, 25, off, reference's ranker, on, on | **no** (budget, `strict` and ranker are in each `advisor.setup` event) |
| `pipeline.py`, `replay.py` | `REPOFORGE_TRACE_FLOW` | trace import label | by `--model` | yes |
| `stage3_calibrate.py`, `stage4_golden.py` | `RESEARCH_EVIDENCE_ROOT` | Phase 0 evidence | `phase0/evidence` | yes (not run in Phase 4 or 5) |
| `p4_mutants.py`, `p5_run.py`, `pipeline.py` | (constant) | advisor raw call records | `workspace/p4-drafts` | n/a |

## Runs that read or wrote the wrong folder

1. **Verify re-runs of the E4 replay.** Five re-runs read `phase4/evidence/05/model` instead of Phase 5's folder, and rewrote two Phase 4 files (`E4-985ca165-m1-…diff`, `.replay.json`):
   - two re-runs of `…-6628c7` (`entry-2df32c` and one more);
   - two of `…-69a1fb` (`entry-cbc2fc`, `entry-7d774c`);
   - two of `…-2a2ef6` (`entry-05d4b3`, `entry-f4780b`).

   The bytes written are identical: `git diff docs/research/phase4` is empty. Effect: those three sessions were reported "not reproducible". Fixed by `--ev` (P5-D17); `…-3fb502` is reproducible. **No number changes.**
2. **The test suite's verify re-run of `p3_repro.py`** (`tests/research/test_capture_pipelines.py::test_phase3_model_written_reference`). The test sets `RESEARCH_P3_EVIDENCE` to a temp folder, but its `_verify` re-run does not restore it, so the re-run used `docs/research/phase3/evidence`.
   - `phase3/evidence/model-calls.jsonl` was rewritten at 18:34:39 IST on 28 Nov, inside the Stage 0 suite (18:32–18:42), with the same 568 lines. The only difference is CRLF line endings; `git status` shows no change.
   - **No number changes**; Phase 3's call count is still 568 lines.
   - The same will happen in any later suite run until the re-run restores the recorded variables.
3. **Phase 5's raw advisor call records** (prompt and response per call) went to `workspace/p4-drafts` (a constant in `AdvisorClient`), the folder Phase 4 used. Folders are named by time and run (`20261128T…-p3-…`), so nothing was overwritten.
   - The call cap counts `phase5/evidence/model-calls.jsonl` (`ADVISOR_CALLS_LOG`, set for every Phase 5 model run), so **the 800 cap and the call counts are unaffected**.
4. **Phase 5 model runs checked for their settings:**
   - Ladder runs (`p5_ladder.sh`): all set `ADVISOR_CALLS_LOG`, `RESEARCH_P3_EVIDENCE`, `RESEARCH_P3_DRAFTS`, `RESEARCH_EVIDENCE_ROOT`, `RESEARCH_PIPELINE_SUBDIR`.
   - E4 runs: `RESEARCH_MUTANTS_EV` and `ADVISOR_CALLS_LOG`.

   The sessions' recorded `env_vars` confirm the `RESEARCH_*` values for `…-795e50` and `…-c18a4f`. The budget (40) and `strict` are confirmed by each `advisor.setup` event, since `ADVISOR_*` is not recorded.

**Phase 4 runs:** Phase 4's scripts ran on their defaults, which are Phase 4's own folders. No Phase 4 evidence file differs from its commit. No reported number changes.

## Fixed (P5-D19)

An entry session's initial state now holds the `RESEARCH_*`, `ADVISOR_*` and `P4_*` variables (secret-like names excluded). Its run step sets them while it runs, so a re-run uses the original values, and the session's environment record lists `ADVISOR_*` and `P4_*` too.

After the fix, `tests/research/test_capture_pipelines.py` (8 passed) leaves `phase3/evidence/model-calls.jsonl` untouched: same modification time before and after. Sessions recorded before the fix behave as before, so `--ev` (P5-D17) stays for the E4 replay.
