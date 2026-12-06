# RepoForge: a coding-task factory with evidence

RepoForge turns a pinned repository (pallets/click 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) into **validated feature-development tasks in Harbor v0.25 format**.

**Submission: 18 counted tasks on pallets/click** (16 new features, 2 behaviour changes; no bug-fix task) and 3 reference examples. Every package was run through the participant guide's two official commands and ACCEPTED:
- `harbor run ... -a nop`: **reward 0.0** (the feature tests fail, every regression test passes);
- `harbor run ... -a oracle`: **reward 1.0**;
- every wrong solution scores **below 1.0**, and the reward is the guide's rule 6: 0.0 if any pass-to-pass test fails, otherwise the share of fail-to-pass tests that pass (`tests/fail_to_pass.json`, `tests/pass_to_pass.json`).

The baseline, the pin with no patch, passes click's own 2,434 tests during the build. Task materials are under BSD-3-Clause (`task.toml`: `license`, `base_commit`).

| | |
|---|---|
| The tasks | `tasks/` (index: `tasks/SUBMISSION_SET.md`, `tasks/MANIFEST.json`) |
| Validation (official nop and oracle output per task) | `evidence/validation/<task>/official/`, summary `evidence/VALIDATION_SUMMARY.md` |
| Technical explanation (the five headings the guide asks for) | `docs/TECHNICAL_EXPLANATION.md` |
| How it works | `docs/ARCHITECTURE.md` |
| Results, per track | `docs/RESULTS.md`, `PITCH_NUMBERS.md` |
| Reused components, AI use, manual edits | `DISCLOSURE.md` |
| Measured limits | `LIMITATIONS.md` (full list: `KNOWN_LIMITATIONS.md`) |

## Judge quickstart

What to run and how long it takes. **Times were measured on one Windows 11 laptop (about 16 GB RAM, Docker Desktop) on 6 Dec 2026; yours will differ.** Nothing here needs a model or a key except where it says so. Every Docker job waits until **2 GB of RAM is free** (`REPOFORGE_MIN_FREE_GB=1.5` lowers it, a higher number raises it).

| What | Command | Time (measured here) |
|---|---|---|
| One official Harbor run (nop or oracle) on one task | `harbor run -p tasks/research-ir/click-max-uses -a oracle -k 1 -o out/oracle --no-delete -y` | **about 80 s**; the first run is slower (97 s, it builds the image); with Harbor's default of deleting the environment, every run took 96 to 98 s |
| Rows 1 to 7 of the table below (nop, oracle, a wrong solution, Lean, rebuild) | see the table | about 7.5 minutes together (recorded earlier, **not re-measured** for v1.8.5) |
| Rebuild one package from its contract, no model | row 7 below | **40 s** (byte-identical) |
| Full Harbor validation of one task (oracle, nop, wrong solutions, oracle repeat) | `repoforge task validate ...` or `factory run --validate full` | the whole run of one task: build plus 7 Harbor runs, **11.6 minutes**; the v1.6 validation of all 21 packages, one at a time with waits, took about 7 hours (`docs/release/V16_PROGRESS.md`) |
| A new task from the factory, no model, full validation | `repoforge factory run --repo click --no-model --ideas 1 --run-id <id>` | **698 s (11.6 min)** |
| The same with the quick validation | `repoforge factory run --repo click --no-model --ideas 1 --validate quick --run-id <id>` | **510 s (8.5 min)**, including two waits for free RAM of about a minute each |


**Before the two `factory run` rows:** they also need Lean 4 via elan and two click clones in `workspace/` (git-ignored). Create them once:

```bash
git clone -c core.autocrlf=false https://github.com/pallets/click workspace/click-pin
git -C workspace/click-pin checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1     # tag 8.5.1
git clone -c core.autocrlf=false https://github.com/pallets/click workspace/click-full
```

**Quick validation** (`--validate quick`, opt-in; the default is `full`). The spec's own tests and each wrong solution run with local pytest on the pinned click checkout (2 to 3 s a run instead of a Docker run), then Harbor runs **one nop and one oracle run** on the final package. The wrong solutions are not run by Harbor and there is no oracle repeat, so the verdict is `QUICK_OK`, never `ACCEPTED`, and the run report, the build record, the validation summary and the task's `provenance.json` all say `quick`. Use it to iterate; use `full` for a result you rely on.

**Harbor environment reuse.** Harbor deletes a run's environment when the run ends, so the next run builds it again. RepoForge now passes `--no-delete`, which keeps the cached layers: in the measurement above, the second and third oracle runs on the same package took 81 s and 77 s against 96 to 98 s. No package file changes. It leaves cached images behind (`docker system df` shows them); set `REPOFORGE_HARBOR_DELETE=1` to restore Harbor's default.

**Using a cloud model to choose (optional).** Put a key in the environment or in your settings file (never commit it): `ANTHROPIC_API_KEY` (model `REPOFORGE_ANTHROPIC_MODEL`, default `claude-haiku-5-5`) or `GEMINI_API_KEY` (model `REPOFORGE_GEMINI_MODEL`, default `gemini-3.8-flash`). Then:

```bash
repoforge factory run --repo click --chooser cloud --provider anthropic --ideas 1 --run-id demo   # or --provider gemini
repoforge factory run --repo click --chooser auto --ideas 1 --run-id demo2   # local model, then a cloud key if present, then code
```

The model picks ids from lists code made; code checks everything else. Every call (provider, model, prompt hash, answer) is in the run's decision log. **Replay needs no model and no key:** `repoforge factory run --replay <run-id>` rebuilds the run from its logs. `--no-model` never calls a cloud service.

## Verify our claims in 10 minutes

After **Install** below (once: a virtual environment, `pip install`, a click clone). **No claim needs a model or an API key.** The network is needed only for setup and for Docker's first image build. Run from the repository root in Git Bash or a Linux shell. Rows 1-7 take about 7.5 minutes together; row 8 is optional: it takes over 25 minutes, and its Docker runs start only with 3 GB of RAM free (until then it waits, checking every 5 minutes). Times were measured on a fresh clone on the release host (Windows 11, Docker Desktop, base images already pulled).

| # | Claim | Command or file | Expected | Measured |
|---|---|---|---|---|
| 1 | A task is the official Harbor format, one folder | `ls tasks/research-ir/click-max-uses` | `instruction.md`, `solution/`, `tests/`, `environment/`, `task.toml` | instant |
| 2 | No patch scores 0.0 | `harbor run -p tasks/research-ir/click-max-uses -a nop -k 1 -o out/nop --no-delete -y` | reward **0.0** | 90 s |
| 3 | The reference solution scores 1.0 | `harbor run -p tasks/research-ir/click-max-uses -a oracle -k 1 -o out/oracle --no-delete -y` | reward **1.0** | 85 s |
| 4 | A plausible wrong solution scores below 1.0 | `mkdir -p out/wrong && cp -r tasks/research-ir/click-max-uses out/wrong/ && cp contracts/research-ir/max-uses/wrong/m2-shift-boundary-tag-uses.diff out/wrong/click-max-uses/solution/patch.diff && harbor run -p out/wrong/click-max-uses -a oracle -k 1 -o out/wrong-run --no-delete -y` | reward **0.76** (off by one in `max_uses`) | 82 s |
| 5 | A shipped test asserts what the spec interpreter computes | `python scripts/release/show_case.py click-max-uses c001` | the case, the interpreter's answer, the test's source, `YES` | 1 s |
| 6 | Lean kernel-checks the committed certificates (needs elan) | `cd lean && lake build && cd ..` | `Build completed successfully` | 145 s |
| 7 | The package rebuilds byte for byte from its contract | `repoforge task build contracts/research-ir/max-uses --out out/rebuild --clone workspace/click && diff -r -x repoforge-build.json out/rebuild/click-max-uses tasks/research-ir/click-max-uses && echo identical` | `identical` (`repoforge-build.json` holds timings) | 47 s |
| 8 | A fresh task can be generated and validated (needs elan and the `click-pin` clone, see **Fresh sealed instances**) | `repoforge instance new --task max-uses --seed 303` | `"accepted": true` | not finished here: 15 min to generate, Lean-check and rebuild; then nop 0.0, oracle 1.0 and 2 of 4 wrong solutions below 1.0, before it waited over an hour for free memory and was stopped |

Where the rest is: variation in `docs/variation/VARIATION_CARDS.md` and `tasks/SUBMISSION_SET.md`; agent results in `docs/research/agents/AGENT_EVAL_RESULTS.md` and `docs/research/agents/round2/ROUND2_RESULTS.md`; limitations in `LIMITATIONS.md`.

## Where the tasks are

Each task is one folder, `tasks/<set>/click-<id>/`, with the five parts: `instruction.md`, `solution/`, `tests/`, `environment/`, `task.toml`.

| Set | Packages | Counted | What |
|---|---|---|---|
| `tasks/research-ir/` | 11 | 11 | compiled from IR specs that the pipeline did not generate: authored by Claude Code (declared) |
| `tasks/specgen/` | 3 | 3 | specs enumerated by code; a local model picked ids from code-made lists |
| `tasks/generated/` | 4 | 4 | model-led: a model drafted the contract, tests included; accepted only by Harbor and the wrong solutions |
| `tasks/factory/` | 3 | 0 | reference examples authored by Claude Code at Step 2 |

Only the spec-based tasks (`research-ir`, `specgen`) have expected answers from the spec interpreter and Lean certificates. `tasks/SUBMISSION_SET.md` says "hand-written" or "hand-specced" for the specs authored by Claude Code; it is inside `tasks/`, which this release leaves byte-identical to v1.7.2.

## The factory from a repo

**Models propose; code decides**, applied to the first step too: deciding what to build.

1. **Repo model** (code): surfaces from the syntax tree, the behaviour already built, the capability map with peer evidence, the coverage grid and the operation catalogue.
2. **Proposal** (model, from lists): which gap, which surface, which rules, which slot values. Code assembles the specification; the model never writes one.
3. **Verification** (code): interpreter, grounding, novelty against the pin, duplicate gate, Lean.
4. **Portfolio** (code): which verified intents to build, for variation.
5. **Code** (bindings first, a model only where no binding fits; tests decide).
6. **Build and validation**: two byte-identical builds and Harbor's oracle, nop and wrong solutions.

```bash
repoforge factory run --repo click --ideas 30 --run-id <id>   # needs the local model (gemma4:31b), Docker, click clones in workspace/click-pin and workspace/click-full
repoforge factory run --replay eval-intent                    # no model: rebuilds the committed run (needs Docker; over an hour)
```

**Choosers (`--chooser auto|model|heuristic|cloud`, `--no-model`).** These run a quality-gated profile: a chooser picks only the world-engine gap, the attach point and 1 to 3 rules from code-made lists, and code produces everything else, with no model in the code step. `auto` tries the local model, then a cloud provider if a key is present, then a deterministic ranking. `--chooser cloud --provider anthropic|gemini` uses one provider (without `--provider`, the first keyed: Anthropic, then Gemini). Keys: `ANTHROPIC_API_KEY` (model `REPOFORGE_ANTHROPIC_MODEL`, default `claude-haiku-5-5`) and `GEMINI_API_KEY` (model `REPOFORGE_GEMINI_MODEL`, default `gemini-3.8-flash`), in the settings file or the environment. The cloud chooser has the local one's contract: ids from code-made lists only, temperature 0, a JSON schema, an answer outside it rejected and logged; every call (provider, model, prompt hash, answer, tokens) goes into the run's decision log, and `--replay` answers from that log with no key. Tested with mocked HTTP for both providers; **not run live** (no key was available). No release package was built with a cloud model. `--no-model` is the deterministic chooser alone and makes no model call. Code refuses a candidate unless: the rules answer the cited gap; the instruction comes only from the IR spec, with a rule line for each rule; the names are derived from the rules; every wrong solution fails at least 3 feature tests; it is distinct from the counted tasks; Lean certifies it; and its code uses no network, subprocess or `eval`. `--through portfolio` stops before Docker.

```bash
repoforge factory run --repo click --chooser auto --ideas 15 --run-id <id>               # local model, Docker, click clones, elan
repoforge factory run --repo click --no-model --ideas 10 --run-id <id> --through portfolio  # no model, no Docker
```

**Set B, shown and not counted (`examples/factory-set/`).** 13 Harbor-accepted tasks with no hand-written spec, 7 with no model; one shape: new parameter types from 5 rules; shown, not counted. ("No model" means the deterministic chooser made that task's choices; the other 6 were chosen by `gemma4:31b`. The generator and its text templates were written in Claude Code sessions.) A separate run with no model passed 13 candidates through every gate before Docker, with the same 13 rule sets; none of those was built. Report: `docs/research/factory-set/FACTORY_SET_REPORT.md`.

**Wrong-solution strength.** In a new run, a wrong solution that fails fewer than 3 feature tests is flagged and code derives extra boundary cases for it, judged by the interpreter, then runs everything again; the result is recorded as `strength` in the run. Shipped packages are only measured (`evidence/VALIDATION_SUMMARY.md`).

On click, 30 ideas led to **5 Harbor-accepted research packages**; the no-model enumerator and free-form specifications led to none. All five are single-rule new parameter types, their names often do not match what they do, and **none is counted** (`examples/factory-run/`). Results and limits: `docs/research/intent/INTENT_RESULTS.md`.

## Using a local model

**Model use and cost.** Rebuilding and validating the release makes no model calls and costs nothing. The pipeline's own models are local (gemma4 through Ollama). During development, Gemini's paid API (`gemini-3.8-flash`) drafted two model-led tasks (`format-test-result`, `missing-prerequisite-error`) and the `claude-cli` backend one (`pass-meta-key-factory`); agent evaluation used local models only. Details: `DISCLOSURE.md`.

Only generating new tasks needs a model. Every model path reads one settings file: `--env-file`, else the file named by `REPOFORGE_ENV_FILE`, else `.env` in the repository root (template `.env.example`; never commit it). Set `OLLAMA_BASE_URL` and `REPOFORGE_OLLAMA_MODEL`; `repoforge config check` shows what is set without printing secrets.

- **Endpoint missing or unreachable:** the command stops with `MODEL_ENDPOINT_UNAVAILABLE` and exit code 6. Nothing counts it as a rejected idea or an empty result.
- **Replay without a model:** `repoforge factory generate --replay-from drafts/<run-id> ...`, `repoforge specgen replay <session id>`, `repoforge factory run --replay <run-id>`, and `--mode replay` for the world engine. None contacts an endpoint.
- **Writes:** model runs write to `runs/` and `drafts/` (git-ignored), never into committed files.

## Prerequisites

| Need | Version used | For |
|---|---|---|
| Python | 3.12 (3.12.7 tested) | the factory |
| git | any recent (2.46 tested) | pinning and diffs |
| Docker | Docker Desktop or Engine, running (28.5.1 tested) | building and judging every task |
| Harbor | **0.25.0**: `uv tool install harbor==0.25.0` (or `pipx install harbor==0.25.0`) | the task format and `harbor run` |
| *optional:* uv | 0.13 | faster installs |
| *optional:* Ollama with `gemma4:26b` (`factory run --repo` uses `gemma4:31b`) | | only to **generate** new tasks with a model; never needed to build or validate |
| *optional:* Lean 4 via elan (`leanprover/lean4:v4.36.0`) | | only for `repoforge lean ...` certificates |
| *optional:* Node 20+ | | only for the dev design tool in `tools/stitch/` (not shipped, not used at runtime) |

Tested on Windows 11 with Docker Desktop. Linux works the same way; on Windows, use Git Bash or PowerShell.

## Install

On Windows, some evidence paths are long (up to 187 characters inside the repository), so let git create long paths. `core.longpaths` is harmless elsewhere:

```bash
git -c core.longpaths=true clone <this repository> repoforge && cd repoforge
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1   Git Bash: source .venv/Scripts/activate
pip install --require-hashes -r requirements.lock        # exact, hashed versions (runtime, tests, build)
pip install --no-deps --no-build-isolation -e .          # RepoForge itself
repoforge --help
harbor --version                     # 0.25.0
docker info                          # the daemon must be running
```

The target repository goes in `workspace/`, which git ignores. Clone it with line-ending conversion off, so patches apply byte for byte on Windows too. The `-c` goes after `clone`, which stores the setting in the new clone (`git -c ... clone` does not); a checkout with CRLF line endings is refused (`CHECKOUT_HAS_CRLF`).

```bash
git clone -c core.autocrlf=false https://github.com/pallets/click workspace/click
git -C workspace/click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1     # tag 8.5.1
```

## 5-minute check: the guide's two commands on one task

Every package under `tasks/` is a plain Harbor task. These are the official commands, exactly as the guide gives them, on `max-uses`:

```bash
harbor run -p tasks/research-ir/click-max-uses -a nop    -k 1 -o out/nop    --no-delete -y   # reward 0.0
harbor run -p tasks/research-ir/click-max-uses -a oracle -k 1 -o out/oracle --no-delete -y   # reward 1.0
```

Expected, and measured on the release host (`evidence/validation/max-uses/official/`):

| Agent | Reward | Feature (fail-to-pass) tests | Regression tests | Time |
|---|---|---|---|---|
| nop | **0.0** | 0 of 55 pass | 2,434 pass | 126 s |
| oracle | **1.0** | 55 of 55 pass | 2,434 pass | 117 s |

Across the 18 counted tasks the two runs took 98 s (nop) and 104 s (oracle) on average, about 3.5 minutes together. Docker's cache already held click's image; on a fresh Docker host the first run also pulls `python:3.12-slim` and builds the image, which adds a few minutes. The reward is written to `out/<job>/<trial>/verifier/reward.txt`, with the counts in `verifier/reward.json`.

Development was done on Windows 11 with Docker Desktop; all task execution happens in Linux containers.

## Quickstart: build and validate one task from its contract (no model, no Lean)

`max-uses` is a spec-compiled task. Its spec was written by a Claude Code session; everything after the spec (the tests, reference patch, wrong patches and instruction) was produced by code.

```bash
repoforge task build contracts/research-ir/max-uses --out out --clone workspace/click
repoforge task validate out/click-max-uses --evidence-dir out/validation
```

Expected output:
- `task build` prints the package path and its calibration: baseline 2,434 passed, and the reference passes every feature test.
- `task validate` prints a table with one row per run (oracle 1, nop 0, 4 wrong patches 0, oracle repeat 1) and ends with **`ACCEPTED`** (exit code 0).
- The evidence is in `out/validation/click-max-uses/<id>/`: `summary.md`, `validation.json`, and one archive per Harbor run.

Measured on the clean-machine test of v1.5 (a fresh clone, virtual environment and install, following this README; logs `docs/release/evidence/clean-machine-run*.txt`; its wrong-patch count and rewards predate the v1.6 reward formula):

| Step | Time |
|---|---|
| clone, venv, `pip install -e ".[dev]"` | 26 s + 25 s + 108 s |
| `repoforge task build` (renders the package, builds the image, calibrates the baseline and the reference) | 109 s |
| `repoforge task validate` (7 Harbor runs: oracle, nop, 4 wrong patches, oracle repeat) | 894 s (about 2 min per run) |
| **Quickstart total** | **1004 s (17 min)**, verdict ACCEPTED |

That test ran on the same Docker host as the release, so base images and layers were cached. On a fresh host, add the image pulls and the first image build.

## Full commands

```bash
# Build a package from a contract (render + Docker calibration), then judge it in Harbor
repoforge task build <contract dir> --out <dir> --clone workspace/click
repoforge task validate <package dir> --evidence-dir <dir>          # exit 0 only if ACCEPTED

# Every contract in a folder, one report
repoforge factory run --contracts contracts/click --out tasks/factory --clone workspace/click \
    --evidence-dir <dir> --report <file.md>

# Generate new tasks from specs the pipeline writes (code enumerates; --ranker model: a local model picks ids; needs Ollama)
repoforge factory generate --repo click --count 3 --seed 20261201 --ranker model --cells spread
repoforge factory generate --repo click --count 3 --seed 20261201 --ranker heuristic   # no model at all
repoforge specgen replay <session id>                    # rebuild a generated spec from its decision log, no model
# At this release every shape on click is already covered or filtered out, so the two commands above end with
# "No new candidates" and exit 5 after the filtering (about 10 minutes). No model is called, with either ranker.

# LLM-first flow (drafted contracts): local models only, or one call per role (paid backends are off by default)
repoforge factory generate --flow local --adapter click --clone workspace/click --count 2 --max-attempts 6
repoforge factory generate --replay-from drafts/<run-id> --adapter click --clone workspace/click   # replay: no model, no endpoint needed
#   (add --flow local and the run's own options for a local-flow run)

# Runs that ask a model never write to committed files: call records go to drafts/ and logs, reports, decision logs
# and any evidence or contract they produce go to runs/ (both git-ignored; --report, --progress, --evidence-dir move them)

# Rebuild a spec-compiled contract from its IR spec (reference, tests, mutants, instruction, contract)
python scripts/research/pipeline.py specs/click/new/max-uses.ir.yaml

# Lean certificates for a task's committed tests and wrong patches (needs elan; core Lean only;
# certify runs `lake build` itself, and the first build compiles the IR library, a few minutes)
repoforge lean certify max-uses
repoforge lean summary

# Sessions: every run is captured; inspect, verify and re-run steps
repoforge sessions list
repoforge sessions verify <session id> --no-rerun

# UI: Code Factory, Research, the trace views and the step debugger (127.0.0.1 only)
repoforge ui --port 8765
repoforge ui export --out docs/site      # static snapshot after a secret scan; open docs/site/index.html

# World context engine (research): domains, applications, capabilities, fitting a target, ranked gaps.
# --mode live uses the local model (and the network for Stage 2); --mode replay uses the decision log only.
repoforge world inventory --mode replay                  # live runs also fetch docs into world/cache/ (git-ignored)
repoforge world fit --repo workspace/click-full --pin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --name click --mode replay
repoforge world gaps --target zod --mode replay          # ranked gaps and scenarios, no model, no network

# Tier promotion (research): one screen of gates, and Gate A re-run from committed files (no model, no network)
repoforge promote status                                 # exit 0; shows Gate A: FAIL for g:text-layout:call
repoforge promote calibrate --group g:text-layout:call   # exit 1 while the verdict is FAIL; --json for details
```

**Portability demonstration on zod (not part of the submission).** Contracts under `contracts/zod/` go through the same two commands; the resulting packages are in `examples/portability/zod/`. They need Docker (a pinned Node image), a zod clone at v4.6.7 in `workspace/zod-full` (git-ignored), and no model:

```bash
git clone -c core.autocrlf=false --branch v4.6.7 https://github.com/colinhacks/zod workspace/zod-full
repoforge task build contracts/zod/key-value --out out/zod
repoforge task validate out/zod/zod-key-value --evidence-dir <dir>   # exit 0 only if ACCEPTED
```

`contracts/zod/key-value` and `contracts/zod/trim-value-min-size-value-regex` carry the same `spec.ir.yaml` as click tasks. A bug-fix flow exists (`contracts/click/bugfix/`) but is out of Track 1 scope; no bug-fix task is submitted. `repoforge variation cards` writes the variation cards and grid (`docs/variation/VARIATION_CARDS.md`). Details: `docs/research/variety/VARIETY_RESULTS.md`.
| Command | Typical time on the test host | Needs |
|---|---|---|
| `task build` | 1–3 min (first build of click's image: longer) | Docker |
| `task validate` | 7–12 min (5–7 Harbor runs) | Docker, Harbor |
| `pipeline.py <spec>` | 5–30 min (reference search, Docker sanity, one Docker run per spec mutant) | Docker |
| `lean certify` | under 1 min per task after `lake build` | elan |
| `factory generate --repo click` | about 15 min per attempt, about 9 of them in Harbor | Docker, Harbor, Ollama (unless `--ranker heuristic`) |
| `world inventory --mode replay`, `world gaps --target zod --mode replay` | about 3 s each (gaps: 2.6 s for zod, 3.6 s for the blind repository) | nothing |
| `world fit … --mode replay` (click) | about 17 s | a click clone |
| `world … --mode live` | hours (536 model calls in the research run) | Ollama, network for Stage 2 |
| `promote status` | about 3 s | nothing |
| `task validate` on a zod task | 32-40 min (measured, variety run; memory-bound) | Docker, Harbor, a zod clone at v4.6.7 |
| `promote calibrate --group g:text-layout:call` | about 2 s | nothing |

The `world` and `promote` times were measured on the merged tree (`docs/release/evidence/final/05-world-replay.txt`, `04-promote-calibrate.txt`). Click's own gap stage no longer replays from its log after the release changed click's contracts (`LIMITATIONS.md`).

## Fresh sealed instances

A model may have seen a published task. An instance is a new copy of a spec-compiled task with the same rule graph and with names, limits and messages re-chosen from a seed. It is compiled by the same pipeline (search only, **no model**), certified by Lean, built twice and run through the official `harbor run` commands. **Instances are not tasks and are never counted**: they live in `examples/instances/`, not in `tasks/` or `tasks/MANIFEST.json`.

One command (needs Docker, Harbor and Lean):

```bash
repoforge instance new --task max-uses --seed 303
```

It also needs a second checkout of click at the pin, once:

```bash
git clone -c core.autocrlf=false https://github.com/pallets/click workspace/click-pin
git -C workspace/click-pin checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
```

Without Docker or Lean, `--spec-only` prints the new spec and its checks. `repoforge instance list` shows the four committed instances (parents `max-uses` and `envvar-first`; all four: nop 0.0, oracle 1.0, every wrong solution below 1.0). Limits: `envvar-first` instances change option names only, and no agent has been run on any instance.

Two related commands: `repoforge export pairs --out dist/pairs/` (chosen/rejected patch pairs) and `repoforge score --task <id> --patch <file>` (a per-rule score card). Results: `docs/research/extras/EXTRAS_RESULTS.md`.

## See a task run

The local UI shows any of the 21 packages, runs Harbor on it live (or replays the saved run), and walks the spec interpreter through any case. It binds to 127.0.0.1 only and makes no model or web call.

```
repoforge ui --port 8791          # then open http://127.0.0.1:8791/
```

| Route | What it shows |
|---|---|
| `#/factory/package?id=click-<task>` | five tabs: instruction.md, solution/, tests/, environment/, task.toml; and "Run this package" |
| (same page) `kind=nop`, `oracle` or a wrong solution | live run: phases (building, starting, agent, tests, reward), log, Cancel; or replay of the saved evidence; the reward panel recomputes Harbor's reward (rule 6) and compares it with the recorded one |
| `#/factory/interp?id=click-<task>` | spec interpreter, node by node, for the 14 spec-based tasks: pick a derived case or type an input; the feature test, nop and oracle results, Lean certificate, and which wrong solutions it catches |

Spec interpreter: computes every feature test's expected outcome from the spec; named oracle in code. In Harbor, oracle means the run that applies solution/.

A live run needs Docker and runs one Harbor job at a time (a lock file and `docker ps` give a "busy" notice). "Oracle" always means Harbor's `-a oracle` run; RepoForge's own interpreter is the "spec interpreter". Typed input goes only to the spec interpreter (at most 300 characters per field; read as data, never executed).

![Live oracle run, reward panel](docs/ui/live/live-oracle-final-reward.png)
![Replay of a nop run](docs/ui/shots/replay-nop.png)
![Spec interpreter, node by node](docs/ui/shots/interp-case.png)

Details: `docs/ui/RUNNER_RESULTS.md`.

## Troubleshooting

- **`docker` errors or `UNVERIFIED`.** Start Docker and retry. RepoForge never scores an infrastructure failure: it reports UNVERIFIED, and validation retries on its own.
- **A patch does not apply on Windows, or `CHECKOUT_HAS_CRLF`.** The target clone was made with `core.autocrlf=true`. Delete it and re-clone with `git clone -c core.autocrlf=false ...` as above.
- **`harbor: command not found`.** Install Harbor 0.25.0 with `uv tool install harbor==0.25.0`, and put `~/.local/bin` on `PATH`.
- **`snapshot refused: dirty tree`.** The clone in `workspace/click` must be clean at the pin: `git -C workspace/click status` should print nothing.
- **Ports.** `repoforge ui` binds 127.0.0.1 only; pick another `--port` if 8765 is taken.
- **Model settings.** `repoforge config check` shows what is configured, without printing secrets. Every model path (drafting, specgen, ladder script, world engine, step debugger) reads one settings file: `--env-file`, else the file named by the environment variable `REPOFORGE_ENV_FILE`, else `.env` in the repository root (template: `.env.example`; never committed). Real environment variables override the file. The model is `REPOFORGE_OLLAMA_MODEL`; where none is configured (replays, test mode) the label comes from `REPOFORGE_DEFAULT_MODEL` (default `gemma4:26b`).

## Tests

```bash
python -m pytest -q -m "not docker and not network"     # offline suite (about 7 minutes)
python -m pytest -q -m docker                           # needs Docker
```

## Repository map

| Path | What |
|---|---|
| `src/repoforge/` | the factory: `repository/` (pinning), `packaging/` (Harbor packages), `ir/` (IR and interpreter), `synth/` (cases, ladder, mutants, instruction), `advisor/`, `specgen/`, `lean/`, `drafting/` (LLM-first flow), `stepper/` (sessions, capture), `ui/` |
| `contracts/` | the factory's inputs, one folder per task |
| `specs/` | IR specs: authored by Claude Code (declared), and generated by `specgen` |
| `tasks/` | the shipped Harbor packages |
| `evidence/` | release validation logs and summaries |
| `docs/` | architecture, results per track, research reports |
| `lean/` | the Lean 4 layer |
| `scripts/` | research and release scripts |
