# Package runner: Stage 0 audit

Branch `ui/package-runner`, from tag `v1.6-submission` (`f17e3886`). Screenshots were taken from the existing UI served on
127.0.0.1 (`docs/ui/audit/`). No `.env` was read (the server ran with `--env-file` pointing at a missing file).

## What the UI has today

| Page (route) | Code | What it shows | Screenshot |
|---|---|---|---|
| Task list `#/factory/tasks` | `factory.js` `viewFactoryTasks`; `/api/p/tasks` | 21 cards (v1.6 set after the bug-fix and zod removals), filters | `audit/audit-tasks.png` |
| Task detail `#/factory/task?id=click-<id>` | `factory.js` `viewFactoryTask`; `/api/p/task` | instruction, provenance, **spec graph (SVG DAG)**, derived-case table (rule, kind, public, guard, outcome), reference diff, wrong solutions (diff, node), kill matrix, Harbor result, build twice | `audit/audit-task.png` |
| Validation `#/factory/validation` | `viewFactoryValidation`; `/api/p/validation` | the Harbor matrix from committed evidence, one cell per run, links to the source | `audit/audit-validation.png` |
| Run it `#/factory/run` | `viewFactoryRun`; `/api/p/run-options`, `/live`, `/recorded`, `debug/*` POST | runs the **factory pipeline** (spec to build to validate) through the step-debugger session engine, or shows a recorded run; step list with input and output | (the existing page, run with a recorded run) |
| Stepper / debugger `#/debug`, `#/druns` | `debug.js`, `debug_api.py` | step-through of a pipeline session, breakpoints | not needed for this work |

Server: `http.server`, 127.0.0.1 only, strict CSP, per-launch token on every POST (`X-RepoForge-Token`), Host and Origin checks.
Routes: GET `api/p/*` read committed files through `sources.py`. POST routes exist only for the debugger.

## What is missing for Stages 1 to 3

1. **Package view (Stage 1).** Nothing shows the five package parts as shipped under `tasks/`, with SHA-256 of each. The task detail shows
   the contract's instruction and reference diff, not the package's files, `tests/` lists, `test.sh`, `Dockerfile` or `task.toml`.
   There is no route that reads a package folder. Needed: a `/api/p/package` route (read-only, from `tasks/<set>/click-<id>/`).
2. **Running a package (Stage 2).** "Run it" runs the factory pipeline; it does not run `harbor run -a nop|oracle` on a shipped package
   and does not run a wrong solution against it. Nothing streams (the page polls `p/live`). There is no per-test table, no reward
   panel, no cancel that is limited to the run's own processes, no lock file (it checks `docker ps` only), and no replay of
   `evidence/validation/<task>/official/`. Needed: a run manager (subprocess, lock, SSE), run-output folder `runs/ui/<timestamp>/`
   (now git-ignored), POST routes behind the existing token check, and a replay builder.
3. **Spec interpreter view (Stage 3).** The spec graph and the case table exist (outcome from the interpreter), but a case cannot be
   picked and evaluated node by node, there is no typed input, no link from a case to its feature test and to the nop and oracle
   results, no per-mutant answer, and no Lean certificate per case. Needed: an evaluator that records each node's input and output
   (the interpreter returns only the final outcome today), a mutant evaluator, and a route that joins cases, tests, evidence and Lean.

## Findings to fix on the way (UI text, not packages)

- **A1. The Validation page still says "wrong-patch runs with reward 0 (kill rate)" and "every wrong patch must score 0".**
  v1.6 follows the Participant Guide rule 6: a wrong solution must score **below 1.0**. The card reads `7 of 60`, the old meaning.
  It must read the v1.6 evidence (`evidence/VALIDATION_SUMMARY.md`: 53 wrong solutions on the counted tasks, all below 1.0). The
  numbers come from `metrics.py`; the text from `content/`. Fix in Stage 1 with the package pages (UI text and metric, no package change).
- **A2. "oracle" is used for the reference solution and loosely for our interpreter in a few strings.** Rule: "oracle" only for Harbor's
  `-a oracle`; our IR interpreter is the "spec interpreter". Audit of UI strings to follow in Stage 3 (code identifiers keep their names).
- **A3. The task detail uses ids with a `click-` prefix; the v1.6 manifest uses ids without it** (`tasks/MANIFEST.json`, 21 rows, path per row).
  The package route will accept the UI id and map it through the manifest.
- **A4. The page lists "Baseline 2434 pass" per row from older evidence; it is still true at the pin and is left alone.**

## Tooling notes

- Python for the server and tests: the release worktree's venv with `PYTHONPATH=<this worktree>/src` (the editable install points at
  another worktree; the venv is only executed, never changed). No `pip install`, no network.
- Screenshots: system Python with Playwright and the installed Chromium. Harbor 0.25.0 is on PATH. Docker was idle (`docker ps` empty).
