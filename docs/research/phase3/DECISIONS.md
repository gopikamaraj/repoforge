# Phase 3 decisions taken without the user

Each entry: what was decided, why, and the conservative alternative where one applied.

## P3-D1. The model client is this branch's `repoforge.drafting`, unchanged
The prompt asks to reuse "the hackathon's existing local-LLM client and its configuration loader, exactly as Step 3b does", and not to copy it.

The same client exists on this branch, at the state of the research base (7398051). Its API is the one Step 3b uses: `load_settings` → `OllamaBackend` → `Drafter`, with temperature 0, a fixed seed, streaming, redacted per-call records and one retry on invalid output.

Step 3b's branch (`step3b-local-flow`, the main worktree) has a newer version, with a second-server failover and capability checks. It was not used, for three reasons:
- bringing it here would mean copying or merging from another branch, which the hard rules forbid;
- importing it at run time from the other worktree would tie results to files another session may be editing;
- neither newer feature is needed: there is one request at a time to one server.

The research code wraps the client (`src/repoforge/synth/model.py`) and does not copy it. Only `OllamaBackend` is ever constructed, so no paid or cloud backend can be reached.

## P3-D2. Configuration: the drafting loader reads the main worktree's `.env` itself
This worktree has no `.env`. The loader is called as `load_settings(env_file=<main worktree>/.env)` and reads it itself.

This session never opens, prints, copies or commits it. The only configuration-derived values written anywhere are:
- the model name;
- the redacted host (`https://host#b90abf28`, the drafting client's own `redact_url`);
- the server version;
- the context length.

The same server serves the hackathon. One request at a time is enforced by an exclusive lock file, `workspace/p3-model.lock`.

## P3-D3. Seed, temperature and budget accounting
- The seed is **20261201** on every call, and the temperature is 0.
- The budget counts **backend calls**, not requests. The drafter retries once on an invalid output or an infrastructure error, and that retry is a call.
- Each call is one line of `evidence/model-calls.jsonl`, with:
  - stage and purpose;
  - prompt SHA-256;
  - model, seed and temperature;
  - input and output tokens;
  - latency;
  - result;
  - the record path under `workspace/p3-drafts/` (git-ignored, redacted by the drafter).
- A request is refused when fewer than 2 calls remain of the 800.

## P3-D4. Context budget: 22,000 estimated tokens of source; 6,000 output tokens
The server reports a 262,144-token context. The client sends `num_ctx` 65,536 (Step 3's setting, which kept the model in GPU memory), and refuses any call whose estimated prompt plus output budget exceeds it.

The budget, all in estimated tokens (the client's 3-characters-per-token estimate):

| part | tokens |
|---|---|
| source context | 22,000 (about 66,000 characters) |
| instruction, spec, feedback and format | under 6,000 |
| output | 6,000 |
| **total** | **about 34,000** |

That stays far under 65,536 and keeps each call's prompt processing short on a shared server.

Trimming drops whole functions, furthest from the anchors first. Functions in files with no anchor go before any function in a file with one. Each dropped function leaves a one-line `# [omitted: <qualname>, N lines]` marker. Every run records the dropped list.

## P3-D5. Edit format: SEARCH/REPLACE blocks; feedback rules
Unified diffs from a model often carry wrong line numbers, so the format is SEARCH/REPLACE blocks, each `FILE: <path>`. The SEARCH text must occur exactly once in the current file.

The parse is strict:
- text outside a block is rejected;
- so is a path not shown in the context;
- so is an empty SEARCH.

Only one surrounding code fence is tolerated, since it carries no content. A malformed or unapplicable answer counts as a failed round. The next prompt says only why it was rejected.

Rounds are cumulative: applied edits stay, and the next prompt shows the edited source. On a test failure, the next prompt gets only the **first** failing case:
- its invocation;
- the interpreter's expected outcome;
- pytest's assertion (`E`) lines.

It never gets test source or the list of tests.

## P3-D6. Acceptance inside the rung vs regression
Inside the rung, a patch is accepted when the full interpreter-derived module passes locally: invocation cases, guards, differential rows, declaration and help tests. The rows are the same 20 the replay uses, and the task pipeline uses 40.

The repository's own suite (no regression) and the upstream fail-to-pass tests are checked afterwards, by the replay harness or the task pipeline, exactly as for binding-produced patches. The rung does not loop on a regression, since that would feed it the repository's tests; a regression is a rejection, reported as such.

## P3-D7. A repeated prompt is not sent
With temperature 0 and a fixed seed, the model's answer is a function of the prompt: Stage 0 measured byte-identical repeats. If a round's prompt is byte-identical to an earlier round's, the answer would be the same, so the rung stops without calling ("repeated prompt"). Rounds that are not sent do not count.

This was found on the first golden run (conflicts-with). Rounds 2 and 3 had the same prompt, because a repeated edit failed in the same way. Those calls were spent before the guard existed. The guard only saves calls: it accepts nothing and changes no verdict.

The conservative alternative would have been to vary the prompt or sample at a temperature above 0. That was rejected, since it gives up determinism.

## P3-D8. The Stage 2 spec list had CRLF endings (first run replayed 1 of 27)
`02-specs.txt` was written with Windows line endings, so the shell passed `<spec>.yaml\r` to `replay.py`, which takes only arguments ending in `.yaml`. Only the last spec, daa2d8e4, was replayed (model-only, encodable). The file was rewritten with LF and the replays re-run. The first run's record of daa2d8e4 is kept.

## P3-D9. The code rung's intro names repository-relative paths (first golden attempt kept)
The first model-only golden attempt (`02/golden-attempt1`) produced no patch for conflicts-with or duration. Most rounds were rejected as malformed: the model addressed its edits to `/app/src/click/core.py`.

The cause was the prompt. The instruction's intro is the Harbor task intro ("The repository in `/app` …"), written for an agent in a container, while the context headers show `src/click/core.py`. The code rung now renders the instruction with an intro that names repository-relative paths, matching the headers. The parser stays strict: it was not changed to accept `/app/` paths. The task instructions written to contracts keep the Harbor intro. The calibration was re-run in full.

In the same pass, the Phase 3 drivers gained the Docker wait (`p3_common.wait_docker`: poll every 2 minutes, up to 60 minutes, logged to `evidence/docker-waits.log`) before each heavy Docker step. During the first golden attempt one foreign container (`fervent_driscoll`) was running at the start and was only recorded, not waited for. That attempt made no Docker run, since no patch was produced.

## P3-D10. Forbidden lines are what only C could tell the model
The first Stage 2 run refused the prompts of 0b7a9acc, 0f71fe77 and 17874977 before sending them. The hits were lines such as `@click.command()`, `flag_value=True,` and a message line that the spec's summary repeats. Each is a line C adds to its tests, or a message line, but each also occurs throughout the parent's own tests or in the spec itself. The model may see both.

A line is now forbidden only if it carries information from the commit:
- it occurs nowhere in the parent's tracked text (`.py`, `.rst`, `.md`, `.txt`, `.cfg`, `.toml`), and
- it is not in the spec or the instruction rendered from it.

Every rung run records both counts (`context.forbidden_lines`). The check itself is unchanged: still exact, whitespace-normalised and per line, and a hit still refuses the prompt. The three refused specs made no model call and were re-run. The 4 genuine attempts already made (00393594, 047adef2, 06847da9, 144f3701) are kept as they ran.

## P3-D11. The instruction renderer words a `required` predicate
Stage 2 is the first time replay specs are rendered as instructions. 1b0e19f5's spec has `validate` with a `required` predicate, and the renderer (Phase 0) fell through to the regex branch and crashed (`'Required' object has no attribute 'pattern'`). It now has a rule line for it. No task instruction in a contract changes: no task spec uses `required`.

## P3-D12. Edit format 2: a FILE line applies to the blocks after it (Stage 2 re-run in full)
The first full model-only Stage 2 run (format 1, kept in `evidence/02-format1/`) found:
- 12/27 accepted by the spec tests and 9/27 encodable;
- 35 of 73 rounds rejected as malformed, 11 of them first rounds.

27 of those 35 had the same cause: the model wrote several SEARCH/REPLACE blocks under one `FILE:` line, while format 1 demanded a `FILE:` line before every block. That is a cost of my format design, not of the model's code.

Format 2 lets a `FILE:` line cover every block after it until the next one. It is still strict and mechanical. These are rejected:
- any other text outside a block;
- a block before any `FILE:` line;
- an unterminated block;
- an empty SEARCH;
- an unknown path.

Re-parsing every recorded answer (133 calls, no model call) gives 91 parsing under format 2. Most of the remaining 42 contain the model's own commentary ("Wait, I see …", `<channel|>` markers) between or after blocks. They stay rejected: a self-correction usually contradicts the edits before it, so accepting prose would make the result depend on which half is applied. The format text now also says not to write commentary to the reader.

Stage 2 was re-run in full under format 2 (`evidence/02/`), and both runs are reported. The partial Stage 3 run under format 1 (`evidence/03-format1-partial/`: 3 tasks) was stopped and re-run.

## P3-D13. Deriver and interpreter fixes found while writing Stage 7 specs (causes, not evidence)
1. **Number samples.** An `int` or `float` parameter without a grammar was sampled only with words (`alpha` …). Every invocation the deriver built for it fell outside the interpreter's domain and was silently dropped, so only boundary cases remained. The deriver now samples number types with numbers as well.
2. **Range checks convert first.** A `range` predicate on an `int` option without a parse op skipped string values. The value is converted by the parameter's type only after validation, so `--workers 9` passed a `max 8` check. The library converts before it checks, and so does the interpreter now.
3. **Mutant fields by predicate kind.** "alter-error-field" could swap in a field the routed predicate kind never provides, such as `count` for a `range` check, and the interpreter then raised `KeyError`. Mutants now use only the fields of the predicate kind.
4. **Variadic arguments in the precedence deriver.** The "default-only" case declared a default for a variadic argument, which click forbids. It now supplies nothing, as `supply()` already did.
5. **`show_envvar` as a new keyword.** The help-record spec interpreter's envvar item reads `show_envvar` from a new-API keyword as well as from declared attributes, the same lookup the `when` gates use.

Fixes 1 and 2 can change the generated tests of existing specs that have `int` options. The end-of-phase regression (Stage 9) reports the effect. The contracts' committed tests are unchanged, since they are generated files and are never rewritten.

## P3-D14. Blocker B-1 resolved as the prompt directs: new keyword templates at the 8.5.1 pin
Stage 7 builds new features as new keywords at the pin, never at an older pin. Six specs (`specs/click/new-p3/`), all human-authored:

| spec | what it is | rung expected for the reference |
|---|---|---|
| `variadic-min` | `nargs` family; `Argument(min_values=)` | model: no binding covers an Argument keyword |
| `max-value` | interacting: precedence, range validate, format_error, help | model: no binding covers a range keyword |
| `option-hint` | declaration check plus help | binding, or model if it falls through |
| `count-cap` | `count_value` extension plus range validate | ladder |
| `argument-hint` | help on Argument | model: no binding covers Argument help |
| `argument-envvar-help` | envvar display on Argument | model: no binding covers Argument help |

Every keyword is novel: absent from the pin and from every upstream commit after it (`evidence/07-novelty.txt`). The changed-line duplicate score is measured on each built reference before `task build`.

A limitation found on the way: the plain (keyword-less) feature keeps `transform` ops, so a keyword-gated transform cannot be expressed. No Stage 7 spec uses one.

## P3-D15. A line the model wrote itself is not a leak
In the format-2 Stage 2 run, 271effb3's round-2 prompt was refused. The model's own round-1 edit had added `def get_help_spec(self, ctx: Context) -> str:`, the obvious signature for the API the spec names, and also C's line. Round 2 showed that edited source back.

The check now ignores a hit that occurs in the model's own earlier answers. The leak check guards what the harness sends, not what the model produced. The overlap with upstream is still measured on the accepted patch (contamination), so such a line still counts there. 271effb3 was re-run alone.

## P3-D16. Measured: the model is not deterministic on long prompts; the repeated-prompt guard is kept, as a known bias
Stage 0's tiny prompt repeated byte for byte. Stage 1's reproducibility check, on 5 specs each run twice from scratch, gave identical accepted patches for only **2/5** (`evidence/01/reproducibility.json`):
- on 1b0e19f5, the two runs sent a byte-identical prompt and received different patches;
- on 8967b81b, the same first prompt was rejected in one run and accepted in the other.

So temperature 0 plus a fixed seed does not make this server deterministic for prompts of about 20,000 tokens. Likely causes are batched GPU inference and the server being shared: the hackathon may use it, and this phase ran two processes in turn.

Consequence for P3-D7: a repeated prompt may get a different answer, so stopping on one can end a loop early. The guard is kept, because without it a stuck loop spends every remaining round. Its effect is a known downward bias on acceptance, reported in the results: the number of runs that stopped on a repeated prompt is counted per stage.

The conservative alternative, sending repeated prompts anyway, would cost up to 2 more calls per stuck spec with an unmeasured gain.

## P3-D17. An empty binding patch falls through to the model; two Stage 6 fixes
- **Ladder.** When every op is native at the parent, the binding search "accepts" an empty patch, which the replay then discards as no-binding-for-difference. In Stage 4 this kept the model from ever being called on d314f45b. An empty patch is not a resolution, so the ladder now falls through to the model rung. d314f45b was re-run.
- **Instruction example.** An argument with an envvar has no option strings, and the example's envvar line indexed them, so it crashed on the first Stage 6 spec. The argument's name is used instead.
- **3d3ea9c6 spec (dev).** It was narrowed after its first replay showed it was not faithful (4 tests fail at C). It is now its variadic-envvar half. The nargs > 1 count check is listed as `unexpressed`, with the reason: at that commit no fixture declaration keeps every invocation inside the IR. A tuple default makes click infer a composite type, and no default raises whenever no value is given.

## P3-D18. Context anchors for capabilities that live in the parser
`d314f45b`'s model answer tried to edit `src/click/parser.py`, which was not in its context, and was rejected as malformed. The changes of `3d3ea9c6` and `83af9bb5` (variadic arguments and their envvar) also sit in the parser.

The anchor table maps op kinds to `core.py` functions. `nargs` is a parameter attribute rather than an op, and optional-value flags are parsed in the parser, so neither reached the parser. The context hook now adds the parser's `Argument.process` / `Option.process` (the 8.0 names and the pin's `_Argument` / `_Option`) for any parameter with `nargs != 1`, plus `Parameter.process_value` and `Argument.__init__`. It also adds the parser's option matching for `activate`.

This is deterministic adapter knowledge of where a capability lives, not a binding: no code is written for the model. The three specs were re-run after Stage 7, and their first runs are kept (`04/replay-p3d17/`, `06/replay-first/`).

## P3-D19. An edit that leaves a Python file unparseable is rejected, not kept
Stage 3 (task `envvar-first`) and Stage 7 (`argument-envvar-help`) crashed the same way. A model edit applied cleanly but left `core.py` unparseable: `def get_help_record(...) -> tuple[str, str] -> tuple[str, str]:` in one case, an `elif` with no body in the other. The loop kept the broken file as the next round's source, the context selector parses that source, and so the run stopped with a traceback. The tests could only have reported an import error anyway.

After the edits apply, every changed `.py` file is now parsed. If one does not parse, the round's outcome is `does not parse`. The file is not kept, and the next prompt shows the unchanged source and the parser's message (path, line, message). That message comes from the model's own edit, not from the commit, its tests or the spec interpreter.

Finished records are unaffected. Before this fix, a broken edit either crashed the next round or, in the last round, was recorded as "tests failed", which is still true.
- **Stage 3:** resumed after the fix; the mutants finished before it keep their records.
- **Stage 7:** the two crashed specs are retried under this fix (retry 1).

## P3-D20. Say when an answer was cut off at the output cap
96 of the first 438 calls stopped at the 6,000-token output cap: 75 in a repetition loop (one line repeated 20 or more times), the rest reasoning in prose. Every one of them fails the strict parse ("unterminated edit block"). Raising the cap would not help: a loop fills any cap, and prose is rejected anyway.

The model was told only "unterminated edit block", so it could not tell that it had run out of room. When a rejected answer stopped at the cap, the record now marks it `cut_at_output_cap`, and the feedback adds one sentence: the answer was cut off at the output limit; answer with the edit blocks only, with no reasoning, no repeated blocks and small SEARCH texts.

This is format feedback. It holds no information about the expected answer. It changes the prompt only in a round after a capped answer.
- **Stage 2:** measured without it.
- **Stage 3:** the mutants after the resume point have it.
- **Stage 7:** retries have it.

## P3-D21. The possibly-recalled flag applies to every encodable patch, whatever its rung
The Stage 4 target counts encodable binding-class commits "excluding possibly-recalled". 985ca165 is encodable through a deterministic binding written by hand in Phase 2 Stage 5, after that commit was seen. Its added lines overlap upstream at 1.0. The flag was defined with model recall in mind, but a hand binding written to reproduce a seen commit is the same kind of recall. The conservative reading excludes it. Stage 4 reports both counts: 3/5 encodable and 2/5 excluding possibly-recalled.

## P3-D22. The test renderer names an argument the way click 8 does in "Invalid value for …"
In Stage 7 retry 1, the model's `variadic-min` patch failed only on the expected error line:
- the renderer expected `Invalid value for 'FILES'`;
- click 8.5.1 prints `Invalid value for '[FILES]...'`.

Click 8's `Argument.get_error_hint` quotes the argument's usage metavar. That is its upper-cased name (or its `metavar`), bracketed when it is not required, with `...` when `nargs != 1`. The renderer used the upper-cased name for every argument, which was a spec-interpreter fault. No earlier spec had a bad-parameter error on an argument, so no earlier contract or replay changes.

The renderer (`tests_render._argument_hint`) now follows click 8. The four cases (variadic, required, defaulted, `nargs=2`) were checked against click at the pin by running it, and a unit test pins them. Click 7's double-quoted form is not modelled, because no spec needs it. The same function feeds the tests, the instruction's examples and the counterexample text, so all three change together.

## P3-D23. The mutant-patch prompt names the rule that changes (Stage 7 retry 2 on)
In Stage 3 and Stage 7 the model was told only that the mutated spec "differs from the previous one in one rule". It was not told which rule. Several answers began "Wait, I see the current source already has the logic …". The model cannot see the original spec, so it cannot locate the change.

The prompt now adds `The rule that changes: <breaks>`. `breaks` is the mutant's own one-line description, written by the deterministic mutation operator, for example "Help record omits the attr hint item". It describes the wrong behaviour, not the code. It is spec-level information about a synthetic task, with no commit to leak.

With no description, the prompt is byte-identical to before. So Stage 3's records stand; they were measured without it. Stage 7 retry 2 has it.

## P3-D24. Core modules name no repository (P1-D15, P2-D16), fixed in Stage 9
Checked before the final suite run, `tests/unit/test_contracts.py::test_core_never_mentions_a_specific_repository` failed on one Phase 3 comment in `synth/replay.py` (P3-D10's example, a click decorator line). The comment now reads "a command decorator line". This is a comment-only change with no logic change, so the regression run on e1f0b4d stands. The test was not touched.

The full-suite run that was already under way when this was found is kept as `evidence/09-full-pytest-attempt1.txt` (607 passed, 2 skipped, 1 xfailed). It straddles the fix, because the naming test read the file after the commit. The clean run on the final tree (3e6c392) is `evidence/09-full-pytest.txt`: 607 passed, 2 skipped, 1 xfailed.

## P3-D25. Stage 3 re-measured with P3-D23 (kept beside the first measurement)
P3-D23 was found in Stage 7. With it, all 4 Argument mutant patches were accepted in 1 round, where before it each spec had failed on one. Stage 3's 26.5% was measured without it.

The Stage 3 target is a property of the pipeline, so the conservative course is the one taken for edit format 2 (P3-D12): re-run the same 83 task mutants with the same 3-round cap and checks, and report both measurements side by side.
- **Output:** `03/tasks-d23/`, produced by `p3_mutants.py tasks ... --with-change`.
- **Records:** each record has `with_change: true`.
- **Unchanged:** the first measurement (`03/tasks/`).

This needs at most about 200 of the 232 calls left, and no later stage needs the model. If the budget runs out, the partial run is reported as partial.

**Outcome: not run.** Before the re-run started, a new research brief (Wave 1) arrived. It expects to share the same local model server, one request at a time, and it uses agent runs. This phase's model lock is per worktree, so a 200-call re-run here could not coordinate with it. The conservative course is to make no further model calls in Phase 3. The script flag stays committed, and the re-measure is listed in PHASE3_RESULTS as Phase 4 advice.
