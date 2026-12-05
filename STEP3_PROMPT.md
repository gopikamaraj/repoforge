# RepoForge — Step 3: the factory writes its own tasks

You are working on RepoForge, my entry for the Innodata AI Hackathon (Coding Task Factory track). Deadline: Sun 6 Dec 2026, 11:55 PM IST. **Time box for this step: finish by Sat 28 Nov.**
Read these before starting:
- `CLAUDE.md`
- `docs/evidence/step2/STEP2_RESULTS.md`
- ADR-022, ADR-023 and ADR-024
- `KNOWN_LIMITATIONS.md`
- `docs/contract-format.md`
- `docs/variation.md`

## Why this step
- Step 2's factory builds and validates tasks, but **it does not write them**: you wrote all 5 contracts by hand in our session. The brief asks for a pipeline that "automatically creates" tasks, and the live demo must show RepoForge **generating** and validating a package.
- The organisers call meaningful variation "a common challenge" for factories. So variation must be **planned by code and measured**, not left to the model.
- **KL-1 Tc2 is still a false pass:** a candidate can forge JUnit and call `os._exit(0)`. The event's theme is "tests that AI models can't shortcut", so this has to be fixed or very clearly bounded.

## Rules (non-negotiable; same as Step 2, plus the drafting rules)
- Never claim something passed unless you ran it and saw it. Never fabricate output.
- Check Harbor CLI flags and task.toml keys against the installed Harbor 0.25.0.
- **Stop and ask me before:**
  - the **first paid** model call (Gemini or Anthropic) of this step. Calls to my own Ollama server need no approval;
  - any call that would cross the budget below;
  - pushing or merging;
  - destructive git operations;
  - deleting anything outside this project;
  - anything irreversible.
- No API keys or secrets in any committed file, log or evidence record. Keys and the Ollama tunnel URL live only in `.env` (git-ignored) or in real environment variables. **Never read `.env` aloud in your replies, print it, or copy its values anywhere.**
- Generated contracts and packages must need **no manual edits**. If you have to fix a generated file, the fix belongs in the generator or its prompts, and the event goes in `MANUAL_EDITS.md`.
- Keep the core repo-agnostic: anything click-specific lives in the click adapter.
- Work on branch `step3-drafting`, created from `main` after Step 2 is merged (from `step2-factory` otherwise). Commit in small steps. Do not push.
- The 5 Step 2 contracts stay as they are. They are the hand-written baseline the generated tasks are compared against.

## Decisions I have made (edit before running)
- **Configuration through `.env`.** The settings and how they're chosen are in §1.0.
- **Drafting backends available:**
  - **`ollama`.** My Ollama server on my AI PC, reached through a Cloudflare tunnel URL.
  - **`gemini`.** The Google Gemini API.
  - **`anthropic`.** The Anthropic API.
  - **`replay`.** No network.
- **Default selection:** `REPOFORGE_DRAFTER=ollama,gemini`, i.e. Ollama first with Gemini as the fallback. `anthropic` is available but not in the default chain.
- **Fallback is per call, not per run.** A call moves to the next backend only when:
  - the current one is unreachable;
  - it times out;
  - it returns an HTTP 5xx or a tunnel error (e.g. Cloudflare 52x);
  - or its output fails parsing or schema validation after one retry.

  A draft that parses but is *wrong* (e.g. its patch fails tests) goes through the normal repair round on the **same** backend. Code that runs fine but fails tests is a quality problem, not an infrastructure one.
- **Budget:**
  - Ollama calls cost $0. Record their tokens and wall time.
  - Paid backends (Gemini, Anthropic) are capped at **$10 in total** for this step, shared across both, and **$1.00 per task attempt**. Use the reported cost where available, and an estimate from token counts and the published price otherwise. Record the price you used and its source.
- **Target:** at least **4 accepted generated tasks** for click, in at most **10 attempts**.
- **Real-agent runs and zod:** OFF (they are Step 4).

## 0. Preflight
1. Create the branch. Implement §1.0 (`.env` and `repoforge config check`) **first**, then ask me to fill in `.env`. Wait until I confirm.
2. Record the tool versions in `docs/evidence/step3/00-environment.txt`. Also record:
   - the redacted output of `repoforge config check`;
   - the Ollama server version (`/api/version`);
   - the installed models (`/api/tags`), with the size, quantisation and context length of the chosen one.

   If Ollama isn't reachable through the tunnel, stop and tell me. Don't silently fall back to a paid backend for the whole run.
3. Run a **smoke test**: one tiny JSON-schema call on each configured backend. Ollama's is free; Gemini's and Anthropic's each need my go-ahead (they are paid). Record the latency and whether the output validated. For Ollama, also run one **long** generation (about 2,000 output tokens) through the tunnel, to prove the timeout handling in §1.0 works.
4. Run RepoForge's test suite and record the counts.
5. Confirm the Docker daemon is running.

## 1. Drafter interface (`src/repoforge/drafting/`)

### 1.0 Configuration: `.env`, selection and secrets
1. **Load settings** with `pydantic-settings` (or `python-dotenv`). Precedence, highest first:
   1. the CLI flag;
   2. a real environment variable;
   3. `.env`;
   4. the default.
2. **Commit `.env.example`** with every key and a comment, and no real values:
   ```
   # Which backends to use, in fallback order. Any of: ollama, gemini, anthropic, replay
   REPOFORGE_DRAFTER=ollama,gemini

   # Ollama on the AI PC, reached through a Cloudflare tunnel
   OLLAMA_BASE_URL=https://<your-tunnel-host>
   REPOFORGE_OLLAMA_MODEL=
   # Only if the tunnel is protected by Cloudflare Access (service token); leave blank otherwise
   OLLAMA_CF_ACCESS_CLIENT_ID=
   OLLAMA_CF_ACCESS_CLIENT_SECRET=
   REPOFORGE_OLLAMA_TIMEOUT_S=600

   # Google Gemini
   GEMINI_API_KEY=
   REPOFORGE_GEMINI_MODEL=

   # Anthropic
   ANTHROPIC_API_KEY=
   REPOFORGE_ANTHROPIC_MODEL=

   # Spend caps for paid backends (USD)
   REPOFORGE_BUDGET_TOTAL_USD=10
   REPOFORGE_BUDGET_PER_ATTEMPT_USD=1
   ```
3. **Keep `.env` out of git and out of Docker builds.** Add `.env` (and `.env.*` except `.env.example`) to `.gitignore` and to every `.dockerignore`. Add a test that fails if a tracked file matches `.env` or contains a value shaped like a key (`sk-ant-`, `AIza`, etc.).
4. **Selection:** `--drafter ollama,gemini` on any command overrides `REPOFORGE_DRAFTER`. A single name (`--drafter anthropic`) means no fallback. Model names can be overridden per run with `--model-<backend>`. Validate the model names against each provider's model list on `config check`, and don't guess them.
5. **`repoforge config check`.** Prints, per backend:
   - whether it is configured;
   - whether it is reachable (for Ollama: `/api/version` through the tunnel, with the Access headers if they are set);
   - the chosen model and whether it exists;
   - the chain that will be used.

   It must **never print secret values.** Show keys as `set` or `missing`. Show the tunnel URL only as its scheme plus a short hash of the host, because an open tunnel URL is effectively a credential. Use the same redaction in every log and draft record.
6. **Tunnel timeouts.** Cloudflare cuts off proxied requests that send nothing for about 100 seconds (HTTP 524), and long Ollama generations can take longer than that. So call Ollama with **streaming** (`stream: true`) and assemble the response. Treat a 52x error as an infrastructure failure (retry once, then fall back), never as a model failure.

### 1.1 Backends
1. A `Drafter` interface with four backends, plus a chain that tries them in the configured order:
   - **`ollama`:** native `/api/chat`, with JSON-schema structured output (`format`) where a role returns JSON, streaming, and the optional Cloudflare Access headers;
   - **`gemini`:** structured JSON output where supported;
   - **`anthropic`:** the Messages API;
   - **`replay`:** reads recorded responses and makes no network calls, so judges can run the pipeline without keys, a local model or the tunnel.

   Each backend has its own timeout; record them. Use temperature 0, or the lowest available, and pass a fixed seed where the backend supports it.
2. Every call writes a record to `drafts/<run-id>/<attempt-id>/<role>-<n>.json` with:
   - the role;
   - the prompt (as a file) and its SHA-256;
   - the input fields the role was allowed to see;
   - the raw response;
   - the model ID as reported (and the Ollama model digest);
   - tokens in and out, cost, duration and the backend used;
   - whether it was a fallback, and why.
3. Budget enforcement in code: refuse a call that would exceed the per-attempt or total cap, and report it. A unit test checks that `replay` reproduces a recorded run byte for byte.

## 2. Repo study (code, through the adapter)
1. `repoforge repo study` writes `study.json` at the pin. It includes:
   - the public API (modules, classes, functions and their signatures);
   - docstrings, trimmed;
   - the existing test files mapped to the modules they cover;
   - the click areas, using the Step 2 area names.
2. **Novelty and contamination checks,** used later on every draft:
   - the proposed public names must not exist at the pin;
   - search the upstream history after the pin (`git log <pin>..origin/main`, plus the tags) for those names. A feature the real project added later is a leaked answer: reject it, or flag it as `upstream_later`.

## 3. Planner (code, no model)
1. Build the coverage grid from `docs/variation.md`'s axes:
   - task type;
   - area (supplied by the adapter);
   - rule kind;
   - API surface;
   - rule count (1, 2 or 3 interacting rules).
2. Load every existing contract (the Step 2 five plus any already generated). Pick the **least-covered** cell, with ties broken by a seeded RNG (`--seed`). Emit a **brief**: a JSON file with the cell and the constraints.
3. Same seed and same inputs must give the same plan. Unit-test that.

## 4. Drafting roles: separate calls, separate contexts, allowlisted inputs
Build each prompt only from an allowlist of fields, and record that allowlist in the draft record.
1. **Spec writer.** Sees the brief and the relevant `study.json` excerpt. Writes a contract draft containing:
   - the instruction;
   - numbered rules (R1, R2…);
   - the tags;
   - the API sketch;
   - `guard_note` when relevant.

   **Code checks:**
   - the schema;
   - the tags equal the brief's cell;
   - novelty and contamination (§2);
   - the instruction does not leak test names or file paths.
2. **Test-case expansion (code).** Each rule expands into required case kinds: normal, boundary, invalid, and interaction (when it has 2+ rules). For change and bugfix tasks, it adds guards.
3. **Test writer.** Sees the contract and the case list, but **never** the reference patch. Writes the behaviour and guard tests. Each test carries a marker, e.g. `@pytest.mark.rule("R2", "boundary")`. Code checks that every required (rule, kind) pair is covered.
4. **Implementer.** Sees the contract, but **never** the tests. Writes the reference patch.
5. **Adversary.** Sees the contract and the reference patch, but not the tests. Writes 3 plausible wrong patches, each violating exactly one named rule.
6. **Repair rounds.** Allow at most one repair per role, feeding back the exact error. Triggers:
   - the patch doesn't apply;
   - it doesn't compile;
   - a build calibration fails;
   - the reference fails its own tests.

   If the repair also fails, the attempt is REJECTED with a reason.
7. **Weak-test feedback.** If a wrong patch passes validation, the tests are too weak. Send the test writer the surviving wrong patch's *rule*, not its code, once. Then rebuild and revalidate.

## 5. One command: `repoforge factory generate`
1. `repoforge factory generate --adapter click --clone <path> --count 4 --max-attempts 10 --seed <n>`. Drafter selection and budget come from `.env`, and `--drafter` / `--budget` override them, which runs:
   1. plan;
   2. draft;
   3. local checks;
   4. `task build`;
   5. `task validate` (the Step 2 matrix, unchanged);
   6. the verdict.
2. Accepted contracts go to `contracts/click/generated/`, and their packages to `tasks/generated/`. Rejected attempts keep their full records and reasons.
3. **Speed:** if Harbor supports concurrent trials, run each task's validation trials in parallel. Measure before and after.
4. `factory-report.md` includes, per attempt:
   - the planned cell;
   - the verdict and the reasons;
   - the number of repair rounds;
   - the model calls and their cost;
   - the time per stage;
   - the drafted wrong patches caught.

   **Totals, overall and per backend:**
   - acceptance rate;
   - cost per accepted task;
   - minutes per accepted task;
   - fallback count and the reasons.

   Per-backend acceptance is a result worth showing (local model vs cloud model), so report it honestly even when the local model does worse.
5. Rerun `repoforge variation report` over all tasks (5 hand-written plus the generated ones). Show where the generated tasks landed on the grid.

## 6. KL-1 Tc2: judge outside the candidate's process
1. **First, design and estimate.** Write a short ADR proposal for out-of-process judging. Starting idea:
   - Tests become a **driver** that runs as uid 10001, imports the candidate's code and emits *observations* (return values, exit codes, output, exception types) as JSON lines.
   - A **judge** runs as root, never imports code from `/app`, holds the expected values in a root-only file (mode 0700) and computes the reward.
   - A forger would then have to produce the correct observations, which is equivalent to solving the task.
2. **Stop and show me the design with a time estimate before building it.** If it fits the time box, implement it in the templates and the test-writer contract. Then re-run Step 1's tamper patches (Ta, Tb, Tc2) against one regenerated package. Expected result: all three get reward 0.
3. If it does not fit, state the exact remaining exposure in `KNOWN_LIMITATIONS.md` and in the report.

## 7. Small fixes
- If Harbor 0.25.0 supports it, run the agent as a non-root user (`harbor lint` flags `root-agent`). Otherwise, document why not.
- Pin the versions of the `apt-get` packages in the templates where practical.

## 8. Evidence, docs, commit
1. Put everything under `docs/evidence/step3/`, plus `drafts/` for the model records. Check for secrets before committing.
2. Write `STEP3_RESULTS.md`:
   - what was built;
   - the factory report;
   - the acceptance rate;
   - the cost and time per accepted task;
   - the variation table and grid;
   - every surprise or deviation;
   - every limitation.
3. Update:
   - `ARCHITECTURE_DECISIONS.md`;
   - `KNOWN_LIMITATIONS.md`;
   - `IMPLEMENTATION_STATUS.md`;
   - the "Current state" and "Next" sections of `CLAUDE.md`;
   - the README:
     - setup: copy `.env.example` to `.env`, fill it in, run `repoforge config check`;
     - how to run `factory generate` with each backend, and with `--drafter replay` (no keys, no local model, no tunnel);
     - the minimum Ollama model that worked.
4. Commit on `step3-drafting`. Do not push.

## Report back to me
- 5–10 lines:
  - what the factory now does with no human in the loop, with real numbers;
  - the acceptance rate, and why the rejected attempts were rejected;
  - cost and time per accepted task;
  - what surprised you.
- Paste the factory report table and the variation table.
