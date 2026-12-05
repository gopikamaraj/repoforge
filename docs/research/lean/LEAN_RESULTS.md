# Lean verification of the IR: results

Branch `research/lean` (from `research/phase4`), worktree `repoforge-lean`. Nothing was pushed or merged.

**Pitch claim:** "Lean proves the rules, the test answers and the wrong solutions; Harbor checks click's code against them." The details:
- Lean's kernel checks every expected test answer of 12 tasks, proves each shipped wrong solution differs from the spec, and proves 7 general laws of the operations.
- Lean proves nothing about click's Python code.

## Targets

| Measure | Target | Result | Met |
|---|---|---|---|
| Pilot `max-uses` fully certified (cases + mutants, standard axioms only) | yes | 64/64 certificates (15 cases, 3 guards, 40 differential rows, 4 wrong patches, 2 reachability); axioms `propext`, `Classical.choice`, `Quot.sound` | **yes** |
| Accepted tasks fully certified (cases + mutants) | ≥ 6 of 11 | **9 of 11**; the other 2 are partial (extension ops, out of scope) | **yes** |
| Case certificates checked | 100% of derived cases for certified tasks | 100%: every invocation, guard, differential, declaration and help test of the committed test modules, for all 12 certified tasks | **yes** |
| Laws proved (∀, standard axioms) | ≥ 4 of 7 | **7 of 7** | **yes** |
| Interpreter cross-check after fixes | 0 disagreements on all derived cases + ≥ 1,000 random inputs per certified task | **0 disagreements** on 15 tasks: every committed test, plus 1,016 to 2,000 seeded random inputs per task (see Cross-check) | **yes** |
| Generator determinism | byte-identical on regeneration | 32 files (15 Lean modules, the registry, 16 manifests) byte-identical over two full regenerate-and-check runs | **yes** |
| `sorry` / `admit` / `native_decide` / new axioms in certified code | 0 | 0 (scanned in every Lean source; every certificate's `#print axioms` checked) | **yes** |
| Harbor packages changed | 0 | 0. A session with Lean on and one with Lean off give byte-identical contracts (9 files) and packages: 14 of 15 files identical, and `repoforge-build.json` differs only in build ids, timestamps, image ids, durations and log paths | **yes** |

Stage 7 (Lean in place of the spec interpreter, `--oracle lean`) was optional and was **not done**.

## Toolchain

- **Lean 4.36.0** (`leanprover/lean4:v4.36.0`, commit 611c117), core only: no Mathlib, no Batteries. The version is pinned in `lean/lean-toolchain`.
- **Install:** elan, through the official `elan-init.ps1`, after the owner's approval. Its last step, renaming the unpacked toolchain folder, failed on Windows with "Access is denied"; the rename was retried by hand and succeeded.
- **`lake build` (the whole library):** 93 s from clean (`lake clean && lake build`: semantics, 7 law files and 15 task modules with every certificate), then 12 s more for `rfeval`.
- **Check time per task** (each certificate decided by the kernel, plus `#print axioms` for all): 2–15 s (`summary.json`, `check_seconds`).

## Operation coverage

| Catalogue op | Lean definition | Laws proved | Tasks using it (of the 16 looked at) |
|---|---|---|---|
| `read_source` | `Ops/ReadSource.lean`: `tokenize`, `rawCli`, `rawEnv`, `rawConfig`, `rawDefault`, `activation` | (through L2) | 15 |
| `resolve_precedence` | `Ops/Precedence.lean`: `orderOf`, `firstWith`, `resolve` | **L2** first with data; falls back to the default | 11 |
| `parse` (`list_with_separator`, `key_value`) | `Ops/Process.lean`: `splitList`, `parseKV` | **L6** key=value round trip | key-value |
| `validate` (`one_of`, `length`, `required`, `regex`, `range`) | `Ops/Process.lean`: `validateOne`, `checkRequired` | **L7** idempotent | max-uses, option-example, variadic-min, value-pattern, count-cap |
| `conflict` | `Ops/Checks.lean`: `conflict` | **L1** symmetric | conflicts-with |
| `require_together` | `Ops/Checks.lean`: `requireTogether` | **L4** all or none | all-or-none |
| `accumulate` | `Ops/Process.lean`: `accumulate`, `usesOf` | **L3** never above the maximum | max-uses |
| `format_error` | `Ops/Common.lean`: `failWith` (template id plus structured arguments) | – | 7 |
| `record_state` | no effect on an outcome (sources are always part of it) | – | key-value |
| `activate` | `Ops/ReadSource.lean`: `activation`, `envRule` | – | env-presence |
| `declare_check` | `Ops/Declare.lean`: `declare` | – | env-presence, envvar-first, option-hint |
| `help_fragment` | `Ops/Help.lean`: `helpRecord` (the structured record, not the page) | – | argument-envvar-help, argument-hint, option-example, option-hint, count-range |
| `merge` | `Ops/Merge.lean`: `arbitrate` (not used by `eval`) | **L5** unset is the identity; by source never less explicit | none |
| `parse` (`number_with_units`), `transform`, `help_option`, `prompt` | not modelled | – | duration (`number_with_units`) |
| `extension` (`count_value`, `callable_default`) | out of scope | – | count-range, default-context, count-cap |

## Per task (`lean/certificates/summary.json`)

| Task | Set | Status | Test cases certified | Wrong patches certified | Equivalent mutants (bounded) | Reachable rules | Laws | Axioms | Cross-check | Check s |
|---|---|---|---|---|---|---|---|---|---|---|
| all-or-none | 11 accepted | **certified** | 69/69 | 4/4 | 0 | 2 | L4 | standard only | 0 disagreements on 2,069 | 5 |
| argument-envvar-help | 11 accepted | **certified** | 42/42 | 2/2 | 0 | 1 | – | standard only | 0 on 1,104 | 4 |
| argument-hint | 11 accepted | **certified** | 18/18 | 2/2 | 0 | 1 | – | standard only | 0 on 1,032 | 2 |
| count-range | 11 accepted | **partial** | 59/68 | 0/2 | 0 | 0 | – | standard only | 0 on 1,123 | 5 |
| default-context | 11 accepted | **partial** | 9/67 | 0/2 | 0 | 0 | L2 | standard only | 0 on 2,067 | 2 |
| env-presence | 11 accepted | **certified** | 66/66 | 2/2 | 4 | 3 | L2 | standard only | 0 on 2,063 | 10 |
| envvar-first | 11 accepted | **certified** | 63/63 | 2/2 | 0 | 2 | L2 | standard only | 0 on 2,060 | 4 |
| key-value | 11 accepted | **certified** | 64/64 | 4/4 | 1 | 2 | L2, L6 | standard only | 0 on 2,064 | 5 |
| max-uses | 11 accepted | **certified** | 58/58 | 4/4 | 0 | 2 | L2, L3, L7 | standard only | 0 on 2,058 | 3 |
| option-example | 11 accepted | **certified** | 77/77 | 4/4 | 0 | 4 | L2, L7 | standard only | 0 on 2,065 | 15 |
| option-hint | 11 accepted | **certified** | 48/48 | 4/4 | 0 | 3 | – | standard only | 0 on 2,040 | 4 |
| conflicts-with | Phase 4 | **certified** | 91/91 | 4/4 | 0 | 2 | L1, L2 | standard only | 0 on 2,091 | 12 |
| duration | Phase 4 | **uncertified** | 0/81 | 0/4 | – | – | – | – | – | – |
| variadic-min | Phase 5 (6944c5d) | **certified** | 56/56 | 4/4 | 0 | 1 | L2, L7 | standard only | 0 on 1,718 | 4 |
| value-pattern | Phase 5 (6944c5d) | **certified** | 52/52 | 2/2 | 0 | 1 | L2, L7 | standard only | 0 on 2,052 | 5 |
| count-cap | Phase 5 (6944c5d) | **partial** | 58/60 | 0/2 | 0 | 0 | L2, L7 | standard only | 0 on 1,076 | 4 |

**What the columns count:**
- **Test cases:** every test of the committed module with its own expected value: invocation, guard, differential row, declaration and help record. A help test on a directly built parameter asserts the same record as its context test and is covered by that test's certificate.
- **Wrong patches:** the contract's shipped wrong patches.
- **Reachable rules:** rule-bearing nodes for which a certificate proves that dropping the node changes what a test observes. No rule-bearing node was found dead.

**Why the rest are not fully certified:**
- **count-range, default-context, count-cap:** their extension ops are out of scope. They are certified on the spec without those ops, and only for the tests whose outcome the extension does not change, per the Python interpreter:
  - 11 of count-range's tests depend on the extension, 9 of them help records;
  - 58 of default-context's do (the callable defaults supply almost every value);
  - 2 of count-cap's do.

  Their wrong patches are not certified.
- **duration:** its `number_with_units` grammar is not modelled.

## Laws (`lean/RepoForgeIR/Laws/`)

All seven are proved for all inputs, with only standard axioms (`#print axioms`: a subset of `propext`, `Classical.choice`, `Quot.sound`). They are stated about the op-level definitions that the certificates evaluate.

| # | Law | Theorem(s) |
|---|---|---|
| 1 | A symmetric `conflict` gives the same violations whichever order its two parameters are given in | `conflict_symmetric` |
| 2 | `resolve_precedence` picks a source that has data and every source ranked above it has none; when only the default has data, the result is the default's | `precedence_first_with_data`, `precedence_falls_back_to_default` |
| 3 | `accumulate` with a maximum never lets a count above it through (inclusive), or at it (exclusive) | `accumulate_never_above_max`, `accumulate_exclusive_below_max` |
| 4 | `require_together` reports nothing exactly when all or none of the group are given | `requireTogether_all_or_none` |
| 5 | `merge` into an unset destination is the identity, and by source the kept value is never less explicit | `merge_unset_identity`, `merge_bySource_monotone` |
| 6 | A key=value pair, formatted as `key ++ sep ++ value` and parsed back, gives the same pair when the key matches the pattern and does not contain the one-character separator; for the default pattern and `=`, a matching key never contains `=` | `keyValue_round_trip`, `keyValue_round_trip_strip`, `defaultKey_has_no_eq`, `keyValue_round_trip_default` |
| 7 | Validating twice is validating once | `validate_idempotent` |

**None was left "stated, not proved".**

Law 5 is proved on a `merge` definition that `eval` does not use, since no task uses `merge` (LN-D15).

## Cross-check findings (the most important part)

### 1. The two interpreters agree everywhere: 0 disagreements

`repoforge lean crosscheck` runs the Lean interpreter (`lake exe rfeval`) and the Python interpreter on the same inputs and compares the structured outcomes exactly. It covers 15 tasks. The inputs are:
- every invocation test and guard of the committed test module;
- the deriver's seeded random generator (seed 20261201, up to 1,000 inputs);
- a wider seeded generator (seed 20261202, 1,000 inputs: arbitrary texts, flag words, `--x=v`, typed default-map values).

The deriver's generator finds fewer than 1,000 distinct inputs for five tasks: argument-hint and count-cap 16, argument-envvar-help and count-range 64, variadic-min 662. The wider generator brings every task to at least 1,016 random inputs. The reports are in `lean/crosscheck/<task>.json`.

**No Python interpreter bug was found, so no accepted task's tests are affected and no Harbor re-validation was needed.**

What this shows depends on how independent the Lean interpreter is. It was written from the IR documents, but many details were decided by reading the Python interpreter (LN-D23). That reading follows the Python interpreter's own semantics, so agreement is weaker evidence of correctness than agreement between two fully independent implementations would be.

### 2. Disagreements found along the way, and which side was wrong

| Found by | What | Wrong side | Fix | Accepted tasks affected |
|---|---|---|---|---|
| A case certificate that failed (option-example `case_c025`) | For guard tests (run on the plain fixture), the generator numbered the failing op and template against the full spec instead of the plain fixture | the **generator** (Python → Lean translation) | the guard expectation is now translated against the plain fixture | none |
| Certifying the deriver's current cases | option-example's committed tests were derived by an older deriver: **0 of 25** committed invocation cases appear among the current deriver's 31 (the other 15 tasks match exactly) | not a semantics error: **drift** between the shipped tests and today's deriver | certificates read the committed test modules (LN-D18) | option-example's tests are older than its spec's current derivation; they still match the interpreter exactly |
| A cross-check failure through the CLI | `stepper.capture._git` decoded git output with the Windows code page and crashed on the Lean files' non-ASCII characters | **trace capture** (tooling) | UTF-8 decoding (LN-D25) | none |

### 3. Wrong patches against their evidence

For each shipped wrong patch, the generator computes, from the spec mutant and the Python interpreter, which committed tests should fail. It then compares that set with the tests that actually failed for the patch:
- **max-uses:** Harbor's per-test results for 3 wrong patches, from the 29 Nov live run, plus the pipeline Docker run for the 4th.
- **every other task:** the pipeline's Docker runs.

**Results:**
- **36 of 38 wrong patches match exactly.** The tests that failed are exactly the tests the spec mutant predicts.
- **2 patches fail more tests than their spec mutant predicts:** option-example `m2-flip-precedence-user-src` and conflicts-with `m1-flip-precedence-json-src`.
  - **Why:** the compiled code gates the flipped precedence on the new keyword. For option-example that keyword is `example`, which `timeout`, `user` and `mode` all carry. So the patch flips precedence for several parameters, while the spec mutant flips only one.
  - **Effect:** every failure the mutant predicts did happen; the extra failures are on other parameters. Harbor rejects these patches correctly.
  - **What the certificate covers:** the spec mutant, not the patch's wider effect.

The witness each mutant certificate uses is a test that the evidence shows failed for the patch.

## What is and is not proved

**Proved by Lean's kernel:**
- **Test answers:** for 12 tasks, every test of the committed test module has the expected outcome that the Lean interpreter computes. That covers 704 test cases: invocations, guards, differential rows, declaration verdicts and help records. The Python interpreter computed the same values, and they render to exactly what each test asserts.
- **Partial tasks:** for 3 more tasks (count-range, default-context, count-cap), the same holds for 126 test cases, on the spec without its extension ops.
- **Wrong solutions:** for each of the 38 shipped wrong solutions of those 12 tasks, the spec mutant gives a different observable outcome from the spec on a test that the evidence shows caught it.
- **Bounded equivalence:** for 5 mutants the pipeline drops as equivalent (env-presence 4, key-value 1), the mutant and the spec agree on every invocation test, declaration and help case of the module. This is bounded, not a proof for all inputs.
- **No dead rules:** for 24 rule-bearing nodes, dropping the node changes what some test observes.
- **Laws:** the 7 laws above, for all inputs of the op definitions.
- **Axioms:** every one of these uses only `propext`, `Quot.sound` and `Classical.choice`.

**Not proved:**
- Anything about click's Python code. Harbor runs the tests against it; Lean says nothing about it.
- That the Lean semantics are the right semantics for click. They are a second formal reading of the IR documents, partly informed by the Python interpreter.
- That the Python interpreter is correct beyond the checked inputs. Agreement was shown on every committed test plus more than 1,000 random inputs per task, not for all inputs.
- The shipped wrong *patches* as code. The certificates are about their spec mutants, and two patches change more than their mutant does.
- Anything about the extension ops (`count_value`, `callable_default`), the `number_with_units` grammar (duration), `transform`, eager exits (`--help`) or prompts.
- Equivalence of dropped mutants beyond the finite domain of the module's cases.
- The completeness of the tests: that they catch every wrong implementation.

**One-line pitch claim, within these limits:** "For 12 tasks, Lean's kernel checks every test answer and proves every shipped wrong solution differs from the spec, on top of 7 general laws of the IR's operations; Harbor checks click's code against those tests."

## Pipeline integration (Stage 6)

- **The new step:** `certify` sits in the spec-compiled flow between `instruction` and `contract` (after tests and mutants, before build). It certifies the test module and every killed spec mutant, and writes `<evidence>/lean/{<Module>.lean, manifest.json}`. Its record goes into `pipeline.json`, as `lean`, which is the provenance pointer.
- **When it skips:** without Lean, or with `REPOFORGE_LEAN=off`, it skips with reason `lean_missing`. For a spec outside the model it skips with `lean_unmodelled`.
- **When it fails:** a failing certificate fails the step, names the certificate, and the flow goes on.
- **Debug session, max-uses** (`20261129T082952Z-spec_compiled-cb0d28`):
  - every step from `spec` to `contract` passed;
  - `certify` passed with 69 of 69 certificates checked in 8 s, 0 unmodelled, 0 cross-check mismatches.
- **The Harbor package is unchanged:**
  - The same session with `REPOFORGE_LEAN=off` (`…083153Z-…b62030`) produced a byte-identical contract (9 files).
  - Both contracts were built with `repoforge task build`. 14 of 15 package files are byte-identical.
  - `repoforge-build.json` differs only in `build_id`, `built_at`, image ids, durations, log paths and the contract path.
  - Evidence: `docs/research/lean/evidence/stage6-*`.
- **`repoforge sessions verify`** on the certified session: 9 steps, 9 captured, 9 re-runnable, 9 reproducible. `certify` reproduces after its volatile fields, as `contract` does.
- **The pin clone's line endings matter.** A clone with `core.autocrlf=true` made the reference diff rewrite 27,000 lines of line endings. The session above ran on a clone with `core.autocrlf=false`; its reference patch and instruction are byte-identical to the committed ones. `KNOWN_LIMITATIONS.md` records this.

## Verification

- **Offline suite** (`pytest -q -m "not docker and not network"`): **704 passed, 5 skipped, 29 deselected** in 7 min 58 s. 4 skips need target checkouts in `workspace/`; 1 needs a local `.env` ([evidence/pytest-offline.txt](evidence/pytest-offline.txt)). The new tests are in `tests/unit/test_lean_certificates.py` (11).
- **`repoforge lean check`:** all certificates of 15 tasks checked; 0 banned constructs.
- **Negative control:** changing one expected value in a max-uses certificate (a limit of 2 to 3) makes `decide` report the proposition false.

## Commands

```bash
repoforge lean gen <task|contract dir|spec>   # Lean module + manifest (deterministic; no Lean needed)
repoforge lean check [<task>]                 # kernel-check every certificate, #print axioms, fill manifests
repoforge lean certify <task>                 # gen + check
repoforge lean crosscheck [<task>]            # rfeval vs the Python interpreter (tests + seeded random inputs)
repoforge lean summary                        # lean/certificates/summary.json (for the UI)
cd lean && lake build && lake exe rfeval <task> < inputs.json
```

## Next steps

1. **Model `number_with_units`** (duration) and the two extension ops, so the last four tasks can be certified fully.
2. **Stage 7, Lean in place of the spec interpreter:** derive the tests' expected values from `rfeval` and show the packages come out byte-identical.
3. **Raise independence:** have someone who has not read `interpreter.py` re-derive the env/flag rules and builtin conversions from the documents alone, and see whether the cross-check still finds 0 disagreements.
4. **Prove laws about `eval`, not only the op definitions.** For example: swapping the parameters of a symmetric conflict leaves `eval` unchanged.
5. **Regenerate option-example's tests with the current deriver,** or record the deriver version in each contract, so the shipped tests and the deriver cannot drift silently.
6. **Compile wrong patches per parameter where the binding allows,** so a patch changes no more than its spec mutant (option-example m2, conflicts-with m1).
