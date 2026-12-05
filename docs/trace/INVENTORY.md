# Trace inventory: what every past run left on disk

Written before any trace code (Stage 1). Paths are relative to the Innodata folder that holds the worktrees.
Gitignored files are included: they were listed from disk, not from git. Nothing below was opened if its name
suggests a secret (`.env`, `.env.*`, `*secret*`, `*credential*`, `*.pem`, `*.key`).

## Worktrees (Stage 0)

| worktree | branch | HEAD | holds |
|---|---|---|---|
| `repo-forge` | `step3b-local-flow` | 3edc535 | Step 1 jobs (`jobs/`, gitignored), Step 2 and Step 3 evidence, Step 3b counted run |
| `repoforge-localflow` | `step3c-localflow-tuning` | bd64bf2 | superset of the drafts: Step 3 runs 1–4, Step 3b (counted + superseded), Step 3c, all `drafts/dev/*` |
| `repoforge-overnight` | `overnight-extras` | e5cf319 | KL-1 tamper matrix, mutation scores, zod recon, Lean spike (not pipeline runs; not imported) |
| `repoforge-research` | `research/phase0` | ed328db | Phase 0 evidence + its gitignored `repoforge-data/research-validations/` (4 tasks) |
| `repoforge-research-p1` | `research/phase1` | 5e003b2 | Phase 1 evidence + its gitignored research validations (4 tasks) |
| `repoforge-research-p2` | `research/phase3` | 4bfae6c | Phase 0–3 evidence (committed), `workspace/p3-drafts/` (gitignored, 46 runs, 568 call records), research validations (11 tasks) |
| `repoforge-research-w1` | `research/wave1` | d3bf41e | Wave 1 (in progress: a D1 block was running when this was written), `workspace/w1-drafts/` (53 call records) |
| `repoforge-trace` (new) | `tools/trace-ui` | from 4bfae6c | this tool |

**Base choice.** `git merge-base --is-ancestor main research/phase3` succeeds, so the base is `research/phase3`.
It has the spec-compiled pipeline and the Phase 3 model rung, but **not** the Step 3b/3c `local_flow` package
(that branch forked from `step3-drafting` at c06205d). The shared drafting client (`repoforge.drafting.chain.Drafter`)
is on the base, and every model call of every flow went through it, so hooking it covers live model calls of any
flow that is later merged. Localflow step boundaries are covered by backfill only.

## One row per run

Legend for the step columns: **yes** = inputs and outputs of the step are on disk; **partial** = outputs or a
summary only; **no** = only the result is named in a Markdown report.

| run | where its files are | units | per-step I/O saved | model prompts | model responses | failure reasons | reconstructable |
|---|---|---|---|---|---|---|---|
| **Step 1** (hand-made task `click-conflicts-with`) | `repo-forge/docs/evidence/step1/{runs,runs-v2,wrong-patches,baseline}`, `repo-forge/jobs/step1*` (gitignored Harbor jobs), `tasks/click-conflicts-with` | 1 task; 16 Harbor runs (oracle, nop, 2 wrong, 3–4 tamper; v1 and v2) | spec/code/tests: no (written by hand, only the final files); validate: yes (Harbor result per run) | none (no model) | none | partial (Harbor reward + STEP1_RESULTS) | ~35%: Harbor runs and their rewards; no step history before the final task |
| **Step 2** (factory, 5 hand-written contracts) | `repo-forge/docs/evidence/step2/{validations,builds,runs}`, `contracts/click/*`, `tasks/factory/*` | 5 contracts → 5 tasks; validation attempts incl. earlier REJECTED ones | spec: final contract only; build: partial; validate: yes (`validation.json` per attempt) | none | none | yes (`validation.json` `reasons`) | ~55% |
| **Step 3 runs 1–2** (direct flow, Ollama) | `repoforge-localflow/drafts/20261125T014250Z-generate-0d5916`, `…020056Z-generate-a43f24`; `docs/evidence/step3/runs/*` | 10 + 10 attempts (each: cell → one idea) | yes per role (spec / tests / implement / adversary): `spec.json`, per-call records; `attempt.json` stage + reasons + local runs | yes (`<role>-<n>.prompt.txt`) | yes (`raw_response`) | yes (`attempt.json` `reasons`, record `error`) | ~80% |
| **Step 3 run 3** (direct, Gemini) | `drafts/20261125T021008Z-generate-f81179`; validations under `docs/evidence/step3/validations` | 10 attempts (a10 has only `brief.json`) | yes | yes | yes | yes | ~80% |
| **Step 3 run 4** (claude-cli + Ollama) | `drafts/20261125T052259Z-generate-2ab076` | 3 attempts (a03 brief only) | yes | yes (claude-cli calls recorded the same way) | yes | yes | ~80% |
| **Step 3 dev/aborted starts** | `repoforge-localflow/drafts/dev/2026112501*`, `…3d589b-aborted-max-tokens`, `…caf886-superseded-parse-fallback`, `…8a6eef` | 1–4 attempts each | yes | yes | yes | yes | ~80% (imported, labelled superseded) |
| **Step 3b** counted run (local flow) | `repoforge-localflow/drafts/20261125T153113Z-generate-0bb11d`; `docs/evidence/step3b/*` | 15 attempts, up to 3 ideas each (45 ideas) | yes: `context-pack.md`, `brief.json`, per-call records with code `problems`, `steps.jsonl`, `attempt.json` (`tried[]` with stop step + reason per idea, `local_runs`, `validation`) | yes (709) | yes | yes (per idea `step`/`reason`, per call `problems`) | ~90%: rendered tests and reference patches exist only for ideas that reached the contract |
| **Step 3b superseded starts** | `drafts/dev/20261125T0556*…20261125T1451*` (`stopped-dev*`, `superseded-*`), `…065651Z-generate-fe13b0` | 1–3 attempts each | yes | yes | yes | yes | ~85% (imported, labelled) |
| **Step 3c** measured run | `repoforge-localflow/drafts/20261126T132954Z-generate-079ead`; `docs/evidence/step3c/*`; `workspace/measure-contracts` | 12 attempts (a12 partial, stopped at the time box) | yes (adds C3a/C3b/D-body steps) | yes (532) | yes | yes | ~90% |
| **Step 3c dev runs / D side test** | `drafts/dev/20261126T*` (`d-side-test-*`, `stopped-thinkcap`, `stopped-bodyindent`, `1fed44`, `superseded-tuples`) | 1–3 attempts each | yes | yes | yes | yes | ~85% |
| **Phase 0** (IR → task, no model) | `repoforge-research-p2/docs/research/phase0/evidence/{06/<id>/pipeline.json, 07/annotations.json, 08}`; validations in `repoforge-research/repoforge-data/research-validations` | 6 feature specs; 48 spec mutants; 46 RQ1 commits (hand labels) | yes per pipeline: spec, reference diff, test module, Docker pin/ref counts, mutants with outcome, instruction, contract | none (no model) | none | yes (mutant outcome, unresolved holes, RQ1 `missing`) | ~75%: synthesis tries summarised, not each try |
| **Phase 1** (catalogue growth, replay) | `phase1/evidence/{replay/*.json (30), 07/<task>/pipeline.json (+attempt1/2), 08, coverage.json, 10-regression}` | 30 replayed commits (26 dev + held-out), 4 tasks (+ 4 retry attempts) | replay: yes (faithful at C/P, compile holes, parent suite); task: yes | none | none | yes (verdict, unresolved holes) | ~75% |
| **Phase 2** (generalise; blind batches) | `phase2/evidence/{00-baseline-replay, 02/replay-*, 03/B1, 03/era, 04/replay, 05/replay-all, 06/B2, 08/B3, 07/tasks, dev-set.json, batches.json}` | ~170 replay records over 35 dev specs + 3×6 blind + 8 era-stress commits; 2 tasks | replay: yes; blind rows: class + note (`summary.json`) | none | none | yes (failure class: IR / binding / version / spec, with a note) | ~75% |
| **Phase 3** (model writes code) | `phase3/evidence/{00-baseline-replay, 02/replay, 02-format1/replay, 03/{tasks,dev}, 04/replay, 06/replay, 07/<spec>/pipeline.json (+retry1/2), 09/regression, model-calls.jsonl, benchmark.json}`; `repoforge-research-p2/workspace/p3-drafts/<run>/<attempt>/patch-<n>.{json,prompt.txt}` | ~200 replay records; 6 factory specs × 3 tries; 83 task mutants + 10 dev mutants; 568 model calls | yes; per-round outcome (`llm.log`), prompt SHAs per round | yes (568 prompt files) | yes (`raw_response`) | yes (round outcome: tests failed / malformed / did not apply; output-cap flag from `done_reason`) | ~85% |
| **Wave 1** (in progress) | `repoforge-research-w1/docs/research/wave1/evidence/{agent-runs.jsonl, runs/<id>/, model-calls.jsonl, agent-model-calls.jsonl, 04, 06}`; `workspace/w1-drafts` | 3 agent runs (so far); 9 T1 tasks × cheats; 53 T1 model calls; 302 agent proxy calls | agent runs: yes (summary, diff, scores, trajectory.gz); T1: yes | T1: yes; agent calls: no (metadata only; prompts live inside trajectories) | T1: yes; agent: in trajectories | yes (reward, failed tests) | ~60% |

## What no past run saved

- **Code-rung internals at step granularity.** The search's individual tries (Phase 0–2) are only summarised
  (`tries`, `holes`, `reference-synthesis-log.txt`).
- **Rendered tests / reference patches of localflow ideas that died before the contract.** Only the case table
  inside the prompt of the next step and the per-call responses survive.
- **Step timings for research pipelines** below the whole pipeline (`seconds`).
- **Agent prompts in Wave 1's proxy log**: counted, not stored (they are inside each run's trajectory).
- **Step 1 and Step 2 authoring**: contracts, tests and references were written by a person (Claude Code session);
  only the final files and Harbor outcomes exist.
