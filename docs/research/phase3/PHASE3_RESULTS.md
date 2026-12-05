# Research Phase 3: results (a model writes the code; code decides correctness)

Branch `research/phase3` (from `research/phase2` tip 2a6c244), worktree `../repoforge-research-p2`. Only code-writing moved to the model rung. The spec, the spec interpreter, the tests, the instruction and the mutant semantics stay deterministic. Every model patch was accepted or rejected only by running code; the model was never asked whether anything is correct.

**Model and calls:**
- **Model:** one local model, `gemma4:26b` (Ollama), through the hackathon's drafting client (P3-D1).
- **Settings:** temperature 0, seed 20261201, one request at a time.
- **Calls:** 568 of the 800-call budget (`evidence/model-calls.jsonl`). No cloud model was called.

## Headline
| | result | target |
|---|---|---|
| **Stage 2: calibration, model only, 27 dev specs** | **10/27 accepted by the spec tests (37%)**, all 10 encodable; 9/27 excluding the one possibly-recalled (a revert) | at least 70%: **missed** |
| **Stage 4: binding-gap benchmark, the 5 Phase 2 binding-class commits** | **3/5 encodable; 2/5 excluding possibly-recalled**. Both of those patches were written by the model, closing gaps Phase 2 left open | at least 3: **missed** |
| **Stage 7: factory case, 6 new human-authored specs at 8.5.1** | **3/6 ACCEPTED by Harbor**. Two of them (argument-hint, argument-envvar-help) have a model-written reference *and* model-written wrong patches; 8/8 earlier tasks re-validated ACCEPTED | at least 5/6: **missed** |
| Stage 3: model-written mutant patches | 22/83 task mutants (26.5%), 0/10 dev; deterministic patches 58/83 | at least 90%: **missed** |

In one paragraph: the code rung works as a rung, but not yet as a replacement for bindings.
- **What it does:** it turns binding gaps into encodable commits (32eec714, f1a41de4, e389b5ee), and it builds validated tasks whose code no binding covers (help on `Argument`). Code accepts or rejects every patch: replay criteria, Harbor's oracle, nop and wrong patches.
- **Where it works:** local edits, such as one condition, a help item or an error template, accepted in 1–3 rounds.
- **Where it fails:** coordinated multi-site edits (the golden tasks; source-precedence flips, 1 of 19 mutants), parser-level changes (variadic arguments), and the answer format itself. 22% of calls ran into the output cap, mostly in repetition loops.
- **Cost:** about 6.6–26 local calls per accepted patch or task.
- **Reproducibility:** acceptance is reproducible; *which* correct patch the model writes is not (2/5 byte-identical, P3-D16).

## Determinism, split in two
1. **The deterministic rungs are reproducible, and Phase 3 left them unchanged** (`evidence/09-regression.md`):
   - calibration 172/172;
   - golden hand tests 27/27 and 27/29, as in Phase 2;
   - the 35 dev replays give identical verdicts to Stage 0 (27 encodable / 5 faithful-only / 3 not-yet);
   - 73 of 78 Phase 0–1 mutant outcomes are identical; the 5 that differ are all in option-example, from P3-D13's extra numeric samples, and one previously-equivalent mutant is now killed;
   - the Phase 2 extension tasks are identical.

   The model check on a tiny prompt was byte-identical.
2. **The model rung is not reproducible patch-for-patch** (`evidence/01-code-rung.md`).
   - On 5 accepted specs, each run twice from scratch, all 10 runs were accepted. Only 2/5 produced the identical patch, even when the first prompt was byte-identical: temperature 0 and a fixed seed do not fix the server's output on about 20,000-token prompts.
   - The artefact that counts is therefore the committed patch with its provenance: the model, the seed, each round's prompt SHA-256, rounds, calls and tokens (`contract.toml`: `reference_provenance`, `wrong_patches_provenance`, `llm_*`). It is not a re-generation.
   - The repeated-prompt guard (P3-D7) assumes determinism, so it is a known downward bias on every rate here.

## Stage by stage
| stage | status | result | evidence |
|---|---|---|---|
| 0 setup | done | suite 535/2/1; 27 encodable baseline; model check byte-identical | `00-setup.txt`, `00-model.json` |
| 1 code rung | done | `synth/llm_patch.py`, `synth/model.py`, `synth/llm_mutant.py`, click hooks, ladder; 29 unit tests; reproducibility 2/5 | `01-code-rung.md` |
| 2 calibration | done | format 2: 10/27 (format 1: 12/27, 9 encodable); golden 0/2 | `02-calibration.md` |
| 3 mutant patches | done | tasks 22/83, dev 0/10; deterministic 58/83; either 61/83 | `03-mutants.md` |
| 4 binding gap | done | 3/5; 2/5 excluding possibly-recalled | `04-binding-gap.md`, `benchmark.json` |
| 5 B4 | **skipped** | 4 fresh in-scope commits, fewer than the 5 required | `05-b4.md`, `BLOCKERS.md` S-1 |
| 6 families | done | `nargs`/variadic and option-string checks in the IR; 5/5 faithful, 1/5 encodable | `06-families.md` |
| 7 factory | done | 3/6 ACCEPTED after 2 retries; 8/8 re-validated | `07-factory.md` |
| 8 agent pilot | **skipped** | no agent runner for the local model | `08-agent-pilot.md`, `BLOCKERS.md` S-2 |
| 9 wrap-up | done | regression identical; full suite 607 passed / 2 skipped / 1 xfailed with no model endpoint | `09-regression.md`, `09-full-pytest.txt` |

### Calibration (Stage 2)
The model alone wrote patches for the 27 dev specs, with at most 4 counterexample rounds.
- **Format 2:** 10 accepted by the spec tests, all encodable (f2p passes, no regressions).
- **Format 1:** 12 accepted, 9 encodable; 3 had parent-suite regressions that only the parent suite caught.
- **Either run:** 13.

Unaccepted runs: 11 used all 4 rounds, 6 stopped on a repeated prompt. Round outcomes: tests failed 20, malformed 22, did not apply 14. The golden tasks (3–4 coordinated sites each) failed in both formats.

### Mutants (Stage 3)
- **Model:** strong on shift-boundary (3/4), widen-sources (3/3), alter-grammar (4/6) and alter-help-template (4/5). It never manages narrow-sources (0/6) or drop-help-fragment (0/5), and rarely flip-precedence (1/19).
- **Where it adds coverage:** 3 mutants with an accepted model patch where no deterministic patch was accepted (option-example's two help templates; one env-presence activation flip).
- **Missing information:** the prompt never named the rule that changes. In Stage 7 that one line (P3-D23) took all 4 Argument mutant patches from failing to 1-round accepts. A Stage 3 re-measure with it (P3-D25) was prepared but not run (see Surprises 4 and P3-D25).

### Benchmark (Stage 4), with and without possibly-recalled
| commit | verdict | rung | overlap |
|---|---|---|---|
| 32eec714 | encodable | llm, 1 round | 0.333 |
| f1a41de4 | encodable | llm, 3 rounds | 0.2 |
| 985ca165 | encodable | deterministic (hand binding written after seeing the commit) | 1.0, **possibly-recalled** (P3-D21) |
| 94cc293e, d314f45b, 9caedb92 | faithful-only | unresolved | – |
| 81930b58 | not-yet (version gap) | unresolved | – |

### Families (Stage 6)
Two families met the stopping rule (at least 2 dev commits each), with no hand bindings:
- **`nargs` / variadic** (era rules `variadic_env`, `nargs_unset_default`, `nargs_check`, `nargs_message`; new era 8.0.1): 3 commits;
- **option-string checks** (`decls_rule`): 2 commits.

All 5 are faithful. On the code side, e389b5ee is encodable (model, 1 round). 25a88794's model patch passed the spec tests but regressed 3 parent tests: it changed unset `nargs` defaults globally, including prompts. Variadic arguments need parser edits, which the model did not land.

### Factory (Stage 7)
| spec | reference rung | wrong patches | verdict |
|---|---|---|---|
| option-hint (declaration plus help) | search | llm 2, search 2, deterministic 1 | **ACCEPTED** |
| argument-hint (no binding covers it) | llm | llm 2 | **ACCEPTED** (retry 2) |
| argument-envvar-help (no binding covers it) | llm | llm 2 | **ACCEPTED** (retry 2) |
| variadic-min (`nargs`) | llm | 1 of 5 | no contract |
| max-value (3+ op families) | none | – | no contract |
| count-cap | none | – | no contract |

Duplicate scores (changed-line D7): 0.0 for option-hint; 0.161 between the two Argument tasks.

Re-validation of the 8 earlier tasks: 8/8 ACCEPTED.

The retries fixed causes, never evidence:
- P3-D19: an unparseable edit is rejected, not kept;
- P3-D20: an answer cut at the output cap is named;
- P3-D22: a spec-interpreter fault in the argument error hint, found by the model's patch;
- P3-D23: the changed rule is named in the mutant prompt.

## Cost per accepted patch and task
| | calls | tokens in / out | per accepted |
|---|---|---|---|
| Stage 2 (format 2, 27 specs) | 66 | 1,133,758 / 130,557 | 6.6 calls per accepted patch |
| Stage 3 tasks (format 2) | 195 | 3,848,227 / 429,035 | 8.9 per accepted wrong patch |
| Stage 4 | 21 | 333,948 / 34,201 | 10.5 per model-written encodable patch |
| Stage 6 | 20 | 344,274 / 26,380 | 20 per encodable patch (10 per spec-test-accepted) |
| Stage 7 (all tries) | 79 | 1,400,018 / 144,721 | **26.3 per ACCEPTED task** |
| **phase total** | **568** | **10,504,508 / 1,110,560** | 8,759 s (2.4 h) of model time; $0 (local) |

The per-stage totals in the call log also include format-1 runs, golden tasks, re-runs and the reproducibility runs. One call failed with an infrastructure error.

## Surprises
1. **The answer format is the first bottleneck, not the code.** With thinking off, the model still reasons in its answer ("Wait, I see …"). 96 of 438 calls by mid-phase hit the 6,000-token cap, 75 of them in a repetition loop.
2. **Temperature 0 and a fixed seed are not deterministic on long prompts.** That changes what "reproducible" can mean for an `llm` artefact (P3-D16).
3. **The model found a spec-interpreter bug.** Its variadic-min patch was right, and the expected error text was wrong (P3-D22). Code-decides-correctness worked in both directions.
4. **One line of spec delta mattered more than rounds.** Naming the changed rule turned failing mutant patches into first-round accepts (P3-D23).
5. **The leak check needs to know about the model's own text** (P3-D15). Otherwise it refuses the model's earlier answers.

## Limitations
- One local model (26B) and one run per spec. Given P3-D16, every rate is a sample, and the repeated-prompt guard biases it down.
- Stage 3's rate was measured without P3-D23, and its re-measure (P3-D25) was not run.
- Stage 2's dev specs were written in Phases 1–2 with the diff open. The leak check and the overlap measure bound what the model could copy, but the specs themselves are not blind.
- The contamination measure is line overlap only. A model can recall a commit's logic in different lines.
- Stages 5 and 8 were skipped by their conditions.

## Advice for Phase 4
1. **Fix the answer channel before the model.** Use the server's structured output, or a thinking mode with a separate answer, plus a loop detector that stops a repeating stream early. Today a quarter of the calls are lost to format.
2. **Give the model the delta.** Name the changed rule in mutant prompts (P3-D23) and re-measure Stage 3. For references, render the spec's rules as a per-site checklist.
3. **Multi-site edits.** Ask for one anchor per round, with the anchor list from the binding table, rather than one answer for all sites.
4. **Repeat sampling instead of the repeated-prompt guard,** with a call cap. P3-D16 shows that re-asking is not a waste.
5. **Bring an agent runner (Stage 8)** before scaling the factory, so that task difficulty is measured, not only validity.

## Targets
| target | result |
|---|---|
| Stage 2: at least 70% spec-test-accepted | 37%: missed |
| Stage 3: at least 90% of mutants | 26.5% (tasks), 0% (dev): missed |
| Stage 4: at least 3 binding-class commits encodable, excluding possibly-recalled | 2: missed |
| Stage 7: at least 5/6 ACCEPTED | 3/6: missed |
| Re-validation of the 8 earlier tasks | 8/8 ACCEPTED: met |
| Full suite passes without a model endpoint | **607 passed, 2 skipped, 1 xfailed** on 3e6c392 (`09-full-pytest.txt`): met |
