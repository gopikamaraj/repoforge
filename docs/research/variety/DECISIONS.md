# Variety night: decisions taken without the owner

Each entry: the choice, and why.

- **V-D1. Base tag `v1.3-submission` (`90bb414`).** No `v1.4-submission` tag existed when the worktree was created.
  `release/submission` had newer, untagged v1.4 commits (head `1bb0518`, clean); they were not used and that worktree
  was not touched.
- **V-D2. `git -c core.longpaths=true` for every git command here.** Two evidence paths exceed 260 characters, so a
  plain `git worktree add` failed. A per-command setting changes no shared configuration.
- **V-D3. Docker Desktop was started by this run** (it was not running). No container that this run did not create is
  removed or restarted.
- **V-D4. Own virtualenv** (`.venv` in this worktree) and own copies of the click checkouts under `workspace/`
  (copied from `repoforge-release/workspace`, read only).
- **V-D5. Model: `gemma4:31b` only.** Neither `qwen3-coder:30b` nor `devstral-small-2:24b` is installed on the
  configured server, so there is no side test. Nothing is pulled.
- **V-D6. Spec "at the pin".** A spec is a bugfix candidate when every test generated from it passes at 8.5.1, either
  as written or re-read at the pin (target era removed, commit set to the pin). The variant used is recorded per spec
  (`evidence/02/screen.json`). Duplicate specs (identical generated tests) are taken once.
- **V-D7. Code search is a deterministic bug rung.** Bindings add new API, so they cannot express a mutant of existing
  behaviour. Before any model, a fixed-order search over single edits of the code the distinguishing tests execute
  (`synth/bug_search.py`) is used; it is the repository ladder's "search" rung, so its bugs are tier deterministic.
  The first build run showed that one-function bugs in click's busiest functions fail the strict gate (S_site 0.5
  against a counted two-function task). The search now does not try edits in such functions. The gate itself is
  unchanged; this only avoids work that it would reject. Run 1's record: `evidence/02/build-run1-stopped.json`.
- **V-D8. Extra mutation operators for bugs** (`synth/bug_mutants.py`: flag activation, merge policy, help-option
  order, prompt default, help rendering). Each changes one rule of one operation. `mutants()` is unchanged, so
  existing packages, wrong patches and certificates are unaffected.
- **V-D9. zod lockfile repair.** zod v4.6.7's `pnpm-lock.yaml` (written by another package manager) lacks the entry
  for `zod@4.6.7`, so pnpm refuses `--frozen-lockfile`. The adapter adds exactly that entry (registry integrity hash)
  before the frozen install and restores the file. A non-frozen install was rejected: it changed resolved versions.
- **V-D10. zod bindings are hand-written by this session** (Claude Code), recorded as `binding_provenance =
  "human-authored"`. The compiler from spec operations to TypeScript is code, so under the repository's tier rule the
  zod tasks are deterministic. Owner: confirm you are content with that label.
- **V-D11. zod verifier suite** is vitest projects `zod` and `@zod/mini`, runtime and type tests. The integration,
  resolution and treeshake packages are not run (they need a build step or network). Feature tests use their own
  vitest config without type checking.
- **V-D12. zod artifacts** are the two source folders, not `/app`: `node_modules` is full of links the Windows host
  cannot copy. The verifier lays the sources over its pristine checkout and restores every test file.
- **V-D13. The model-led local flow was not run on zod** (Stage 3 step 5). Its renderer, reference step and checks
  write and run Python (`drafting/local_flow/render.py`: pytest tests, `libcst` edits), and its adapter interface is
  `PythonUvPytestAdapter`'s fields. The zod adapter cannot satisfy it without a TypeScript flow, which is not built.
- **V-D14. Docker naming.** RepoForge's containers, images and volumes carry the prefix `research-var-`
  (`REPOFORGE_DOCKER_PREFIX`, set by `scripts/research/var_job.py`). Harbor names its own trial containers and images;
  those are not prefixed.
- **V-D15. The memory rule** is applied once before each task's build-and-validate job: under 6 GB free (always the
  case here: the owner's editor and browser use most of the 15.7 GB) this run's stopped containers are removed and the
  runner waits 5 minutes, then proceeds. Waits are in `evidence/jobs.jsonl`.
- **V-D16. Bugfix upstream screening on the host.** Candidate bugs are screened with click's suite on Windows
  (to prefer contained bugs); the recorded fail-to-pass tests come from the container calibration
  (`repoforge-build.json`, `calibration.fail_to_pass`).
- **V-D17. A rule-wide mutant is one rule** (`synth/bug_mutants.library_rule_mutants`). A spec states a library rule
  once per parameter; the code implements it once. A bug that changes the rule for every parameter that states it is
  one altered rule (as `mutants()` already treats a conflict relation). Added after the first search runs showed that
  a single code edit cannot change a shared rule for one parameter only. These mutants are tried first. PREREGISTER
  T1 is unchanged: the three acceptance conditions are the same.
- **V-D18. Precedence mutants are tried last.** The planner's order is kept except that `flip-precedence` candidates move to the end: click resolves precedence in one function where a one-function patch fails the strict gate. Recorded in `evidence/02/plan.json`.
- **V-D19. Stage 4 (stretch), result: no change task.** `var_change.py` tried the planner's remaining candidates
  (specs not already used by a bugfix task; help rendering and settings mutants, a prompt-default mutant). No single
  edit implements any of them, so there is no reference (`evidence/06-change/build.json`). The gate itself was not
  loosened. Change tasks stay a documented, working flow with no accepted instance.
- **V-D20. Stage 4 new families not run.** `research/chain` does not exist, and the model-led local flow needs the same
  Harbor/Docker slot as the validation queue (one Harbor job at a time) for about 2 hours per accepted task at its
  measured 1 in 15 yield (Step 3b). The queue had the slot until 04:20; a bugfix or zod task was the better use.
- **V-D21. Lean for bugfix tasks.** Certified where the Lean model covers every operation of the spec; otherwise
  recorded as uncertified with the unmodelled feature named (`evidence/04-lean/certify.json`). Not a condition of
  ACCEPTED (PREREGISTER T1).
- **V-D22. Rebuild check: the memory rule once per task.** `var_recheck.py twice` applies the wait once before a
  task's two builds (they are one job), not before each build; 22 waits of 5 minutes would not fit the night. It starts
  no new task after 06:45.
- **V-D23. A home path in three Lean manifests, caught by the scan and fixed.** `var_lean.py` passed an absolute spec
  path, which the manifest recorded. Commit `19a254fe` (local, unpushed) holds the old files; the generator now passes a
  repository-relative path and the three manifests were regenerated. The branch history still contains that commit, so
  anything published must be a tree snapshot (as `public/main` is), not this branch's history.
