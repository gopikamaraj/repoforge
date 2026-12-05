# Phase 5 decisions

Each decision names what was decided, why, and the evidence.

**P5-D1 (setup and baseline).**
- `research/phase5` branches from `research/phase4` at 3e89cfd, with a clean tree.
- **Suite at 3e89cfd** (`-m "not docker and not network"`): 697 passed, 1 skipped (no local `.env`), 29 deselected, in 9 min 23 s (`evidence/00/suite.txt`).
- **Baseline ladder:** max-value, variadic-min and count-cap each still end at the human rung.
  - It ran model-free: binding, search, then the advisor with the heuristic ranker (no writer). So it costs no calls and its sessions can be fully verified.
  - The model baseline on the same three specs is Phase 4's ladder: advisor 25 compiles and 12 questions with no patch; writer 2 to 4 rounds with no patch.

**P5-D2 (kinds that create code; `advisor/create.py`).**
- **Six kinds:**
  - `new-kwarg`: the keyword before `**kwargs`, `self.<name> = <name>` after `super().__init__` or at the start, and the info-dict entry when the spec asks for it;
  - `class-attr`;
  - `module-const`;
  - `check-attr`: a guarded raise that reads the new attribute;
  - `transform-attr`: lower, strip or clamp, gated by the attribute;
  - `help-append`: a help item from the attribute, appended to a list of help items in scope.
- A seventh kind, `reorder`, swaps two adjacent sibling `if` blocks with the same test, for source precedence.
- **Generated from the spec's own declarations only:**
  - the `new_parameter` items: owner, name, value type, `binds`;
  - the validate op's bound and inclusivity;
  - the `format_error` template and its fields;
  - the transform's function;
  - the help fragment's template.
- **The adapter supplies conventions only:** annotation and default per value type, the info-dict method, raise forms per error class, expressions for message fields, and the entries of each op family.
- **Where parts go:** a check is tried first at the validate family's entry methods, a transform at the transform family's, a help item at the help family's. In a method of a class that is not the keyword's owner or a subclass of it, the attribute is read with `getattr(self, name, None)`.
- **Ids:** every fill is a string holding everything the edit's text depends on, so a candidate's id identifies its edit, as in Phase 4.
- **Single-edit search:** the part kinds are never offered to Phase 4's search on their own (a keyword alone or a check alone never passes); `reorder` is.

**P5-D3 (bundles).** A bundle is a candidate whose parts are candidates, combined by line hunks against the pristine files (`create.merge`).
- Overlapping hunks make the bundle invalid.
- Insertions at the same line keep the parts' order.
- The bundle id is a hash of the part ids in order.
- The decision log records the parts, and `controller.replay` rebuilds a bundle from them with no model.
- Limitation: a one-line signature that gains two keywords is one line edited twice, which the merge rejects. Click puts one parameter per line.

**P5-D4 (stacking; `advisor/stack.py`).**
- **Vectors:** each check runs the whole spec module with no `-x` (`Oracle.vector`, from junit). A part is *useful* on top of a state when it fixes a failing test and breaks none that passed.
- **Best-first search:** the state with the most passing tests is expanded, 4 candidates at a time, checked in parallel. At most 5 states are kept per depth, and a bundle edits at most 4 sites.
- **What a state needs**, in order:
  1. all the spec's keywords at once, as seed bundles: a command that declares two new keywords fails to build until both exist, so neither alone fixes a test (strip-length);
  2. one keyword at a time;
  3. checks and transforms;
  4. help items;
  5. reorders;
  6. class attributes;
  7. Phase 4's candidates;
  8. module constants.
- **Turn-taking:** needs of the same priority take turns. Without it, strip-length's 2,318 checks starved its transform, and the length check alone fixed none of the tests that need both edits.
- **Questions (guiding rankers only):** `assign` once (ops to sites; Phase 4 built it and never used it), then `fill` once per depth for the leading need.
- **Acceptance:** a bundle whose vector passes every test is re-checked by the full spec tests, then by the strict gate when it is on (P5-D6).
- **Budgets:** 40 compiles and 12 questions per item.
  - A spec that declares new code is stacked from the start.
  - Otherwise Phase 4's single-edit search keeps its 25 compiles, and stacking gets the rest.

**P5-D5 (case derivation: the length of one value, and the fixture without the keywords).** Two changes to `synth/cases.py`. No spec before Phase 5 uses either, so no earlier task's tests change.
- `validate length` with `applies_to: value` used to derive item-count cases: repeating a flag, where the last value wins. That tested nothing. It now derives strings of n−1, n and n+1 characters at each bound. When the same parameter is stripped first, it also derives the interaction: a padded value too short once stripped, from the command line and from the envvar.
- The plain fixture used by guard tests (no new keywords) kept every `transform` op. A transform on a parameter that declared new keywords is now dropped with them. Before, strip-length's guard expected a stripped value from a command with no `strip_whitespace`.

**P5-D6 (the strict gate; `advisor/gate.py`).**
- **What it runs**, for a candidate the spec tests already pass:
  - the repository's existing test modules for the files it changes (`guard_modules`, mapped by the adapter): every test that passes on the unchanged code must still pass;
  - for replay items, the commit's fail-to-pass tests, run from the commit's version of its changed test files: each must pass.
- **How:** locally with the advisor's interpreter. The pristine baseline is cached per module set. Older checkouts turn warnings into errors, so `PytestRemovedIn10Warning` (our newer pytest warning about the old tests) is ignored and collection errors do not stop the run.
- **Status:** a filter only; the replay and Harbor still accept. It is opt-in: `strict` in the advisor options, `ADVISOR_STRICT=1` for `pipeline.py`.

**P5-D7 (the call cap).**
- **One log:** the advisor and the Phase 3 writer append to one call log, `evidence/model-calls.jsonl`. Both count its lines against 800, so code enforces the phase's cap.
- **Mutants:** their advisor questions are answered in code (`ADVISOR_MUTANT_RANKER=heuristic`), and the writer runs for references only (`ADVISOR_MUTANT_WRITER=0`). A model-guided advisor run per mutant (up to 12 questions each, about 10 mutants per spec) would spend the cap on wrong patches.

**P5-D8 (new specs).** Written as specs only, in `specs/click/new-p5/`, with keywords chosen to be new.
- **Checks:** `p5_novelty.py` shows no keyword at the pin and none in any later commit, on origin/main or any ref (`evidence/04/novelty.txt`).
- **Rename:** the first name for argument-lowercase's keyword, `lowercase`, appears at the pin in two docstrings (not as an identifier). It was renamed `force_lower`, which has no hits at all.
- **Spec fix:** argument-lowercase's `--label` first omitted its default-map source. Click reads the default map natively, so the interpreter and click disagreed. It was fixed before any ladder run.
- **Duplicates:** both D7 measures, against every task, are applied as fixed in Phase 2 (P2-D14, threshold 0.5), before Harbor.

**P5-D9 (mutants compiled from the pin first).**
- **The problem.** The Stage 1 ladder gave variadic-min only 1 killed mutant, so it had no contract.
  - Phase 4's route for a mutant (P4-D22) runs the advisor from the reference tree on the mutated spec. There a drop-validate mutant needs code removed.
  - A model-free probe on that route found none in 40 compiles for m3 (drop-validate) and m4 (altered message).
- **The fix.** Before that route, the mutated spec is compiled from the pin by the advisor alone, as a reference is (stacked into a bundle when it declares keywords). The pipeline's existing kill check keeps the patch only if an original test fails.
- **Result.** variadic-min, model-free: m2 to m5 compile in 1 to 5 checks.
  - m1 (flip-precedence) does not. It reorders sources for one option only, and the `reorder` kind swaps them for every parameter.
- The mutant's record names the rung (`bundle`) and `from: pin`.

**P5-D10 (mutant mode).** The advisor stacks from the start only when the code lacks a keyword the spec declares (a `new-kwarg` candidate exists). A run from the reference tree, where the keywords exist, runs Phase 4's single-edit search first (`drop-raise`, `swap-name`), then stacking.

**P5-D11 (transform rule kind).** `pipeline.py`'s `RULE_KIND` had no entry for `transform`, so a transform spec's contract lost that rule in the coverage grid. It maps to `parsing`, as `parse` does. No earlier spec has a transform op.

**P5-D12 (a fourth new spec, value-pattern).** The duplicate preview (`p2_d7.py` on the Stage 1 contracts) settled the set.
- **Dropped:** max-value is a function-level duplicate of option-hint and option-example (0.67: `Option.__init__` and `Option.get_help_record`). count-cap is 0.67 against max-value, and would be against strip-length too.
- **Kept:** variadic-min, strip-length and argument-lowercase are pairwise below 0.5 and below 0.5 against every existing task (to be measured on the final contracts). That is exactly 3, with no margin.
- **The fourth:** value-pattern puts the keyword on the `Parameter` base class, a function no task touches, with a regex check (`validate regex`, which the IR supports).
- **Generator changes it needed:**
  - regex predicates in `create.declarations`: one check per keyword, shared by every parameter that declares it, adding `import re`;
  - a keyword for a signature with no `**kwargs`, on a line of its own after the last parameter, when parameters are one per line.

**P5-D13 (mutants for transform ops).** The Stage 4 ladder gave argument-lowercase no contract: its only mutant was flip-precedence, and that does not compile. The mutation kinds had none for `transform` ops, which no spec before Phase 5 has.
- **New kinds:** `drop-transform` (remove the op; its consumers take its input) and `alter-transform` (lower and strip swapped).
- **What they make:** argument-lowercase gets m2 and m3; strip-length gets m4 and m5 (its later mutant ids shift by two).
- **No change elsewhere:** the mutants of every earlier spec are unchanged (no transform op), and max-uses' list was checked to be identical.
- **Re-run:** both specs were run through the ladder again after the change, and value-pattern ran for the first time.

**P5-D14 (decision-log replay of mutants).** `repoforge advisor replay` rebuilt every advisor run of a session from the setup's spec path. A mutant's run names the *original* spec there, so its candidates were regenerated for the wrong spec. The first replay of the Stage 4 sessions failed for 13 accepted mutant patches ("part ... is not in the regenerated list"), while every reference replayed.
- **Fix (`advisor/logreplay.py`):**
  - A run inside a `mutant` substep is replayed on that mutant. It is regenerated by its id from the original spec, since the mutation generator is deterministic, and must equal the substep's recorded `mutated_spec` input (otherwise: "does not replay").
  - The recorded copy is a check, not the input: the capture stores JSON with sorted keys, and a message's field order (`{limit, count}` vs `{count, limit}`) fixes the text of a generated check, hence its candidate id.
- **Result:** the six final Stage 4 sessions replay 6/6 references and 17/17 accepted mutant patches byte for byte (`evidence/06/advisor-replay.txt`).
  - One older, superseded strip-length session (`…-9ee199`, run before P5-D13) still fails for one mutant. Its id (`m4-alter-error-field…`) no longer exists, because P5-D13 shifted the ids by two.
- **Also:** the replay's scratch tree (random temp name) is now deleted after the diff, so `sessions verify` can compare a re-run (before: "not reproducible", only because of the scratch paths).
- Unit test: `test_logreplay_mutant_runs_use_the_regenerated_mutant`.

**P5-D15 (a capture race: lost command output).** `sessions verify --no-rerun` failed two counted sessions: the final max-value pipeline (`…-8bd271`, 1 spec-test command) and the first E4 dev run (`…-d6039b`, 3 spec-test commands). Those commands had an exit code but no stdout/stderr.
- **Cause:** the advisor checks 4 candidates in parallel threads. Two runs can print byte-identical output, which is the same content-addressed blob. On Windows, the second thread's `os.replace` onto the blob fails (access denied) while the first's file is open, and the capture swallowed the error. Reproduced: 630 errors in 1,200 concurrent identical writes.
- **Fix (`stepper/capture.py`, `Blobs.put`):** when the replace fails and the blob exists, the copy is dropped (same content). Otherwise it retries, then raises. Same test after the fix: 0 errors, every blob reads back.
- **The lost outputs cannot be recovered.**
  - The E4 dev run was repeated with the fix; the first run's results are kept in `evidence/05/superseded-d6039b/`.
  - max-value's ladder was repeated after the re-validation (`…-f5a77f`, 4 model calls, capture 8/8).
    - It accepted the same reference bundle (`b-b2ae52359b`), so `reference.diff` and the contract are unchanged and Harbor was not re-run.
    - One explored state differed: the model placed a check at `Option.consume_value` rather than `Parameter.process_value`, and that state lost.
    - The advisor replay rebuilt 4 of 4 accepted patches byte-identically (`evidence/06/advisor-replay.txt`).
  - Three superseded sessions fail capture for the same reason (`…-9ee199`, `…-2d0863`, `…-d77678`). Nothing reported depends on them.

**P5-D16 (what "built twice, same" means).** The first build-twice run (`evidence/04/build-twice-run1.json`) gave every package file identical. `repoforge-build.json` differed only in `calibration.env_image_id` and `calibration.verifier_image_id`. An image id hashes the image config, which holds the creation time, so two builds of the same content get different ids. Identical layer digests are not required either. Two builds are the same task when all three of these hold (`scripts/research/p5_build_twice.py`):
- **(a) Package files.** Every file is byte-identical. `repoforge-build.json` is equal once the listed volatile fields are removed: build id and time, the contract's path, log folders, timings, and the two image ids.
- **(b) Image file trees.** Each image is exported right after its build. Every entry's path, type and content hash (or link target) is listed, and the sorted list is hashed. Timestamps, owners and modes are not compared, and differing entries are listed by path.
- **(c) Harbor verdicts.** `task validate` on both packages gives the same verdict and the same reward for every run.

Layer digests are recorded as extra information only.

**P5-D17 (settings a session re-run can see).** A session's re-run recipe is its argv, not its environment.
- **The failure:** the E4 replay (`p4_mutants.py --replay 05 model`, with `RESEARCH_MUTANTS_EV` set) re-ran under `sessions verify` on Phase 4's evidence folder. It replayed that folder's 1 item and failed as "not reproducible".
- **The fix:** `p4_mutants.py` takes `--ev DIR`, read inside `main` from the argv it is given. Module-level parsing does not reach a re-run, which calls `main(argv)` in-process. The environment variable still works for runs that need no re-run.
- **Result:** the E4 replay session `20261128T175753Z-script-p4_mutants-3fb502` passes a full verify (captured, re-run, reproducible).

**P5-D18 (the debugger opens captured script sessions).** `repoforge ui` could not open any captured script or CLI session. The API answered "gate mode must be one of ('pause', 'auto', 'recorded')".
- **Cause:** those sessions record `gate_mode: "pass-through"` (no gate ran), and `stepper.session.Session` passed it straight to `Gate`.
- **Reach:** this includes the three sessions linked from Phase 4's results (checked: `…-7fbd26`, `…-bc67dc` failed the same way before the fix).
- **Fix:** a mode the gate does not know is treated as `pause` when the session is opened; the record is not rewritten. A captured session is never resumed under its own gate: fork and verify set their own options.
- **Checks:**
  - Unit test: `test_a_captured_script_session_opens_in_the_debugger`.
  - After restarting the UI, the Phase 5 and Phase 4 pipeline sessions open (`debug/session`). Their captures show each stacking check with its partial-credit count (for example variadic-min: 20/36, 30/36, then pass).

**P5-D19 (a re-run gets the original run's settings).** The audit of environment-dependent paths (`evidence/06/env-audit.md`) found two problems.
- **Re-runs lose settings.** A session's re-run used the re-running process's environment. The E4 replay (P5-D17) and the test suite's verify re-run of `p3_repro.py` therefore read, and rewrote with identical bytes, Phase 4's and Phase 3's evidence (no number changes).
- **Settings not recorded.** `ADVISOR_*` and `P4_*` (call log, budget, gate, mutant routes) were not recorded at all.

**Fix (`stepper/entry.py`, `stepper/capture.py`):**
- An entry session's initial state now holds `env`: the `RESEARCH_*`, `ADVISOR_*` and `P4_*` variables, without secret-like names.
- The run step sets them while it runs, unsets run-setting variables the original lacked, and restores the process environment after.
- The session environment record also lists `ADVISOR_*` and `P4_*`.
- Sessions recorded earlier have no `env` and behave as before.

**Checks:**
- Unit test `test_run_env_is_kept_and_restored_for_a_rerun`.
- `tests/research/test_capture_pipelines.py` (8 passed). Afterwards `phase3/evidence/model-calls.jsonl` keeps its modification time; before the fix, the suite rewrote it.

**P5-D20 (the strict gate in the loop, with the model ranker, on Phase 4's two items).** Stage 5's heuristic run did not reach Phase 4's two spec-test-accepted, replay-rejected patches: 3d029e03 and bb7be1f6 end "faithful-only" with no spec-test-accepted candidate, as they did in Phase 4. Those patches came from the model ranker, so the heuristic run says nothing about the gate in the loop.
- **The run:** `p5_run.py E1 dev model 3d029e03 --stage 05-loop` and `E1 heldout model bb7be1f6 --stage 05-loop`, which used 13 of the remaining 108 calls (5 and 8). Evidence: `evidence/05-loop/`, sessions `…-p5_run-00ec2d` and `…-p5_run-7b5982`.
- **Result:** in both items a candidate passed the spec's tests and the strict gate rejected it inside the loop.
  - 3d029e03: 222 → 219 passing, the same 4 `test_intrange_default_help_text[...]` tests the Phase 4 replay reported.
  - bb7be1f6: 893 → 708 passing, as in Stage 3's run of the Phase 4 patch through the gate.
- The search then continued and stopped at the 40-compile budget with no accepted patch. So both are now rejected in the loop, and neither is solved.
- The gate's record does not name the candidate. "Same patch as Phase 4" is inferred from the identical broken tests and counts.

**P5-D21 (which sessions get a full verify).** A full verify re-runs a session with the code as it is now.
- **Stage 0 is excluded.** Its three baseline sessions (`…-aab086`, `…-f1cf8b`, `…-7872a4`) measured the advisor at 3e89cfd, the Phase 4 code. On the current code a re-run uses the new kinds and stacking, so it is meant to differ. Those sessions pass `verify --no-rerun`. A full verify needs a checkout of 3e89cfd, which was not made.
- **A near miss:** a first verify chain started them anyway. They were recorded before P5-D19, so they would have re-run without their `RESEARCH_*` settings, in Phase 0's folder.
  - The chain was stopped within about two minutes, during the first step of each re-run.
  - No file outside `docs/research/phase5` changed (checked by modification time and `git status`).
  - The re-runs left two `spec_compiled` sessions under `.repoforge/sessions`.
- **Re-run sessions write their outputs again.** The Stage 5 sessions (`p5_run.py`, `p4_mutants.py`) write their outputs into the same evidence folder when re-run. `evidence/05` was copied before the verify and compared with the copy after it: `diff -rq` found 0 differences, so the counted runs' files are as recorded and nothing was restored. Verify compares them with timings and paths removed.
