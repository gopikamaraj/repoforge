# UI revamp: inventory (Stage 0)

Worktree `repoforge-ui`, branch `ui/revamp`, started from `research/phase4` (3e89cfd).

The UI may only show numbers it reads from repository data when the page renders. This file lists:
- what data exists;
- which page needs which number, and where that number comes from;
- what has no source yet.

## 1. What the UI serves today

`src/repoforge/ui/server.py` runs a standard-library HTTP server bound to 127.0.0.1 only, with a strict CSP and a per-launch token for POST. Every GET route is read-only.

**Trace endpoints** (`api.py`), read from the sqlite index of `.repoforge/traces`:

| Endpoint | What it returns |
|---|---|
| `/api/meta` | step names, help text, rungs, statuses, reason codes, flows, run ids |
| `/api/runs` | one row per imported run: flow, counts, accepted units |
| `/api/trace`, `/api/cell` | the unit × step grid and one cell's events, artefacts and re-run command |
| `/api/artifact` | one stored artefact's text |
| `/api/calls`, `/api/call` | model calls and one call's prompt and response |
| `/api/templates` | prompt templates by hash |
| `/api/breaks`, `/api/break_units` | failure reasons by step |
| `/api/coverage` | which steps each flow records |

**Debugger endpoints** (`debug_api.py`), read from `.repoforge/sessions`:

| Endpoint | What it returns |
|---|---|
| `debug/sessions`, `debug/session`, `debug/state`, `debug/value` | sessions, one session's steps, and the state at a checkpoint |
| `debug/calls`, `debug/call`, `debug/substeps` | model calls and sub-steps of a session (for example the `advisor.*` decisions) |
| `debug/log` | a step's printed output plus the tail of the newest files it wrote: Docker and Harbor logs, already redacted |
| `debug/starts` | the specs a session can start from (`starts.list_specs()`) |
| `debug/runs`, `debug/run`, `debug/capture`, `debug/blob` | captured CLI and script runs |
| POST `debug/create` | starts a session, for example `{"kind": "spec", "spec": ...}`, which runs the `spec_compiled` flow; also `control`, `edit`, `fork`, `option`, `decide`, `from-here` |

The trace index and sessions are local and git-ignored. A fresh clone has neither, so the new pages must not depend on them. Only the Developer menu and Run it use them.

## 2. Evidence the new pages can read

Every source below is a file in git, read either from this worktree or, where noted, from another branch with `git show <branch>:<path>`. Both are read-only (ADR-UI-1).

| Data | Source | Holds |
|---|---|---|
| Task packages | `tasks/{factory,generated,research-ir}/<id>/` | `instruction.md`, `task.toml`, `solution/patch.diff`, `tests/test_feature.py`, `tests/verifier.json`, `repoforge-build.json` (build id, contract SHA, calibration) |
| Contracts | `contracts/click/*`, `contracts/research-ir/*` | `contract.toml`: task, variation cell (`[task.variation]`), wrong patches and what each breaks, `[extensions.repoforge_ir]` provenance per artefact. Also `spec.ir.yaml`, `reference.diff`, `wrong/*.diff`, `test_feature.py` (rule tags `@rule(op, kind, case)`) |
| Phase 5 contracts | branch `research/phase5`, `contracts/research-ir/{variadic-min,count-cap,value-pattern}` | the same files |
| Pipeline runs (kill matrix) | `docs/research/phase*/evidence/**/<feature>/{run-pin,run-reference,mutants/<id>}/junit.xml` and `pipeline.json` | per-test JUnit results at the pin, with the reference and with each spec mutant; `pipeline.json` holds the reference holes and their rung, mutants, kill rate and Docker counts |
| Harbor validations, per test | `docs/evidence/step2/runs/*/*/validation.json`, `docs/evidence/step3*/validations/*/*/validation.json` | per-run reward, behaviour and guard counts, `feature_not_passed` |
| Harbor validations, per task | `docs/research/phase4/evidence/04/revalidate-11.md` and `revalidate-all-or-none-rerun.md`; Phase 5's `docs/research/phase5/evidence/04/harbor-new.md` and `harbor-revalidate-11.md` (branch `research/phase5`) | factory-report tables: verdict, oracle, nop, wrong-patch rewards, repeat |
| Duplicate scores | `docs/research/phase3/evidence/07/retry2/d7/d7.json`; Phase 5's `docs/research/phase5/evidence/04/d7/d7.json` | per task: the functions changed and the changed-line elements; per pair: function and line Jaccard |
| Build twice | branch `research/phase5`: `docs/research/phase5/evidence/04/build-twice.json` | package and image tree hashes for the 3 Phase 5 tasks |
| Phase reports | `docs/research/phase{0..4}/PHASE*_RESULTS.md`; `research/phase5`: `PHASE5_RESULTS.md`, `PITCH_NUMBERS.md`; `research/wave1`: `docs/research/wave1/PROGRESS.md` (Wave 1 has no results file) | target tables (target, result, met), headline text, next steps |
| Model-call logs | `docs/research/phase{3,4}/evidence/**/model-calls.jsonl`; `research/phase5`: `docs/research/phase5/evidence/model-calls.jsonl` | one line per call |
| Decision logs (LLM-Modulo) | `docs/research/phase4/evidence/0{3,5}/**/E4-*.replay.json`, `replay-*.txt` | a recorded decision log and the result of replaying it byte for byte |
| Disclosures | `MANUAL_EDITS.md`, `KNOWN_LIMITATIONS.md`, `ARCHITECTURE_DECISIONS.md`, `README.md` | |
| Hackathon | `docs/hackathon/requirements.md` | form fields and limits, judging criteria and weights, the deck template |

## 3. Numbers per page, with sources

Every number is a metric in `src/repoforge/ui/metrics.py`. Each metric records its value, the file it came from and how it was computed, and content files refer to it as `{{metric:<id>}}`.

| Page | Number | Metric id | Source |
|---|---|---|---|
| Overview, Journey | accepted tasks with new behaviour | `tasks.accepted_new_behaviour` | `research/phase5:PITCH_NUMBERS.md`, heading "Accepted tasks with new behaviour" |
| Overview | packages in the submission set, and how many are ACCEPTED | `tasks.packages`, `tasks.accepted` | computed from the task sets in `content/submission.yaml` and their latest verdicts |
| Overview, Results | references with no model-written code | `prov.no_model_code` | `research/phase5:PITCH_NUMBERS.md`, provenance table |
| Overview | wrong patches killed by Harbor | `validation.wrong_killed` | the factory-report tables plus `validation.json`; computed |
| Overview | model spend | `cost.model_usd` | Phase 3 cost table ("$0 (local)"); every other call log is local Ollama |
| Overview, Results | replay byte-identical | `replay.phase4`, `replay.phase5` | Phase 4 "Replay results" total row; `research/phase5:PITCH_NUMBERS.md`, Replay |
| Validation | kill rate, repeatability | `validation.kill_rate`, `validation.repeat_equal` | computed from the same tables |
| Results | encodable share of real commits: Phase 0, Phase 1 held-out, Phase 2 B3 | `rq1.phase0`, `rq1.phase1_heldout`, `rq1.phase2_b3` | each phase's target table |
| Results | Phase 4 funnel: site recall, a passing candidate exists, accepted | `p4.site_recall_e1_heldout`, `p4.combo_e1_heldout`, `p4.accept_e1_heldout` | Phase 4 targets and the candidate-recall section |
| Results | model vs heuristic vs random | `p4.mhr.*` | Phase 4 table "Model vs heuristic vs random", Total row |
| Results | reproducibility: Phase 3 2/5 against Phase 4 21/21 | `p3.repro`, `replay.phase4` | Phase 3 "Determinism" section; Phase 4 replay table |
| How it works | share of artefacts per rung | `ladder.*` | `contract.toml [extensions.repoforge_ir]` for each task in the set; computed |
| Journey | per-phase targets | (table rows, not metrics) | each phase's target table, parsed when the page renders |

## 4. Gaps (shown as "not measured yet")

- **Baseline column for every task:** the full suite at the pin is recorded per build (`repoforge-build.json` calibration) for Step 2 packages, but not in the committed evidence of every research task.
- **Per-test Harbor results for the 11 research tasks and Phase 5's 3:** the committed reports give per-task counts only. Their per-test `validation.json` sits in git-ignored `repoforge-data/`. The kill matrix for these tasks therefore comes from the pipeline's Docker runs (pin, reference, mutants), labelled as such; the Harbor row comes from the report tables.
- **Public or hidden for each case:** recorded only inside the case deriver. The page derives it again with the repository's own deriver, which is code and deterministic, when the spec loads with this branch's IR. Otherwise it shows "not measured yet".
- **Build-twice hashes:** only the three Phase 5 tasks have them.
- **Wave 1:** unfinished. It has no results file, only a progress log with a stage table.
- **Demo video, deck PDF, public repository and release ZIP links:** the owner fills these in `content/submission.yaml`; until then they show "link not set".
- **Agent difficulty (pass@k of a real agent):** Wave 1 started it and has not reported.

## 5. Submission material and where each part comes from

| Submission field or deck section | Source |
|---|---|
| Challenge | `content/submission.yaml` (fixed: Coding Task Factory) |
| Prototype brief (≤ 1024 characters) | `content/submission.yaml`, a draft written from the README, the CLAUDE.md "Current state" section and the phase reports |
| Technology stack (≤ 1024 characters) | `content/submission.yaml`, a draft written from `pyproject.toml`, `README.md` and the Harbor and Ollama notes |
| Public GitHub repository link, demo video link, deck PDF (≤ 5 MB) | `content/submission.yaml`; the owner fills them |
| Deck 1: team, leader, problem | `content/factory.md`, front matter and "Problem" |
| Deck 2: the idea | `content/factory.md`, "Idea" |
| Deck 3: opportunity and USP | `content/factory.md`, "Opportunity" |
| Deck 4: features | `content/factory.md`, "Features" |
| Deck 5: process flow | the process-flow diagram, generated from the step list in `content/factory.md` |
| Deck 7: architecture | the architecture diagram, generated from `content/factory.md` |
| Deck 8: technologies | `content/submission.yaml`, the technology list |
| Deck 9: cost | the `cost.*` metrics |
| Mandatory deliverables | checklist in `content/submission.yaml`, each item checked against the repository (a file exists, a link is set) |
| Reused components and manual edits | `README.md` "Reused components", `MANUAL_EDITS.md` |
