# RepoForge — context for Claude Code

RepoForge is Gopi's entry for the **Innodata AI Hackathon, Coding Task Factory track**. It is a reusable pipeline that turns a real repository into validated feature-development tasks packaged in **Harbor v0.25.x** format.
**Deadline: Sun 6 Dec 2026, 11:55 PM IST.** Read `docs/hackathon/requirements.md` and `docs/hackathon/explainer-notes.md` before changing direction.

## Current state
- **M0 done:** `repoforge repo snapshot|inspect` pins and fingerprints a commit (`src/repoforge/repository/`).
- **M1 done:** a sandboxed verifier with gates G0–G6, verdicts, an append-only evidence store and replay (`src/repoforge/{sandbox,runner,verification,evidence}/`). It is pytest-only and was tested with a local image on Linux and, since Step 2, on Windows 11.
- **Step 1 done (merged):** one hand-made Harbor task, `tasks/click-conflicts-with` (v1.1.0). Evidence: `docs/evidence/step1/STEP1_RESULTS.md`.
- **Step 2 done (branch `step2-factory`):** the factory.
  - Contracts in `contracts/click/*` go through `repoforge task build`, then `task validate`, which runs Harbor's oracle, nop, wrong patches and an oracle repeat.
  - `repoforge factory run` does this for a whole directory. Its clean run gave 5/5 ACCEPTED in 34.3 min (packages in `tasks/factory/`).
  - `repoforge variation report` measures how much the tasks differ.
  - Feature tests split into behaviour and guard tests, and bugfix contracts need `repro.py` (ADR-024).
  - Windows hosts are supported (ADR-023).
  - Evidence: `docs/evidence/step2/STEP2_RESULTS.md`.
- **Step 3 (branch `step3-drafting`):** model drafting of contracts, through `repoforge factory generate`.
  - 3 generated tasks were ACCEPTED: 2 drafted by Gemini (run 3) and 1 by claude-cli (run 4).
  - Paid backends are off by default (ADR-027).
- **Step 3b (branch `step3b-local-flow`, not pushed):** `factory generate --flow local`, which runs on Ollama only (ADR-028).
  - The counted run ACCEPTED 1 of 15 attempts (`click-format-help-list`). The target was 4.
  - Evidence: `docs/evidence/step3b/STEP3B_RESULTS.md`.
  - The Ollama server is shared. `OLLAMA_BASE_URL2` with `REPOFORGE_OLLAMA_MODEL2=gemma4:31b` is the failover.
- **Step 3c (branch `step3c-localflow-tuning`, worktree `../repoforge-localflow`, not pushed):** local-flow tuning behind `--tuning none|cases|all`. The default `none` is Step 3b (ADR-029).
  - The changes: structured cases (C3a pattern, C3b JSON values, Python rendered by code), single-case repair, a body-only best-of-6 D, a bounded `keep_alive`, and a thinking cap.
  - On the same 11 cells, `all` accepted 1, the same task as Step 3b, at 529 calls and 163 min against 475 calls and 126 min. Five of the six old C3 fault types went to 0, and E3 stops fell from 8 to 2.
  - D (7 of the 10 ideas that cleared C3) and new C3 kind-coverage stops (9) now limit yield. Repair from the best D sample fixed 0 of 33.
  - Evidence: `docs/evidence/step3c/STEP3C_RESULTS.md`.
- **Next:**
  - if the local flow continues, do Step 3c's next list:
    - fill a missing case kind with C3b-one instead of failing C3b-values;
    - let code drop unused slots;
    - spend D's budget on samples, not repairs;
    - re-measure on a quiet GPU, with the `cases` ablation;
  - otherwise draft with a frontier model;
  - add a second repository (zod) through a new adapter, to show the factory is repo-agnostic;
  - KL-1 Tc2 is still open: judge outside the candidate process.

## Decisions already made
- **Repo:** pallets/click is the primary repo. The factory must stay repo-agnostic: per-repo adapters for build, test and result parsing. Aim to show a second repo (zod) late.
- **Strategy:** forward tasks (new feature / change / bug fix) from structured feature contracts. AI may write tests and reference code, but only verifier evidence decides acceptance. Ablation is only calibration or a fallback.
- **Validation required for every package:** baseline passes, oracle gives reward 1, nop gives reward 0 (feature tests fail, regression passes). Our extra: plausible wrong patches must score 0, plus replay.
- **Variation** is engineered and measured (task type, rules, interactions), not claimed.
- **Known gap KL-1:** code under test can forge test reports in-process. Check whether it can do the same to Harbor's `/logs/verifier/` and document it honestly.

## Rules
- Never claim a test or run passed unless you executed it and saw the result. Never fabricate logs.
- Verify Harbor CLI flags and task.toml keys against the installed version (`--help`, scaffold output). Do not guess.
- Log every manual edit to generated artifacts in `MANUAL_EDITS.md`. The organisers require disclosure.
- No API keys, passwords or credentials in any file.
- Stop and ask before:
  - deleting user data
  - destructive git operations
  - paid API calls
  - external infrastructure changes
  - irreversible actions
- Record architecture changes in `ARCHITECTURE_DECISIONS.md`. Keep `KNOWN_LIMITATIONS.md` honest.
- Keep cloned target repos in `workspace/` (git-ignored), never inside `src/`.
