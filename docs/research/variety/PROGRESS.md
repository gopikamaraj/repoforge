# Variety night run: progress

Plan: `variety-night-prompt.md` (in the folder above the worktrees). Worktree `..\repoforge-variety`, branch `research/variety`, base `v1.3-submission` (`90bb414`). No `v1.4-submission` tag existed.

## How to run things here
- Python: `.venv\Scripts\python.exe`; CLI: `.venv\Scripts\repoforge.exe`; set `PYTHONIOENCODING=utf-8`.
- Git: always `git -c core.longpaths=true ...` (two evidence paths exceed 260 characters).
- Model settings: `--env-file ..\repo-forge\.env` (read only by the settings loader; never open or print it).
- Raw logs (git-ignored): `workspace\variety\logs\`.
- Clock gates (local, 2 Dec): Stage 4 starts only before 04:00; Stage 3 stops at 04:30; Stage 5 by 05:30; Stage 7 by 07:30.

## Done (as of 00:40, 2 Dec)
- Stage 0: setup record, config check, before picture, baseline suite (901 passed, 1 skipped), `research/chain` absent.
- Stage 1: `repoforge variation cards`, PREREGISTER.md (committed before measuring), before cards.
- Stage 2: search finished (`evidence/02/build.json`): 7 contracts `contracts/click/bugfix/bug-01..07`, 4 families.
  bug-01 ACCEPTED; 02-07 queued.
- Stage 3: adapter, image + baseline, API study, four zod contracts, Lean reuse check. ACCEPTED:
  `zod-trim-value-min-size-value-regex`, `zod-together-with`, `zod-key-value`; `duration` queued.

## Update 04:00, 2 Dec
- Runner finished: **11 of 11 ACCEPTED** (7 click bugfix in 4 families, 4 zod). `tasks/variety/set.json`, static checks
  (`evidence/05-static.json`), after cards (`evidence/05-variation-cards-after.*`), tables (`var_results.py` ->
  `evidence/07-results.json`, `07-tables.md`) are committed. T1, T2a, T2b are met on these numbers.
- Stage 5 running (detached): `workspace\variety\twice.ps1` (rebuild twice, to `evidence/05-twice.json`, no new task
  after 06:45; log `logs\twice.log`) and `workspace\variety\suite.ps1` (suite twice, `logs\suite1.log`, `suite2.log`).
- Still to do: `rebuild_compare.py` for the 23 base packages (after `twice`; Docker, one job at a time), then Stage 6
  (worktree `..\repoforge-v15`, branch `release/v1.5-candidate`, no tag), Stage 7 (`VARIETY_RESULTS.md`, then `DONE`).
- Honest findings to report: no change task (V-D19); new-family local flow not run (V-D20); Lean covers only
  bug-04/07 originals partially and none of the other bug specs (V-D21); bug-01 and bug-05 have IR distance 0.0 (same
  op multiset, different bug, different code sites); `all-or-none` and `zod-together-with` also distance 0.0 across
  repos; home-path commit (V-D23).

## Exact next action
1. Job runner builds and validates the queue (`workspace\variety\queue.txt`). Results: `evidence/jobs.jsonl`.
2. Change search made 0 tasks (V-D19); Lean done (`evidence/04-lean/certify.json`). The queue ends with `end`:
   when the runner finishes (about 03:35, 2 Dec) go on. Stage 6 plan: extend `scripts/release/submission_set.py` to
   add a "variety" section from `tasks/variety/set.json` (never hand-edit SUBMISSION_SET.md).
3. `var_set.py`, then Stage 5 (`var_recheck.py static` and `twice`, `rebuild_compare.py`, suite twice, cards after).

## Long-running jobs (detached processes; they survive a usage-limit stop)
Updated 00:40, 2 Dec.

| Command | PID | Log |
|---|---|---|
| `python -u scripts/research/var_job.py workspace\variety\queue.txt --until 04:20` (started 21:38) | 13488 | `workspace\variety\logs\runner.log`; per job `logs\jobs\`; results `evidence/jobs.jsonl` |
| `workspace\variety\chain-change-lean.ps1` (var_change `--want 2 --minutes 50`, then var_lean certify; started 00:40) | 29156 | `workspace\variety\logs\change.log`, `logs\lean.log` |

The runner keeps its list of finished jobs in memory: if it is restarted, first remove finished lines from the queue.
Containers: names prefixed `research-var-` (RepoForge's) or created by Harbor for a trial.
