# Step debugger: results

Branch `integrate/debugger`, worktree `../repoforge-debug`; not pushed. `repoforge ui` → **Debug** steps through both pipelines one step at a time. It shows each step's inputs and outputs, who produced them (code, search, model, Harbor), its verdict and reason, and what the step is for. The owner can pause at every model call, edit, re-run, fork and compare.

## 1. Merge

`integrate/debugger` = `main` + `research/phase3` + `step3c-localflow-tuning` + `tools/trace-ui`, each merged with `--no-ff`. Details are in [MERGE_NOTES.md](MERGE_NOTES.md).

- **One deviation.** The prompt named two merges, but the LLM-first local flow exists only on `step3c-localflow-tuning`. That branch was merged too, into the approved branch only.
- **Three conflicts, none of which changes a flow's behaviour:**
  - **`contracts/models.py` `extensions`:** the typed `local_flow` key is kept, and other namespaces such as `repoforge_ir` are allowed and not interpreted. All 18 contracts in the tree load.
  - **`ARCHITECTURE_DECISIONS.md`:** both sections are kept.
  - **`pyproject.toml` package data:** both lines are kept.
- **Suite after each merge** (`-m "not docker and not network"`):
  - after merge 1: 582 passed;
  - after merge 2: 632 passed;
  - after merge 3: 652 passed;
  - each time 1 skipped (no local `.env`) and 27 deselected.
- **Build check:** `task build` of `max-uses` (spec-compiled) and `format-help-list` (local flow) gave 15/15 files each. 14 are identical to the committed packages, and `repoforge-build.json` differs only in per-build fields.

## 2. Step contracts

[STEPS.md](STEPS.md) is generated from the step definitions (`scripts/debugger/steps_doc.py`). For each step it gives:

- its id and canonical step (one of the trace tool's 15);
- the wrapped functions, located at their current file:line;
- the state keys it reads and writes;
- whether it calls a model;
- its loops;
- what pass and fail mean, with reason codes.

| Flow | Steps | May call a model |
|---|---|---|
| LLM-first local flow (one attempt) | 16: brief, A, B, idea, C1, C2, C3, D, E, F, C4, contract, G-build, G-validate, next-idea, verdict | **7**: B, C1, C2, C3, D, E, F |
| Spec-compiled (research Phases 0–3) | 10: spec, reference, cases, tests, sanity, mutants, instruction, contract, task-build, task-validate | **2** with `--model`: reference, mutants. **0** without it. |

**Loops** are recorded round by round as sub-steps of a step's run:

- each model try, with its candidate, temperature, and pass or the exact failed checks;
- each local test run;
- each E settle round;
- each spec mutant.

The local flow's backup-idea loop (idea → … → next-idea, at most 3 ideas) shows as repeated runs of the same steps.

## 3. Equivalence: the refactor changed no output (Stage 5)

Both CLIs now run through the stepper (`LocalFlow.attempt` → `run_attempt`, `pipeline.py` → `run_pipeline`). The step bodies are the former function bodies, cut at their stage boundaries in the original order.

### 3.1 Spec-compiled: all 11 accepted tasks, old code against new

**Setup:**

- Two clean `git archive` trees were exported: `0de5124` (the merge commit, before the refactor) and `4716e48` (the refactor).
- Each was run with the same venv and `PYTHONPATH=<tree>/src`.
- Each task went through `pipeline.py <spec>` (with `--model` for the 3 Phase 3 tasks) and then `repoforge task build`, with evidence and contracts in scratch folders.
- For the model rung, both trees were answered from Phase 3's recorded responses by prompt hash. These came from 567 records (535 distinct prompts) in `../repoforge-research-p2/workspace/p3-drafts`, read only. So a difference could only come from the code.

**Comparison method:**

- Contract and package files are compared byte for byte, with CRLF normalised.
- `repoforge-build.json` is compared without exactly these fields:
  - `build_id`, `built_at` and `contract_dir`;
  - `calibration.env_image_id`, `calibration.verifier_image_id` and `calibration.image_build_seconds`;
  - `calibration.runs.*.seconds` and `calibration.runs.*.logs`.
- `pipeline.json` is compared without `foreign_containers_at_start`, `seconds`, `reference.seconds` and `contract.dir`.
- In `reference-synthesis-log.txt`, pytest's "in N.NNs" timings are masked.
- Pytest output and junit files hold timings and container names, so they are counted separately.

**Results:**

| Task | Exit old / new | Contract files | Package files | Evidence files | Result |
|---|---|---|---|---|---|
| all-or-none | 0 / 0 | 9 = 9 | 15 = 15 | 24 = 24 | identical |
| key-value | 0 / 0 | 9 = 9 | 15 = 15 | 24 = 24 | identical |
| max-uses | 0 / 0 | 9 = 9 | 15 = 15 | 36 = 36 | identical |
| option-example | 0 / 0 | 9 = 9 | 15 = 15 | 24 = 24 | identical |
| env-presence | 0 / 0 | 7 = 7 | 15 = 15 | 15 = 15 | identical |
| envvar-first | 0 / 0 | 7 = 7 | 15 = 15 | 15 = 15 | identical |
| count-range | 0 / 0 | 7 = 7 | 15 = 15 | 15 = 15 | identical |
| default-context | 0 / 0 | 7 = 7 | 15 = 15 | 15 = 15 | identical |
| argument-hint (`--model`) | 0 / 0 | 7 = 7 | 15 = 15 | 15 = 15 | identical (0 prompt misses) |
| option-hint (`--model`) | 0 / 0 | 8 = 8 | 15 = 15 | 18 = 18 | identical (2 prompt misses in both) |
| argument-envvar-help (`--model`) | **1 / 1** | none / none | – | 2 = 2 | identical failure (see below) |

**Totals:**

- 79 contract files and 150 package files are identical.
- 203 evidence files are identical except for 114 pytest output and junit files that differ only by run.
- The only `repoforge-build.json` differences are in the excluded fields.

**Not reproduced: `argument-envvar-help`.** Its reference needs the model rung. The one prompt it sends today has no recorded response: 1 miss, the same in both trees. So both trees stop with "reference unresolved", identically, and its package was not rebuilt by the pipeline. To still check the build, its committed contract was built with `task build` in both trees: 15 = 15 files, and only `repoforge-build.json` differs, in the excluded fields. Evidence: [evidence/stage5-1-spec-compiled-equivalence.json](evidence/stage5-1-spec-compiled-equivalence.json), [evidence/stage5-1-run.log](evidence/stage5-1-run.log) and the scripts beside them.

**A problem found on the way, and fixed.** The click workspaces copied from `../repoforge-research-p2`, `workspace/click-pin` and `workspace/click-synth`, are **linked git worktrees**. Their `.git` file points into `repoforge-research-p2/workspace/click-full/.git/worktrees/`. So every copy shared one git index in the other worktree:

- the copies in this worktree;
- the copies in `repoforge-trace`, from the earlier trace session;
- the four export trees.

This had two consequences:

- A first parallel run collided on that index (`index.lock`). Those results were discarded.
- The pipelines' `git checkout`/`diff` in `click-synth` **wrote that index file in `repoforge-research-p2`**:
  - in this session, `…/worktrees/click-synth/index` last at 16:30 and `…/worktrees/click-pin/index` at 09:31;
  - in the earlier trace session's byte-identity builds as well.

Its HEAD and the working files of p2's own `click-synth` were not touched. p2's own `click-synth` may need `git -C ../repoforge-research-p2/workspace/click-synth update-index --refresh` (or a `reset`) before it is used again. That is the owner's call: nothing more was written there.

Every copy here now points at the admin folder inside its own `click-full` copy, and was reset to the pin. The 11-task results above come from that clean setup.

### 3.2 Local flow: a recorded Step 3c attempt replayed through the stepper

**Setup:**

- Attempt: `a04` of the Step 3c measurement run `20261126T132954Z-generate-079ead`. It was ACCEPTED as `format-help-list` after its first idea (`argument-help-text`) failed at C3.
- It was started as a debug session from that trace unit, **in test mode**: the gate answers every model call with a04's recorded call of the same role, in order, and stops if a prompt hash differs.
- The run's inputs were used, read only:
  - its clone;
  - its contracts as they were when it started (`workspace/measure-contracts` without `format-help-list`; Step 3c DECISIONS 3);
  - its drafts folder (worked examples);
  - seed 5, tuning `all`;
  - the task ids of a01–a03 as existing ids.

**Result: 0 differences in behaviour.**

| What | Recorded | Replayed |
|---|---|---|
| Verdict, stage, task | ACCEPTED, G-validate, format-help-list | same |
| Ideas tried and where they stopped | argument-help-text @ C3 (same reason text), format-help-list | same |
| Model calls (role, n, status, candidate, tokens), in order | 58 | 58, same sequence |
| Prompt files `<role>-<n>.prompt.txt` | 58 | 58, all byte-identical |
| `steps.jsonl` entries (step, gap, try, candidate, ok, problems) | 58 | 58, identical |
| Local test runs | 9 | 9, same outcomes |
| Harbor (oracle, nop, 2 targeted + 2 mechanical wrong, oracle-repeat) | 1, 0, 0, 0, 0, 0, 1 | same |
| Contract files | 10 | 10; 3 differ, only by the run id: the first line of `contract.toml` names the run, plus `generation.json` `run_id` and `local_flow.json` `provenance.run_id` |
| Package files | 15 | 15; `task.toml` and `README.md` differ only in the contract hash (the contract differs by the run id), and `repoforge-build.json` in per-build fields |

The session took 44 min, most of it Harbor under shared Docker load. Evidence: [evidence/stage5-2-localflow-replay-a04.json](evidence/stage5-2-localflow-replay-a04.json).

### 3.3 Suite

After all changes: **667 passed, 1 skipped (no local `.env`), 27 deselected** (`-m "not docker and not network"`, 442.8 s). The 15 new tests in `tests/unit/test_stepper.py` cover:

- the codec;
- the engine: routing, the finally step on an exception, exit codes, strict reads and writes, checkpoints, an ended flow staying ended;
- the gate: pause, edit, paste, cancel, auto mode, test-mode divergence, unchanged drafter records without a gate;
- the CLI path running through the stepper;
- the POST protections: token, Origin, Host and content type.

## 4. Live smoke sessions (Stage 6)

**Load check first.** `docker ps` showed Wave 1 Harbor trials running. The shared Ollama server had `gpt-oss:20b` and `qwen3.6:35b` loaded (Wave 1 uses `qwen3.6:35b`) and `gemma4:26b` not loaded. As the prompt expected, calls shared the GPU: Stage 6.2's first `B-idea` call took 48 s. Loading `gemma4:26b` there may have slowed Wave 1's calls while these sessions ran. Harbor validation ran once, in 6.1, and took 35 min under the shared load.

### 6.1 Spec-compiled: golden `conflicts-with`

**Session A** (`…111406Z-spec_compiled-4414cd`):

- **Steps:** spec → reference (deterministic+search: 4 holes, 1 by binding, 3 by search, 15 tries) → cases → tests.
- **Fork:** **forked here → B** (`…111608Z-spec_compiled-9711be`), before the edit.
- **Edit:** in A, the spec was edited so that `json_vs_yaml` is one-way (`symmetric: false`). A's 4 executed steps were marked **stale**, and A moved back to `spec`.
- **Re-run:** `spec` passed. **`reference` failed** (`binding_missing`): *"conflict ops sharing conflicts_with must agree on symmetry"*. The click binding cannot compile one one-way conflict next to a symmetric one on the same keyword. It is a valid IR spec that the bindings refuse, and stepping showed it in 7 s.
- **Second edit:** both conflicts one-way, making the run 6–7 stale. Re-run through `task build`:
  - reference: 3 holes, 1 deterministic and 2 search, 1 try;
  - sanity: 91 tests pass with the reference; 88 fail and 3 pass at the pin;
  - mutants: 9 generated, **1 filtered as equivalent**, 8 killed;
  - instruction, contract and task build passed.

**Session B** (original spec):

- sanity: same counts as A;
- mutants: 9 generated, 9 killed, 0 equivalent;
- contract with wrong patches m1 flip-precedence, **m4 one-way-conflict**, m5 narrow-sources and m7 widen-sources;
- task build;
- **task validate: ACCEPTED**: oracle 1, nop 0, 4 wrong patches 0, oracle repeat 1.

**Surprise:** the "one-way conflict" edit is exactly the pipeline's own mutant m4. Once the spec itself is one-way, that mutant becomes equivalent and is filtered out, which explains A's 8 killed against B's 9.

**Compare (B vs A):** steps are lined up. The instruction diff shows the changed conflict rule, and the written values of mutants, contract and package differ.

### 6.2 Local flow: one grid cell, live

The planner's next choice was `change / termui / parsing / new-parameter / 2 rules`, tuning `all`, seed 0 (session `…104737Z-localflow-4b9dc3`).

**First call.** Stepping brief and A, then B, paused at the first model call:

- `B-idea`, candidate 0, temperature 0.2, thinking on, `num_predict` 12000, `num_ctx` 65536;
- prompt of 13,233 characters;
- "Use recorded" was not offered, since no past run sent this exact prompt.

It was sent live (48 s), then auto-send was turned on and the attempt ran to a verdict.

**Verdict: REJECTED at D** after 3 ideas, in 15.4 min (566 s of model time). It took 51 calls: B-idea 9, C1 3, C2 6, C3a 4, C3b-values 6, C3b-fill 1, C3b-one 1, D-body 18 and E3 3. Of those, 3 answers did not parse and 26 failed code's checks.

**The three ideas:**

- **`open-file-expand-user`** failed at C2 (`rules_invalid`): R2's "then" had no concrete literal after 3 tries.
- **`open-file-newline`** failed at C3 (`missing_kind`): no `interaction` case for R1.
- **`echo-sep`** failed at D (`public_case_fail`): all 6 body candidates and 3 repairs stalled on public case `R2-normal-1`.

**What stepping showed about the D failure:**

- The case, written in C3b, expected bytes `b'hello\n'`, while the code returns the string `'hello\n'`.
- D's arbitration (3 samples) correctly said the case contradicts the rule.
- But it "corrected" the expectation to `'hello'`, **dropping the newline**.
- Code's check accepts any literal stated in the rule, so the wrong correction passed.
- The re-drafted reference then failed on the corrected case (`expected 'hello', got 'hello\n'`).
- **Possible improvement:** check a corrected expectation against the observed actual result as well as the rule's literals.

**A failed Step 3b attempt, stepped to its first failure** (session `…121539Z-localflow-1d9ba6`):

- **Start:** counted run `0bb11d`, `a01` (REJECTED; recorded stop C3), in test mode.
- **Run to first failure:** brief → A → B → idea → C1 → C2 passed with every prompt identical to the recording. It **stopped at C3**:
  - idea `echo-flush`, rule R1, `non_literal_expectation`;
  - the model wrote a **full-width comma** `'，1'` as the expected value, 3 tries in a row;
  - 14 calls replayed;
  - the recorded run stopped there with the same text.
- **Surprise:** the first try diverged at B, and the gate's test mode named the call and both hashes. The cause is key order:
  - B's prompt renders the cell as JSON without sorting;
  - `brief.json` is stored with sorted keys;
  - the 3b run had planned in memory (planner field order), while the 3c run used `--plan-from` (a sorted file).
- **So `--plan-from` sends the model different prompt bytes for the same cell than the original run.** Step 3c's "same 11 cells" comparison with Step 3b compared slightly different prompts.
- Sessions started from a trace unit now restore the order the recorded run used.

### Screenshots

`docs/debugger/screens/` (Playwright, Chromium, 1280 px light unless named):

| File | Shows |
|---|---|
| `debug-landing.png` | start forms and session list |
| `debug-paused-model-call.png` | paused at a model call, with the prompt and parameter editors |
| `debug-after-model-step.png` | a model step's run |
| `debug-running-step.png` | a step running |
| `debug-verdict.png` | an attempt's verdict |
| `debug-live-D-dark-800.png` | D's stalled candidates (dark, 800 px) |
| `debug-after-edit-stale.png` | stale runs after an edit |
| `debug-docker-log-tail.png` | a Docker step's log tail |
| `debug-compare.png` | two sessions compared step by step |
| `debug-harbor-validate.png` | Harbor validation |
| `debug-test-mode-replay.png` | E's sub-steps in test mode |
| `debug-recorded-vs-new.png` | the recorded run next to the new one |
| `debug-3b-first-failure.png` | the 3b replay at its first failure |
| `debug-3b-first-failure-dark-800.png` | the same in dark mode at 800 px |

No page errors were seen in any of these runs.

## 5. How to use it

Run the following from `../repoforge-debug`:

```
repoforge trace import --all          # once: the trace index the Debug tab starts from and compares with
repoforge ui --port 8765              # http://127.0.0.1:8765/  ->  Debug
```

The server listens on 127.0.0.1 only. The page carries a random token per launch, and every POST must carry it, come from the page's own Origin, and use this server's Host.

**Starting a session** (Debug page):

1. **From a spec:** any `.ir.yaml` in the repository, grouped as accepted task specs, excluded ones, dev, golden, replay commits and so on. The spec is copied into the session, so editing it never touches the repository. Tick `--model` for Phase 3's model rung.
2. **From a grid cell:** pick a task type, area, rule kind, API surface and rule count, or use **the planner's next choice**. Choose the tuning (none, cases or all) and the seed.
3. **From a past trace unit:** a local-flow attempt (Step 3b/3c) or a Phase 3 spec. The session gets the same inputs as that run. Each step shows the recorded run's events and artefacts for the same canonical step next to the new output.

**The model gate:**

- **Pause (default):** every call stops with its model, system prompt, user prompt and parameters. The choices are:
  - **Send live** (local Ollama only; the local flow refuses other backends);
  - **Send edited**: the prompt, temperature, seed, `num_predict` and `num_ctx` can all be edited;
  - **Use recorded**: offered only when a past trace answered this exact prompt;
  - **Use pasted**;
  - **Cancel step**.
- **Auto-send live:** a checkbox in the top bar.
- **Test mode:** for trace starts. The gate answers from the recorded attempt in order and stops where a prompt differs.

After a call, the right column shows the response, whether it parsed, and code's checks with the exact failing check.

**Controls:**

- **Step**, **Run to breakpoint** (tick the boxes on the left), **Run to first failure**.
- **Re-run step:** goes back to the checkpoint before the selected step and runs it; later runs are marked stale.
- **Edit:** for a step's editable inputs, such as the spec YAML, the IR feature, cases, tests, rules, the idea or the brief. Saving goes back to before that step and marks later runs stale.
- **Fork here:** a new session from the checkpoint after the selected run.
- **Compare:** two sessions of the same flow, lined up by step, with diffs of written values.
- **Skip validation:** skips Harbor in this session.
- **Cancel:** stops at the next model call (a pending call at once). It does not kill a running Docker or Harbor command; the run stops after it.

Sessions are stored in `.repoforge/sessions/<sid>/` (git-ignored):

- `state/` holds the values, by content hash;
- `checkpoints/<n>-<step>/manifest.json` has one manifest per run;
- `calls/` holds the gate's calls;
- `substeps.jsonl`, `events.jsonl` (trace format) and `logs/` hold the rounds, events and step output.

## 6. Known gaps

- **Not checkpointed:** the per-patch local-run cache. A restored or forked local-flow session may repeat a local Docker check; the result is the same, it just takes longer.
- **One step at a time per server process.** A second session waits; this is deliberate.
- **Cancel** does not interrupt a running Docker or Harbor subprocess.
- **The log tail** is the step's printed output plus the newest files it wrote in the session. Harbor's own console is not streamed live. For a finished step, the newest files may belong to a later step.
- **Compare uses each session's own runs.** A fork does not show the steps its parent ran before the fork.
- **Trace starts:**
  - Only local-flow attempts and Phase 3 spec units can start a session.
  - Replay commits start from their spec file.
  - The run's contract roots are guessed as `<worktree>/contracts/<adapter>`. A run that used `--contracts` elsewhere needs `contract_roots` passed to `POST /api/debug/create`, as the Step 3b/3c replays here did; the start form has no field for it yet.
- **Test mode** needs the recorded run's environment: clone, contracts at start, drafts root and the earlier attempts' task ids. If any of them differs, the replay stops at the first diverging prompt and says which one.
- **"Use recorded"** finds a past call only if the trace index holds that call's prompts (2,992 of 3,500 imported calls have both prompt and response).
- **Not covered:**
  - The direct flow (`factory generate --flow direct`, Step 3) is not stepped.
  - `task build` and `task validate` stay single CLI commands; they are steps only inside a debug session.
  - The model rung's rounds inside `reference`/`mutants` are traced through the existing trace hooks, but they are not gate-paused per round with a separate check result. The gate still pauses each call.
- **Strict state access** (a step may only read and write what it declares) caught 3 missing declarations during this work. A rarely taken path could still hit one: the session then stays on that step with the error, while batch runs are unaffected.
- **Phase 3 recorded responses:** `argument-envvar-help` cannot be rebuilt from the pipeline in Stage 5. Its current prompt has no recorded response.
