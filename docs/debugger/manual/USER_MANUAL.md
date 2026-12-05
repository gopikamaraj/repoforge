# RepoForge step debugger and complete capture: user manual

This manual explains how to open any step of any RepoForge or research run, see exactly what happened inside it, and re-run that step alone. It covers the browser UI (Captured runs, Debug, the session view, the model gate) and the `repoforge sessions` commands.

Every screenshot is from the real UI. A numbered orange box marks each part the text explains. The number in the table under each screenshot matches the number on the box.

A video walkthrough (5 min 39 s, 1280×720) existed; the video file is withheld from the submission tree (v1.6) and available on request. Its subtitles are kept as [`video/repoforge-debugger-tour.srt`](video/repoforge-debugger-tour.srt).

**Contents**

1. [What it does, in one minute](#1-what-it-does-in-one-minute)
2. [Words used in this manual](#2-words-used-in-this-manual)
3. [Starting the UI](#3-starting-the-ui)
4. [Captured runs: every run, one list](#4-captured-runs-every-run-one-list)
5. [A run: its steps, verify result and capture](#5-a-run-its-steps-verify-result-and-capture)
6. [Reading a step's capture](#6-reading-a-steps-capture)
7. [Debug from here: re-run one step](#7-debug-from-here-re-run-one-step)
8. [The debug session view](#8-the-debug-session-view)
9. [The model gate: pause, edit, send](#9-the-model-gate-pause-edit-send)
10. [Editing a value and re-running](#10-editing-a-value-and-re-running)
11. [Comparing two sessions](#11-comparing-two-sessions)
12. [Starting a fresh session from the Debug page](#12-starting-a-fresh-session-from-the-debug-page)
13. [The pipelines and their options](#13-the-pipelines-and-their-options)
14. [Command line: `repoforge sessions`](#14-command-line-repoforge-sessions)
15. [Verify: is every step debuggable?](#15-verify-is-every-step-debuggable)
16. [Storage and clean-up](#16-storage-and-clean-up)
17. [Recipes](#17-recipes)
18. [Troubleshooting and limits](#18-troubleshooting-and-limits)

---

## 1. What it does, in one minute

- **Every run is recorded.** Every `repoforge` command (`task build`, `factory generate`, `repo study` …) and every research script (`pipeline.py`, `replay.py`, `p3_repro.py` …) runs as a *captured session*. You don't need to turn anything on. For each step it records:
  - the files the step read and wrote, by content hash, with the content kept;
  - every command it ran: command line, folder, Docker image, exit code, duration and output;
  - every model call: prompt, response, parameters, whether it parsed, and the code's checks on it;
  - every decision the code made, with all the candidates it weighed and why it chose one;
  - the environment: git commits, Python and package versions, models, tools;
  - its status and reason code, and how to re-run it.
- **Any step can be re-run alone.** "Debug from here" makes a new *debug session* that starts from the state just before that step. You can run the step again, step through the rest, change an input and re-run, or stop at each model call and decide what to send.
- **Re-runs never touch the original run.** A re-run writes inside its own session. When a step has to run in the workspace (a one-step command such as `task validate`), the workspace files it changes are put back afterwards. It also reads the step's own recorded inputs if they have changed since.
- **`repoforge sessions verify` proves it.** For every step of a run it checks three things: everything was recorded, the step re-runs from its checkpoint, and the re-run gives the same result.

## 2. Words used in this manual

| Word | Meaning |
|---|---|
| **Session** | One recorded run, stored in `.repoforge/sessions/<session id>/`. A **captured run** is a session made by running a command or script. A **debug session** is one you start in the UI or with `sessions rerun`. |
| **Session id** | `<UTC time>-<kind>-<name>-<6 hex>`, for example `20261127T154222Z-script-pipeline-8e1984`. The kind is `cli` for a `repoforge` command, `script` for a research script, or the flow name for a debug session. |
| **Flow** | A pipeline the debugger knows step by step. There are two: **localflow**, the LLM-first local flow (Step 3b/3c), and **spec_compiled**, the research pipeline (Phases 0–3). Any other command or script runs as the one-step **entry** flow, whose single step is `run`. |
| **Step** | One unit you can stop before, inspect and re-run. Examples: `cases`, `C3`, or `run` for an entry. |
| **Nested step** | A flow step that runs inside a command. For example, `factory generate --flow local` runs each attempt's 16 steps nested inside its `run` step. Nested steps appear as `localflow a01 · C3`. |
| **Checkpoint** | The saved state after a step, `<n>-<step>` (for example `003-cases`). Every value is stored by content hash. A step's manifest names the checkpoint it **started from**, which is the starting point for "Debug from here". |
| **Sub-step** | Something inside a step that the capture shows but that cannot be re-run alone. Examples: one Harbor run, one mutant, one search try, one model round, one replay section. |
| **Capture tree** | Everything recorded for a step: its sub-steps, commands, model calls, decisions, tests and files, as a tree. |
| **Blob** | A stored piece of content (file, prompt, response, command output), keyed by its sha256 and compressed. Text is stored **redacted**: tunnel URLs, tokens and keys are masked. Files named like secrets (`.env` …) are never read. |
| **Model gate** | In a debug session, every model call passes through the gate. It can **pause**, **auto-send** to the local model, or answer from a **recording** (test mode). |
| **Test mode** | The gate answers every model call from the original run's recorded responses, in order, and never calls a model. A re-run in test mode is repeatable. |
| **Rung** | Who produced a step's output: **C** code, **S** search, **M** model, **H** Harbor. |

## 3. Starting the UI

```
repoforge ui --port 8766
```

Then open <http://127.0.0.1:8766/>. The server listens on 127.0.0.1 only.

| Option | What it does |
|---|---|
| `--port N` | The port (default 8765). |
| `--no-rebuild` | Skip rebuilding the trace index (the older trace tabs). This makes start-up faster when you only need the debugger. |
| `--sessions-dir PATH` | Where sessions live (default `.repoforge/sessions`, or `REPOFORGE_SESSIONS_DIR`). |
| `--env-file PATH` | The drafting settings used when a debug session sends a call **live** to Ollama. The default is the main worktree's `.env`. Only the settings loader reads it. |

The tabs **Runs, Trace, Model calls, Templates, Breaks, Coverage** are the read-only trace UI for runs recorded before complete capture. This manual covers **Debug** and **Captured runs**.

## 4. Captured runs: every run, one list

![Captured runs](img/01-captured-runs.png)

| # | What it is |
|---|---|
| 1 | **Captured runs** tab. It lists every captured run, newest first. |
| 2 | **Session id.** Click it to open the run (section 5). |
| 3 | **Run type.** `cli <command>` for a `repoforge` command, `script <file>` for a research script. |
| 4 | **Status.** `ended`, `running` or `error`. The next columns give the exit code and the seconds the run took. |
| 5 | **Captured.** How much the capture holds: commands, model calls, decisions, files read. A run with `0 cmd · 0 model` still has its files, outputs and environment. |
| 6 | **Verify.** The result of `repoforge sessions verify`, if it has been run: steps captured / re-runnable / reproducible. `8/8 cap · 8 rerun · 8 repro` means every step passed all three checks. |
| 7 | **Tags.** Tagged sessions survive clean-up (`sessions gc --keep-tagged`). `capture-evidence` and `live-check` mark the runs that verified this feature. |
| 8 | **Show debug sessions too.** By default only captured runs are listed. This link adds the debug sessions you or verify created. |

## 5. A run: its steps, verify result and capture

Open a run from the list. This example is the research pipeline `scripts/research/pipeline.py` on the `max-uses` spec, with its `cases` step selected.

![A run](img/02-run-view.png)

| # | What it is |
|---|---|
| 1 | The **session id**. |
| 2 | **What ran:** the script or command, its arguments, status, exit code and duration. |
| 3 | **Environment.** Click it to open the environment record (next screenshot). |
| 4 | **Model calls in the new session.** Choose this *before* you click "Debug from here": **pause at every model call**, **auto-send live** to the local model, or **test mode** (answer from this run's recorded responses). For a repeatable re-run, choose test mode. |
| 5 | **A step.** The list shows every step of the run, nested flow steps included (`localflow a01 · C3`). ✓ means pass, ✗ fail, ! error. A reason code follows a failure. **Hover over a step** to see what it does. For a flow step that is its name and purpose, what it does, its loops, whether it calls a model, and when it passes or fails. For a command or script's single `run` step it is the command's own help or the script's docstring. Either way, the tooltip ends with how the step went in this run. |
| 6 | **The selected step.** Click a step name to see its capture on the right. |
| 7 | **Debug from here.** This makes a new debug session positioned just before this step (section 7). The button is greyed out when the step cannot be re-run, and its tooltip says why. |
| 8 | **Verify summary** for the whole run (section 15). |
| 9 | **Re-run recipe.** The exact command that re-runs this step alone, and the checkpoint it starts from. |
| 10 | **The step's capture tree** (section 6). |

**The environment record:**

![Environment](img/03-environment.png)

| # | What it is |
|---|---|
| 1 | The environment the run had: the RepoForge **commit**, branch and any uncommitted files (`dirty_files`); the **target repos'** commits (`click-full`, `click-pin`, `click-synth`); the **Python** version and platform; the **key package versions**; the **environment variables** that matter (names and safe values only, never keys); the **models** used, with their digest; and the **tools** (Docker, git) with their versions. |

## 6. Reading a step's capture

A capture tree has one node per step. Inside the node you'll find the step's inputs and outputs, then its events in order: sub-steps (which nest), commands, model calls, decisions, tests and file lists. The summary line counts them, for example `2 decision · 0 read, 0 written`.

### 6.1 Decisions

![Decisions](img/04-capture-decision.png)

| # | What it is |
|---|---|
| 1 | **The step node:** status, seconds, what it holds. |
| 2 | **Inputs and outputs.** State keys stored in the checkpoint, or text outputs (stdout/stderr) stored as blobs. |
| 3 | **A decision:** its kind (`tests.cases`) and the code's own explanation of how it chose. |
| 4 | **Candidates and choice.** Click **JSON (… B)** to load every candidate with its verdict. *Chosen* is what the code picked. Here, `c001` and `c014` are the public cases shown in the instruction, and the rest are hidden. |

The decisions recorded across the pipelines:

| Decision | Where | What it shows |
|---|---|---|
| `plan.cell` | planner | every grid cell's score, ties and the tie-break |
| `idea.filters`, `idea.novelty`, `idea.ranking` | local flow B | each idea's filter verdicts, the upstream-history check per identifier, the ranking |
| E3 arbitration, dropped cases, F1 targeted, `F2.mechanical` | local flow E/F | which samples won, which cases were dropped and why, which wrong patches were chosen |
| `code.bindings`, `code.holes` | spec-compiled reference, mutants, replay | which code template (binding) applied to each operation; how each hole was filled |
| `tests.cases`, `tests.differential` | spec-compiled cases | the derived cases (public / hidden) and the differential rows |
| `build.wrong_patches`, `build.files` | contract, task build | which killed mutants became wrong patches; the package's files |
| `variety.overlap` | variation report | every pair of tasks × 3 overlap measures |
| `verify.gates` | Step 1 verifier | gates G0–G6 |

### 6.2 Commands, tests and files

The `sanity` step runs the generated tests in Docker twice: on the unchanged pin, then with the reference applied.

![Commands](img/05-capture-command.png)

| # | What it is |
|---|---|
| 1 | **The command line**, exactly as run. Tokens and keys are masked. |
| 2 | **Exit code and duration.** Here `exit 1` is expected: on the unchanged pin, the feature tests must fail. |
| 3 | **Docker image** (name and image id), when the command ran a container, plus the tool's version. |
| 4 | **stdout / stderr.** Click **show** to load the output. |
| 5 | The output, loaded: pytest's report from inside the container. |
| 6 | **Tests:** parsed results (JUnit or Harbor `reward.json`) with counts, here 55 failed and 3 passed on the pin. Click **JSON** for every test. |
| 7 | **Files read:** each path with its hash. Click **show** for the content as the step read it. |
| 8 | **Files written:** each path with its hash. *(deleted after)* marks temporary files the step removed. Earlier versions of a rewritten file are kept too. |

### 6.3 Model calls and their checks

This is the live local-flow attempt's C3 step. The model wrote test-case patterns, and the code's checks rejected them.

![Model call](img/06-capture-model-call.png)

| # | What it is |
|---|---|
| 1 | **A nested step:** `localflow a01 · C3`, with its reason code `expr_invalid`. |
| 2 | **The call:** role and number (`C3a-pattern-1`), status, model, seconds, tokens in→out. A grey pill **not sent (recorded)** appears when a test-mode gate answered instead of the model. |
| 3 | **Prompt.** Click **show** to see the exact prompt sent. |
| 4 | **Response,** exactly as returned. |
| 5 | **Parameters:** temperature, seed, candidate, and Ollama options (`num_ctx`, `num_predict`, `think` …). |
| 6 | **Parse:** whether the response parsed. |
| 7 | **Checks:** what the code's checks said about this response. |
| 8 | **The check record:** the full round, including the gap it was filling, the context used, and the problems that made it fail. |

### 6.4 A research script: commit replay

A research script runs as one `run` step. Its sections, verdicts and Docker runs are sub-steps and events inside that step.

![Commit replay](img/07-research-replay.png)

| # | What it is |
|---|---|
| 1 | **What ran:** `scripts/research/replay.py` on commit spec `4271fe28`. |
| 2 | **The one step**, `run`, which "Debug from here" re-runs (protected: see section 7). |
| 3 | **Its node:** 4 commands, 3 sub-steps, the target and the verdict. |
| 4 | **`replay.target`:** the commit, its parent, the era (click version) and the spec. |
| 5 | **A section sub-step.** The three are *faithful* (spec tests at the commit and at its parent), *fail-to-pass* (the commit's own tests) and *complete* (the compiled spec on the parent). Each holds its Docker runs and per-test results. |
| 6 | **`replay.verdict`:** `encodable`, with the basis it was judged on. |

### 6.5 Harbor validation

![Harbor validate](img/08-harbor-validate.png)

| # | What it is |
|---|---|
| 1 | **Outputs:** the exit code and the validation report on stdout (ACCEPTED, with the reward table). |
| 2 | **One `harbor-run` sub-step per matrix run:** oracle, nop, each wrong patch, oracle repeat. Each holds the Harbor job, its tests and the reward. |
| 3 | **A retried run.** The m4 wrong patch's first attempt hit a Harbor infrastructure error (`!`, `harbor_infrastructure`), and attempt 2 passed. Both are recorded. |

## 7. Debug from here: re-run one step

1. Open a run and select the step (section 5).
2. Choose **model calls in the new session** (box 4 in section 5): **test mode** for a repeatable re-run, **pause** to inspect each call, or **auto-send live** to call the local model.
3. Click **Debug from here**.

A new debug session opens, positioned **before** the step. Nothing has run yet: the step's inputs are the checkpoint it started from.

How the step re-runs depends on its kind:

- **A flow step** (spec-compiled, or a local-flow step): the flow's runtime is rebuilt from the run's options (tuning, seed, models, clone, folders). The output folders it needs are copied into the session, so the re-run writes only inside the session.
- **An entry step** (a one-step command or script): the same command line runs again, **protected**:
  - every workspace file it writes is put back afterwards;
  - files the original step created are hidden while it runs;
  - any input the original step read that has changed since gets its **recorded content** back for the re-run (code under `src/`, `scripts/` and `tests/` excepted, so the re-run uses your current code). The step's capture then opens with a `rerun.inputs` event listing what was restored.

From the command line, the same thing is `repoforge sessions rerun <session id> <checkpoint> --gate recorded|auto|pause`.

## 8. The debug session view

### 8.1 The top bar

![Session top bar](img/09-from-here-session.png)

| # | Control | What it does |
|---|---|---|
| 1 | **Step** | Run the next step only. Its tooltip names it. |
| 2 | **Run to breakpoint** | Run steps until one with a ticked breakpoint (left column) is next, or the flow ends. |
| 3 | **Run to first failure** | Run until a step fails or errors. |
| 4 | **Re-run step** | Go back to before the *selected* step and run it again. Later steps become **stale** (`~`). |
| 5 | **Fork here** | Make a new session from the checkpoint after the selected step, leaving this one as it is. Use it to try two variations side by side. |
| 6 | **Compare** | Compare this session with the one it was forked or debugged from (section 11). |
| 7 | **Cancel** | Stop the running step (it ends `cancelled`). |
| 8 | **auto-send live** | Send every model call to the local model without pausing. Turn it off to pause at each call. It is unavailable in test mode. |
| 9 | **skip validation** | Skip Harbor validation steps (`G-validate`, `task-validate`), which take about 15 minutes each. |
| 10 | **Session line:** session id, flow, where it started (`debug from here: <run> <checkpoint>`, a link back), status (`idle`, `running`, `paused-model`, `ended`), the **next** step, elapsed and model seconds, and **test mode** when the gate answers from a recording. |

### 8.2 Steps, inputs, outputs

This is the same session after one **Step**: the `cases` step ran and passed, and `tests` is next.

![After one step](img/10-session-after-step.png)

| # | What it is |
|---|---|
| 1 | **Breakpoint** check box. **Run to breakpoint** stops before every ticked step. |
| 2 | **Status glyph:** ✓ pass, ✗ fail, ! error, – skip, ⊘ cancelled, · not run, … running, ? paused at a model call, ~ stale (an earlier step changed after it ran). |
| 3 | **Rung letter:** who produces the step's output. C code, S search, M model, H Harbor. ⟲ marks a step inside a loop (backup ideas, mutant rounds, model rounds). |
| 4 | The **next** step. |
| 5 | **The step's runs** in this session: `#1 pass 0.1s`. Each re-run adds one. Click one to see that run. |
| 6 | **Step title** and its canonical step (`oracle`). |
| 7 | **What the step does:** the canonical step's purpose, then this flow's own explanation. |
| 8 | **Contract** (click to open): the functions it wraps, the state keys it reads and writes, whether it calls a model, its loops, and when it passes or fails. |
| 9 | **Status, reason and metrics** of the selected run. A reason code comes with its meaning and the code's own failure text. |
| 10 | **Inputs:** the values the step read, from the checkpoint before it. **show** loads a value and **edit** changes it (section 10). |
| 11 | **Outputs:** the values it wrote. **unchanged** marks a value the step left as it was. Below the outputs: the rounds and sub-steps table, the **capture tree** (section 6), the log tail of long steps, and the **recorded run's** output of the same step when the session started from a trace. |
| 12 | **Model calls** of the selected step, with each call's prompt, response and checks. When a call is waiting, this column becomes the model gate (section 9). |

## 9. The model gate: pause, edit, send

In **pause** mode the session stops at every model call, before anything is sent. Here "Debug from here" on the local flow's C3 step ran **Step**, and the step stopped at its first call.

![Model gate](img/12-model-gate.png)

| # | What it is |
|---|---|
| 1 | Status **paused-model**: the step is waiting for you. |
| 2 | **The call:** role (`C3a-pattern`), step, call id, model, thinking on/off, candidate, and the prompt's hash. |
| 3 | **Send live:** send the prompt unchanged to the local model. |
| 4 | **Send edited:** send your edited system prompt, user prompt and parameters (boxes 8–10). The edit is recorded on the call. |
| 5 | **Use recorded:** answer with a past run's response to this exact prompt, without calling the model. It is enabled only when a past run sent the same prompt, and the tooltip names that run. |
| 6 | **Use pasted:** answer with text you paste in the box below (for example, a response you wrote or got elsewhere). |
| 7 | **Cancel step:** stop the step without answering. It ends `cancelled`, and nothing is sent. |
| 8 | **Parameters:** temperature, seed, `num_predict` (output cap), `num_ctx` (context window). |
| 9 | **System prompt**, editable. |
| 10 | **User prompt**, editable. Below it: the recorded response, when there is one, and the paste box. |

After you answer, the code checks the response exactly as in a batch run. A failed check retries the call (up to the step's tries), and each retry pauses again.

## 10. Editing a value and re-running

Every input marked **edit** can be changed. The step, and every later step, then runs again from there.

![Edit a value](img/11-edit-value.png)

| # | What it is |
|---|---|
| 1 | The input (`feature`, the loaded spec), with **show/hide** and **edit**. |
| 2 | **The value as JSON**, as the checkpoint stores it. Keys starting with `$` are type tags (`$model`, `$dc`, `$bytes`, `$path`, `$tuple`, `$set`); keep them. |
| 3 | **Save edit:** the edit is recorded in the timeline (`edits: #n …`), and this step becomes the next step. Press **Step** to run it on the new value. |

In the spec-compiled flow, the `spec` step also has a **spec** editor holding the session's own copy of the IR YAML. Your edits never touch the repository's spec.

## 11. Comparing two sessions

![Compare](img/13-compare.png)

| # | What it is |
|---|---|
| 1 | **Session A vs session B** (links to both). |
| 2 | One row per step, with each session's latest live run of it. |
| 3 | **Status, run number and reason** in each session. |
| 4 | **Written values:** `same` when both sessions wrote identical values (same hash). Click a value marked **diff** for a line diff. |

You can open Compare from a session's top bar (it compares with the parent), or from the Debug page: pick any two sessions and click **compare**.

## 12. Starting a fresh session from the Debug page

The **Debug** tab starts a session from scratch, without a captured run.

![Debug page](img/14-debug-start.png)

| # | What it is |
|---|---|
| 1 | **Session options** for every start below. **Model gate:** *pause at every model call*, *auto-send live*, or *test mode: recorded responses* (trace starts only). **Skip Harbor validation.** |
| 2 | **Start 1, from a spec (spec-compiled flow).** Choose a spec: the 11 accepted task specs, the excluded ones, dev specs, golden specs, or a replay commit's spec. The spec is copied into the session. |
| 3 | **--model:** turn on Phase 3's model rung. Holes that bindings and search cannot fill go to the local model (up to 4 rounds, accepted only if the tests pass), as do mutants that no binding compiles. |
| 4 | **start** |
| 5 | **Start 2, from a grid cell (local flow, one attempt).** Choose the cell: **task_type** (feature / change), **area**, **rule_kind**, **api_surface**, **rule_count** (1–3). The planner's own next choice is preselected and shown above. |
| 6 | **Tuning:** `none` (Step 3b), `cases` (structured C3 cases), `all` (also body-only best-of-6 D, bounded keep-alive, thinking cap). |
| 7 | **Seed:** the attempt's seed (sampling and tie-breaks). |
| 8 | **start this cell** |
| 9 | **start the planner's next choice:** let the planner pick the cell. |
| 10 | **Start 3, from a past trace run's unit.** Filter by run, cell, task or verdict. |
| 11 | **The units:** local-flow attempts (Step 3b/3c) and Phase 3 specs from traced runs, with their verdict and where they ended. |
| 12 | **start from this unit:** the same inputs as that run (brief, seed, tuning, contracts, clone). Each step's recorded output is shown beside the new one. In test mode, the gate answers from that attempt's recorded responses, in order. |

Below the starts: **Sessions**, every debug session, with **Compare** (pick A and B).

## 13. The pipelines and their options

The full inventory is in [PIPELINES.md](../PIPELINES.md), and every step's contract is in [STEPS.md](../STEPS.md). This section lists what you will see, and the options that change it.

### 13.1 RepoForge (hackathon) pipelines

| Pipeline | Command (options) | What its capture shows |
|---|---|---|
| Step 1: snapshot | `repoforge repo snapshot`, `repo inspect` | git commands; files written (renames followed) |
| Step 1: verification | `repoforge verify baseline / run / task / replay / show` | docker build/run; decision `verify.gates` (G0–G6) |
| Step 2: build | `repoforge task build <contract> --out <dir> --clone <repo>` | calibration sub-steps (baseline, reference), image ids, decision `build.files` |
| Step 2: validate | `repoforge task validate <package> --evidence-dir <dir>` | one `harbor-run` per matrix run: job, reward, per-test results |
| Step 2: factory | `repoforge factory run` | build and validate per contract |
| Variety | `repoforge variation report` | decision `variety.overlap`, every pair × 3 measures |
| Step 3: direct flow | `repoforge factory generate --flow direct` | model calls with parse results, local checks (one `run` step) |
| Step 3b/3c: local flow | `repoforge factory generate --flow local --seed N --tuning none\|cases\|all --count N --max-attempts N --idea-candidates N` | 16 nested steps per attempt (below) |
| Planner | `repoforge factory plan --count --seed --task-types --contracts --out` | record `plan.grid`, decision `plan.cell` |
| Study | `repoforge repo study`, `repo inventory` | `study.api`, `study.test_map`, `study.areas`, git per module |

**The local flow, one attempt (16 steps).** M = may call a model.

| Step | What it does |
|---|---|
| brief | open the attempt (cell, seed, tuning) |
| A | context pack: the code around the cell's area |
| B (M) | ideas, best-of-N; filters, novelty and ranking are recorded as decisions |
| idea | start realising the next idea |
| C1 (M) | API signatures |
| C2 (M) | rules |
| C3 (M) | test cases (the oracle). With tuning `cases`/`all`: pattern plus values per rule, with Python rendered by code |
| D (M) | reference implementation (best-of-3, or 6 with `all`) |
| E (M) | settle the tests: setup, arbitration, re-drafts |
| F (M) | wrong patches (targeted per rule, then mechanical) |
| C4 | instruction (leak-checked) |
| contract | write and load the contract |
| G-build, G-validate | build the Harbor package, validate it with Harbor |
| next-idea | try a backup idea (at most 3 per attempt) |
| verdict | ACCEPTED / REJECTED, with the step and reason it ended at |

### 13.2 Research pipelines

| Pipeline | Script (options) | What its capture shows |
|---|---|---|
| Spec-compiled pipeline (Phases 0–3) | `scripts/research/pipeline.py <spec> [--model] [--no-contract] [--max-wrong N]` | 8 steps (below), decisions per step |
| Phase 0 synthesis | `synth_one.py`, `stage4_golden.py` | `code.bindings`, `code.holes`, `search-try`, `apply` |
| Phase 0 calibration, reports | `stage3_calibrate.py`, `stage3_hand_wrong.py`, `stage3_table.py`, `stage6_report.py` | Docker per test; reports' stdout as the output |
| Phase 1 commit replay | `replay.py <commit spec> [--out DIR] [--model\|--model-only] [--rows N] [--tries N] [--wait-docker]` | `replay.target`; faithful / fail-to-pass / complete sections; `replay.verdict` |
| Phase 1–2 splits, specs, overlap, eras, batches | `p1_*.py`, `p2_*.py` | files read and written, git and Docker commands; each round's `replay.py` runs are child sessions |
| Phase 3 model-written reference | `p3_repro.py <out.json> <spec> …`, `p3_golden.py` | `model-rung` sub-step, one `model.round` per round with the feedback sent back |
| Phase 3 mutant patches | `p3_mutants.py`, `p3_tally03.py` | per mutant: model rounds, Docker run |
| Shell orchestrators | `p1_regression*.sh`, `p2_tasks.sh`, `p3_stage7*.sh` … | not a session themselves. Each Python command they start is one, linked to its parent. Wrap them with `repoforge sessions run -- sh <script>`. |

**The spec-compiled flow (steps 1–8 from `pipeline.py`; a debug session adds 9–10).** M = may call a model with `--model`.

| Step | What it does | Fails when |
|---|---|---|
| spec | load and validate the IR spec | the spec is invalid |
| reference (M) | compile the spec into a patch: bindings → search over holes → the model rung with `--model` | `binding_missing`; with `--model` also `rounds_exhausted`, `parse_error` |
| cases | the IR interpreter decides every expected result (public and hidden cases, differential rows) | never (deterministic) |
| tests | render the pytest module | never |
| sanity | Docker: tests on the pin (features fail, guards pass), then with the reference (all pass) | `public_case_fail` (recorded; the flow goes on) |
| mutants (M) | one wrong patch per spec mutant, kept only if the tests catch it | per mutant: `mutant_survived`, `mutant_no_binding`, `mutant_equivalent` |
| instruction | task text from the spec and public cases; leak check | `leak` |
| contract | write `contract.toml` and `pipeline.json` | fewer than 2 killed mutants, or a leak |
| task-build | the Harbor package, calibrated in Docker | build error |
| task-validate | Harbor: oracle 1, nop 0, every wrong patch 0, oracle repeat 1 | any matrix run disagrees (skippable) |

### 13.3 Environment variables

| Variable | Effect |
|---|---|
| `REPOFORGE_CAPTURE=0` | Turn capture off. **For tests only**: a run without capture cannot be debugged. |
| `REPOFORGE_SESSIONS_DIR` | Where sessions are stored (default `<repo>/.repoforge/sessions`). |
| `REPOFORGE_GATE=recorded:<drafts dir>` | Run a command in test mode: model calls are answered from a recorded drafts run. |
| `REPOFORGE_PARENT_SESSION` | Set automatically for child processes, so a script started by another shows its parent. |

## 14. Command line: `repoforge sessions`

| Command | What it does |
|---|---|
| `repoforge sessions list [--limit 30] [--json]` | The newest sessions, captured runs and debug sessions. |
| `repoforge sessions show <sid>` | Every checkpoint of a session, nested flows included, with its status, reason, seconds and re-run command. |
| `repoforge sessions rerun <sid> <checkpoint> [--gate recorded\|auto\|pause]` | "Debug from here" from the command line: a new debug session positioned before that step. The default gate is `recorded` (test mode). |
| `repoforge sessions verify <sid> [--docker auto\|yes\|no] [--no-rerun] [--step <cp> …] [--json]` | Check every step: captured, re-runnable, reproducible (section 15). `--docker auto` re-runs Docker steps only when no other container is running. `--step` checks only the steps you name and merges the result into the last report. |
| `repoforge sessions tag <sid> <tag> … [--remove]` | Tag a session (for example `pitch`). Tagged sessions survive gc. |
| `repoforge sessions du [--json]` | Storage used per session and per run type, plus the shared blob store. |
| `repoforge sessions gc [--keep-last 50] [--keep-tagged] [--apply]` | Delete old untagged sessions and unreferenced blobs. **Dry run unless `--apply`.** |
| `repoforge sessions run [--tag T] -- <command …>` | Run any command line (for example a shell script) as a captured session. |

All of them take `--sessions-dir PATH`.

## 15. Verify: is every step debuggable?

```
repoforge sessions verify 20261127T154222Z-script-pipeline-8e1984 --docker yes
```

For each step, verify checks three things:

- **captured:** every field of the capture standard is present (inputs and outputs, decisions, model calls, commands, environment, status, re-run recipe);
- **re-runnable:** "Debug from here" in test mode completes without an error;
- **reproducible:**
  - a code step's re-run writes the same bytes. *"yes (after volatile fields)"* means equal once timings, timestamps, session ids, temp-folder names and the session's own paths are masked;
  - a model or Docker step's re-run gives the **same verdict**. *"same verdict, same bytes"* means the outputs matched exactly as well.

It prints one line per step and a summary, and saves `verify.json` in the session. The UI shows that summary in the run view and in the Captured runs list.

## 16. Storage and clean-up

- Each session folder holds its checkpoints, capture trees and logs. File contents, prompts, responses and command output go to one shared blob store (`_blobs/`). Each blob is stored once, compressed and redacted, however many sessions use it.
- Typical sizes (2026-11-27):

  | Session | Typical size |
  |---|---|
  | a `task build` | ~0.1 MB |
  | `pipeline.py` with mutants | ~2 MB |
  | a `task validate` | ~0.7 MB |
  | a local-flow attempt | ~1.6 MB |
  | a local-flow *debug* session | ~3 MB, because it copies the run's drafts and work folders |

- `repoforge sessions du` shows the current figures.
- To clean up, tag what you want to keep, then preview and delete:

  ```
  repoforge sessions tag <sid> keep
  repoforge sessions gc --keep-last 50 --keep-tagged          # dry run: what would go
  repoforge sessions gc --keep-last 50 --keep-tagged --apply  # delete
  ```

## 17. Recipes

**Why did this step fail?**
1. Captured runs → the run → click the failed step (✗).
2. Read the reason code and text, then open the capture. Look for the failing command's output, the model call whose checks failed, or the decision that rejected every candidate.

**Re-run a failed step exactly as it ran.**
1. Choose **test mode**, then click **Debug from here** on the step.
2. Press **Step**. The step runs again with the same inputs and the same model answers.

**Try the step with a different model answer.**
1. Choose **pause**, then click **Debug from here** on the model step.
2. Press **Step**. At the gate, either edit the prompt and click **Send edited**, or paste an answer and click **Use pasted**.

**Change an input and see what follows.**
1. In a debug session, select the step and **edit** the input (or the spec).
2. Click **save edit**, then **Run to first failure**.
3. Click **Compare** to see what changed against the original.

**Try two variations.**
1. Run a debug session to the point where they diverge.
2. Click **Fork here**, change one branch, and run both.
3. Compare them.

**Did my code change alter a step's output?**
1. Edit the code. (Re-runs use your current code; only data inputs are restored.)
2. Run `repoforge sessions verify <sid> --step <checkpoint>` and read the reproducible column.

**Debug a shell-script batch.** Run it as `repoforge sessions run -- sh scripts/research/p2_tasks.sh`. Every Python command it starts is then a child session you can open.

## 18. Troubleshooting and limits

| Symptom | Cause, and what to do |
|---|---|
| "Debug from here" is greyed out | The step cannot be re-run. Hover over it for the reason. Usually the step is a start snapshot, or the run was recorded before complete capture: open it from the Debug page's trace start instead. |
| A re-run in test mode stops with "no recorded … call left" | The re-run asked the model something the original run never asked. The prompt changed because an input or the code changed. Use **pause** or **auto-send live** for that step. |
| "no capture tree for this step" | The run was recorded before complete capture, or with `REPOFORGE_CAPTURE=0`. |
| verify says "not checked" for Docker steps | `--docker auto` skips them while another container is running. Use `--docker yes` when Docker is free. |
| A text blob shows `[redacted]` | Tokens, keys and tunnel URLs are masked when stored. That content cannot be shown, by design. |
| The local-flow debug sessions take a lot of disk | Each copies its run's drafts and work folders. Use `sessions gc` (section 16). |

Known limits, each with the change that would lift it, are listed in [COVERAGE.md §3](../COVERAGE.md):

- the Step 3 direct flow is one step, not 16;
- sub-steps cannot be re-run alone;
- a protected re-run cannot undo writes made inside containers;
- Docker re-runs use the image tag, not the recorded image id;
- flow steps re-read the spec as it is now, not as recorded;
- Wave 1 is not merged.

## Regenerating the screenshots and the video

Both are made from the real UI, so they can be rebuilt after a UI change. You need Playwright with Chromium, Pillow and ffmpeg. The sessions file names one captured run of each kind: `{"pipeline", "local", "replay", "phase3", "validate", "compare_with"}` → session ids.

```
repoforge ui --port 8766 --no-rebuild
python scripts/debugger/manual_shots.py http://127.0.0.1:8766 docs/debugger/manual/img sessions.json
python scripts/debugger/manual_video.py http://127.0.0.1:8766 <work dir> sessions.json <dir of `repoforge sessions` outputs>
ffmpeg -i <work dir>/raw.webm -i <work dir>/subtitles.srt -map 0:v -map 1 -c:v libx264 -crf 23 -pix_fmt yuv420p \
       -movflags +faststart -c:s mov_text -metadata:s:s:0 language=eng docs/debugger/manual/video/repoforge-debugger-tour.mp4
```

The scripts open a few debug sessions ("Debug from here"). The one paused at a model call is cancelled, so no model is called. The numbered boxes are drawn around the elements' real positions, so a callout that no longer matches the UI is reported as "not found" instead of being drawn in the wrong place.
