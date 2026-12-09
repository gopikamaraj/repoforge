# Limitations (measured)

This page summarises the limits that were measured. Each line links to the file that holds the numbers. The full, running list is in `KNOWN_LIMITATIONS.md`.

## Coverage of real work

- **Unseen upstream commits are mostly outside the factory's range.** When a real click commit is held out, a spec must be written for it and compiled against the commit's parent.
  - **Phase 1:** 1 of 14 held-out commits encodable (`docs/research/phase1/PHASE1_RESULTS.md`).
  - **Phase 2:** 0 of 6 in each of three blind batches B1–B3 (`docs/research/phase2/PHASE2_RESULTS.md`).
  - **Phase 5, re-measured and not blind:** E1 held-out 0 of 9 accepted, E4 held-out 1 of 12 (`docs/research/phase5/PHASE5_RESULTS.md`).
  - **Specgen round 1:** shape recall of the 27 encodable dev specs is 0 of 27 (`docs/research/specgen/SPECGEN_RESULTS.md`).
  - The release prompt cites "0/26"; that figure is not in any committed results file, so the figures above are the ones measured.
- **The changelog range is 0 of 27.** Of click's 27 new-feature changelog entries for 8.0.0–8.5.1, none falls inside the kinds of task the generator can produce (labelled by the Claude Code session, rules fixed first: `docs/research/specgen2/range/`).
  - 23 are on surfaces the generator does not have: terminal I/O, decorators, shell completion, CliRunner, documentation.
  - 4 need an operation the catalogue lacks.
- **One repository in the submission.** All 18 counted tasks are on pallets/click 8.5.1 (`cf19179e`), as Track 1 requires. A second adapter (zod v4.6.7) exists and its 4 packages are a portability demonstration in `examples/portability/zod/`, not submitted; zod is one step from click (Python to TypeScript), not a wide test of repository-agnosticism.
  - The core is repository-agnostic by construction: `test_core_never_mentions_a_specific_repository`, with adapters in `src/repoforge/adapters/`.
  - The zod adapter (v1.5) is the only second repository; jsoncpp was not built.

## Variation

- **The generated tasks are concentrated in one family.**
  - All three counted specgen tasks are a new keyword whose rule includes a `strip` transform. Only the Path task adds checks (minimum length, pattern) that interact with it.
  - Every multi-rule shape that survived the round-2 filters is a Path keyword with a strip, then checks (`docs/research/specgen2/SPECGEN2_RESULTS.md`, funnel).
  - The spec-compiled tasks as a whole are new keywords on a parameter, with a check, transform, precedence change or help item. Bugfix and change tasks come only from the LLM-first flow (Step 2 and 3 contracts).
- **The Context task `strip-value` is a behavioural duplicate.** Its rule graph and behaviour score 1.0 / 1.0 against round 1's Option strip task. It counts only because the strict gate is a code-site gate: its code lands in `Context.__init__` and `Parameter.type_cast_value`. `tasks/SUBMISSION_SET.md` flags it in its row.
- **The strict duplicate gate is site-only, and the pre-registered structural measure failed calibration.** At its best τ, the AND rule flags 68 of 70 positives. It misses renamed new classes at every τ (`docs/research/specgen2/PREREG.md`). The strict gate also depends on where the code rung puts the code.

## v1.5: the variety tasks (research; the bug-fix and zod packages are not part of the v1.6 submission)

- **The 7 bugfix tasks are one-rule bugs from existing-behaviour specs.** Each is one rule of an existing spec altered and implemented as a single code edit of click 8.5.1 found by search; they are not real upstream bugs (`docs/research/variety/VARIETY_RESULTS.md`).
- **Lean is thin on the bugfix tasks:** 0 of 7 fully certified, 2 partial. Five specs use features outside the Lean model (prompt attributes, shared destinations, target eras other than the pin).
- **The IR-structure distance is blind to which rule a bug alters.** Two prompt bugfix tasks have identical operations, so the pairwise minimum is 0.0 (a click and a zod task sharing a rule kind give the second 0.0 pair). The distance is descriptive; only the strict code-site gate decides what counts.
- **The zod reference code comes from session-written bindings** (`binding_provenance = human-authored`), not from a model-free translation. Their tier is still deterministic, by the rule in `tasks/SUBMISSION_SET.md` (a hand-written input is not a produced artefact), and this is disclosed.
- **The zod verifier runs runtime and type tests only.** It does not run zod's full test suite or its lint or build steps.
- **No model-led flow on zod,** and no change tasks came from the variety run (the change search found no implementable edit). The variety run's Stage 4 (new click families, change tasks) was not run.

## Validity

- **The Lean interpreter is only partly independent.** It was written from the IR documents, but many details were settled by reading the Python interpreter (LN-D23). So agreement between the two (0 disagreements in the cross-check) is weaker evidence than two blind implementations would be (`docs/research/lean/LEAN_RESULTS.md`).
  - Lean proves the tests' expected outcomes and the wrong patches' spec mutants, not the repository code. Harbor judges the code.
- **The spec interpreter's tests were weaker than acceptance.** In Phase 4 the advisor's local spec-test check accepted two patches that the commit replay then rejected; one is held-out item bb7be1f6, "spec tests only, replay rejected" (`docs/research/phase4/PHASE4_RESULTS.md`, ADR-R5's context).
  - Phase 5 added a strict gate: the repository's existing test modules for every changed file run in the loop (ADR-R5).
  - Harbor's matrix stays the acceptance test for every shipped package.
- **Code under test can still write to `/logs/verifier/` (KL-1).** Every Harbor job of the generated packages prints `KL-1 probe: uid 10001 CAN write to /logs/verifier`.
  - Direct reward writes are mitigated: `test.sh` kills the candidate's processes, and then writes the reward itself as root.
  - Report-only forgery is caught by the exit-code cross-check in `score.py`.
  - The real fix, judging outside the candidate's process, is ADR-025 and is not built.
- **Wrong patches can be broader than their mutants.** A shipped wrong patch can change more parameters than its spec mutant, so its Lean mutant certificate covers the spec mutant, not the whole patch. Harbor still rejects every such patch. The tasks concerned are labelled in `tasks/SUBMISSION_SET.md`. After the release rebuild one shipped task has such a patch: `option-example`'s `m2-flip-precedence-user-src`, which flips precedence for every option with an `example`, not only `user`.
- option-example's two flip-precedence wrong solutions are broader than their spec mutants: Harbor fails 12 and 10 more feature tests than the spec predicts; both still score below 1.0.
- **Model-made artefacts that ship.** The Step 3 LLM-first tasks' contracts were drafted by models: Gemini, claude-cli and Ollama `gemma4:26b`. Their tests and wrong patches are checked by code and by Harbor, but not derived by an interpreter, and they have no Lean certificate (`DISCLOSURE.md`). They are the 4 **model-led** tasks in the tier table (`tasks/SUBMISSION_SET.md`).
- **A shipped task echoed a secret-named value, until v1.1.** The Path task's pattern error printed the `--token` value (`Error: Invalid value for '--token': '!!!' does not match the required pattern.`). The final merge added a policy: a parameter whose name suggests a secret (token, password, passwd, secret, key, api_key, credential, auth) never has its value rendered in an error message, help text or example output. It is enforced in three places: the spec lint, the specgen message-template filter and the instruction renderer (`src/repoforge/ir/policy.py`, `tests/unit/test_secret_echo_policy.py`).
  - **The fix:** the task was regenerated from its decision log, with only the filtered template choice re-made by the heuristic ranker (`the value does not match the required pattern.`). It was then rebuilt, Lean-certified, built twice and re-validated in Harbor (`docs/release/DRIFT.md`, policy fix; `docs/release/FINAL_REPORT.md`).
  - **The other 22 tasks:** a scan found no other echo (`docs/release/evidence/final/02-secret-echo-scan.md`).
  - **Still true:** the generated tests' fixture command prints the parsed value of every option, secret-named ones included, to observe it (FM-D3). Those are test observations with dummy values, not the feature's messages.
  - **The word list is a heuristic.** It flags `key` in `meta_key` and misses names it does not list.

## Research tracks merged after v1.0 (world engine, tier promotion)

- **The world context engine produced 0 tasks by itself.** It found 13 peer-backed gaps in click, and none maps onto the IR catalogue as ranked (`docs/research/world/WORLD_RESULTS.md`). Intent synthesis later used those gaps and the capability map; see v1.8 below.
- **Its realism is unproven.**
  - **Recall:** as a predictor of click's 27 real 8.x features, its gap ranking finds 2 in its top 30, against 1 for a seeded random order.
  - **Leakage:** none of the hits survives the leakage filter, because the peers' docs are undated and may postdate click's features.
- **Its gap labels are coarse.** The gap families come from a fixed lexicon, and the model's catalogue-gap labels are loose (`WORLD_RESULTS.md`, limitations).
- **The mechanical fit check is blind to synonyms.** It searches a peer's term in the target's code, and the rule "the mechanical result wins" overrides the model.
  - **The cost:** 5 of click's 12 "absent" verdicts are wrong in a spot check, because click spells the capability differently.
- **Click's gap stage no longer replays on the merged tree.** `repoforge world gaps --target click --mode replay` stops with `NotInLog`, because its prompts include click's existing contracts, which the release changed. The zod and blind-repository gaps still replay byte for byte (`docs/release/evidence/final/05-world-replay.txt`).
- **The promotion's demand was weak.**
  - **Recurrence:** the two demand items are drafts of one idea from the same local-flow plan, not two independent sightings of a need.
  - **Gate A failed** (held-out 5 of 6), so nothing was promoted (`docs/research/promote/PROMOTION_RESULTS.md`).
- **The promotion's held-out check was not fully blind.**
  - **The exposure:** the session that built the operation had read the held-out task's tests before the split (PR-D5).
  - **The countermeasure:** the operation's interface was drafted by a model that never saw them (PR-D6).
  - **Its own prompt narrowed the draft** (PR-D8).

## Operations

- **Docker is needed for everything that judges a task.**
  - A full validation (build, calibration, five or more Harbor runs) takes 9–25 minutes per task on the test host (Windows 11, Docker Desktop, 12 CPUs).
  - Re-validating the submission set takes several hours (`evidence/VALIDATION_SUMMARY.md`).
- **Windows and Linux were exercised; macOS was not.** The release fixed a Windows socket race in the UI server: a refused POST was answered before its body was read (`docs/release/RELEASE_REPORT.md`).
- **Local models.** The advisor and writer rungs and the local drafting flow need Ollama (`gemma4:26b`). No shipped package needs a model to build or validate.

## v1.6: scope of the submission

- A bug-fix flow exists in RepoForge (`contracts/click/bugfix/`, ADR-024) but is out of Track 1 scope; **no bug-fix task is submitted**. The 7 v1.5 bug-fix packages were removed from `tasks/`; the generator code stays in `src/` as research.
- Two reference examples (`envvar-error-hint`, `invoke-parameter-source`) are typed bug-fix. They were moved to `examples/reference/` ("Hand-written Step 2 examples, bug-fix type, outside Track 1 scope; not part of the submission"; V16-D5). The 3 other references stay in `tasks/factory/`, are not counted, and are feature or change typed.
- The zod packages live in `examples/portability/zod/` and are a portability demonstration, not submitted.
- **Partial credit changes what a wrong solution scores.** Under the guide's reward (rule 6) a wrong solution that fails only some feature tests scores a fraction, not 0. Every wrong solution of the 18 counted tasks scores below 1.0 (53 of them: 6 at 0.0, 47 fractional, best 0.985; `evidence/VALIDATION_SUMMARY.md`), so none can reach full credit, but a solution that is nearly right scores near 1.0. The v1.3 to v1.5 documents describe the older all-or-nothing reward.
- **Packages validated through Harbor once.** Build 1 of each package went through the official nop and oracle commands, the wrong-solution matrix and the oracle repeat; build 2 is shown identical by file bytes and image file-tree hashes, not by a second Harbor run (V16-D4).
- **Unverified in v1.6:** a run of one task with the network disabled (the audit's search found no test that uses the network, a static check); a fresh Docker host, where the image pulls and first build add time; and the guide's wording on a licence file at the repository root (no root `LICENSE` was added; the owner decides).
- **Screen recordings are withheld** from the tracked tree (the debugger tour video; `DISCLOSURE.md`), available on request.

## v1.8: model-led tasks, intent synthesis and the factory commands

- **The 4 model-led tasks rest on model-written tests.** They have no spec, no interpreter answers and no Lean certificate; Harbor's runs and their wrong solutions accepted them. No independent cross-check of their tests is in this release.
- **The guardrail of a closed operation catalogue covers the spec-based tasks only.** No separate scan of all packages is in this release.
- **Intent synthesis packages are weak and uncounted** (`docs/research/intent/INTENT_RESULTS.md`): all five add a new parameter type with one rule; names contradict behaviour; most wrong solutions score 0.93-0.98; grounding checks that an idea cites evidence, not that the behaviour answers it. One model, one repository, one run per source. The zod adapter stops after the idea step.
- **A factory replay compares records and packages, not logs, timings or Harbor's evidence,** and the evaluation replay was stopped twice for low memory and resumed.
- **A dropped endpoint mid-run** is retried (10 minutes at a time, up to 30) in `factory run --repo`, and a single timed-out call stops a ladder or world run.
- **The local drafting flow unloads its model** from the Ollama server when it finishes, even a shared one.
- **A model-ranked ladder run is not guaranteed to repeat:** `count-cap` resolved with the model ranker on 4 Dec and did not later the same day on unchanged code (`docs/release/fixes/FIXES_REPORT.md`). The heuristic ranker reproduces the committed patch.
- `instance new` starts a Docker run only with 3 GB of RAM free and rechecks every 5 minutes. On the release host the fresh-clone check of v1.8 stopped there after 4 of 6 validation runs; a caller that captures output sees no message.

## Build-time pinning

**Build-time pinning is incomplete.** The base image and the uv image are pinned by digest, `git`, `ca-certificates` and `less` by exact apt version, and click's dependencies by its `uv.lock` with hashes. Two things are not: `flit_core`, click's build backend, is fetched at build time within `>=3.11,<4` (it is not in `uv.lock`), and apt reads the live Debian mirrors, so unpinned dependencies of the three packages can move and a withdrawn version breaks the build. The v1.6 build logs do not record which `flit_core` or apt dependency versions were used. Fix (roadmap): pin the build backend with a hash and use a snapshot mirror.

**RepoForge's own install** is pinned and hashed by `requirements.lock` (`scripts/release/lock.sh`). Harbor, installed separately as `harbor==0.25.0`, is pinned itself but its dependencies are not.

## `--chooser`, `--no-model` and the strength gate (v1.8.1)
- `--chooser` and `--no-model` check that the rules answer the cited gap, but only 2 of the 10 gaps with evidence match any rule the factory can build, and the gap-to-rule table was written in a Claude Code session.
- What they produce is narrow: new parameter types built from five rules. In set B (`examples/factory-set/`, not counted) the deterministic chooser reached the same 13 rule sets as the model.
- No Docker build with these options has been run from this tree; set B was built on `research/factory-set`. This tree words the strip and lower rules differently, so set B cannot be replayed here.
- The cloud chooser has never been exercised.
- The strength gate of the older intent flow flags a weak wrong solution and does not reject it; its Docker path has not been run.

## Instruction wording of the strip rule (v1.8.3, known and not fixed)

In the three counted `specgen` packages (`strip-value`, `trim-value-min-size-value-regex`, `trim-whitespace`), the numbered Whitespace rule says surrounding whitespace is removed from each value before any check, but not in so many words that the command receives the trimmed value. The tests assert it (for example `token='padded'` for `--token '  padded  '`), the Goal and the examples show it, and the set-B packages state it. A one-clause renderer fix, three regenerated instructions and rebuilt packages exist (`docs/release/v183/item1-fix.patch`), but the Docker validation they need (nop, oracle, every wrong solution, oracle repeat) did not finish in time (1 of 3 packages done, ACCEPTED and identical on a rebuild; the rest waited on memory), so the shipped packages are the validated v1.8.2 ones. The recorded `examples/factory-run` packages `commalist` and `port` have the same gap. Check: `docs/release/v183/INSTRUCTION_CHECK.md`.

## World engine discovery (post-submission v2.0)
- **Discovery cannot tell a library from an application.** It ranks GitHub and registry candidates by README text and stars, so a well-documented program or a related library can pass (v2.0 B7). In the CLI domain it kept `sharkdp/bat` and `sharkdp/fd` (command-line programs) and an AI-assistant skill. In JSON it kept `redisson` (a Redis client). In YAML it kept `nestedtext` (its own format). A fitness dataset was found but dropped (no language).
  - These five were removed by correction C1 (world version 15, `docs/v20/evidence/correction-C1.json`), with the reason "not a library (discovery limit)" or "wrong domain (discovery limit)". `google/flatbuffers` (binary serialisation, in JSON) was kept at the owner's choice.
  - Any later run can find the same kind of library again; a person still has to look at the "libraries added" list.
- **Review decisions made from the command line are recorded as "person" unless `--by` names who decided** (`world review --by ...`, V20-D33). Human input and `--peers` given on the command line are always recorded as "person"; when someone other than the owner enters them, `world correct` must relabel them.
