# Stage 3: dev measurement and fixing

The advisor runs alone, with bindings off, on every dev item of E1–E4. Three rankers answer the same questions under the same budgets: (a) the model, (b) the heuristic and (c) seeded random.

- **Model:** gemma4:26b (local Ollama), temperature 0, seed 20261201, structured output, thinking off, 400 output tokens.
- **Budgets per item:** 25 compiles, 12 questions.
- **Acceptance:**
  - E1/E2: the replay's verdict **encodable**. The patch is compiled onto the commit's parent, then must pass the spec tests, the upstream fail-to-pass tests and the parent suite without regressions (Docker).
  - E3: the oracle (the spec's interpreter-derived tests at the pin). Harbor comes in Stage 4.
  - E4: the mutated spec's tests pass and at least one original test fails.
- **Raw records:**
  - per item: `evidence/03/<ranker>/<set>-<id>.json` (+ `.diff` when accepted), including the full decision log;
  - per set: `evidence/03/<ranker>-<set>-dev.json`;
  - model calls: `evidence/03/model-calls.jsonl`;
  - tables: `scripts/research/p4_table.py 03 <set>`.

## What was fixed on dev, and why (DECISIONS.md P4-D13..D22)

Each fix came from captured decision logs or from the no-model analyses. The runs before each fix are kept.

| Round | Code | E1 dev: model / heuristic / random | Kept in |
|---|---|---|---|
| first fixed controller | P4-D13..D17 | 1/10 (stopped) / 2/18 / 1/18 | `03-preD18/` |
| questions reallocated | + P4-D18 | 1/7 (stopped: D19 found) | `03-D18/` |
| probe | + P4-D19, D20 | 2c70a0c1 accepted, 2cc7244b not | `03-probe/` |
| **final dev** | P4-D13..D22 (tag `p4-locked`) | **6/18 / 2/18 / 0/18** | `03/` |

**The largest failure group in round 1 was the answer budget, not the answers.** Every answer was valid, yet:
- diagnose was asked after every failed check and answered `fill` 8 times out of 8;
- the 12 questions ran out before the search left its first site.

P4-D18 reallocated the questions. P4-D20 made the fill pick a ranking of 3 and stopped blocks from repeating one value. P4-D19 fixed a candidate the generator never listed: `help` + `inspect.cleandoc`, hidden by variable-major fill order.

## Results

| Set (dev items) | Model | Heuristic | Random | Phase 3 (same items) |
|---|---|---|---|---|
| E1 (18): replay encodable | **6** | 2 | 0 | 7 (model writer) |
| E2 (9): replay encodable | 1 | 1 | 0 | 2 (1 model writer, 1 binding) |
| E3 (3): oracle-accepted reference | 0 | 0 | 0 | 0 |
| E4 (23): accepted wrong patch | 2 | 1 | 1 | 3 (model writer) |

**Answer channel:**
- 574 calls over the final dev runs (E1 172, E2 99, E3 36, E4 267);
- **1 invalid answer** (0.17%), retried once and counted;
- **0 output-cap hits**;
- tokens: 915,332 in, 58,043 out;
- model time 27 min, within 2.4 h of wall time for the model chain.

**Model calls in Stage 3:**
- 984 in total: 290 before P4-D18, 103 for P4-D18 (including a stray E2 start from a stopped queue), 17 for the probe, and 574 for the final runs;
- the cap was 1,000.

### E1: model and Phase 3's writer solve different items

| | Items |
|---|---|
| Model only (4) | 00393594, 28082793, 6c4a77ba, 70c673d3 |
| Phase 3 writer only (5) | 2cc7244b, 3d029e03, 61f8101f, 985ca165, bf1e8be9 |
| Both (2) | 2c70a0c1, 8967b81b |
| Union | **11 / 18** |

This supports the Stage 4 ladder, which runs the advisor first and then the writer.

**Questions do the work.**
- 28082793's fix is 133rd in the generator's own order (combination recall), out of the heuristic's reach. The model picked it with its first compile.
- 6c4a77ba's fix is 621st overall and 31st at its site. The model took 1 compile.
- Random answers to the same questions accept nothing (0/18).

**The oracle and the replay disagree once.** 3d029e03's model patch (`cond-and-not range_str` at `Option.get_help_record`) passes the spec's tests but not the upstream fail-to-pass and parent-suite checks. It is counted as a failure.

**Calls per accepted patch:**
- E1: the advisor used 172 calls for 6 accepts (28.7 per patch); Phase 3's writer used 47 for 7 (6.7 per patch). The advisor is worse on this measure.
- Per accepted patch, the advisor used about 43k input tokens against Phase 3's about 120k (Phase 3 prompts carry whole modules).
- Failed items cost the full 12 questions each. That is where the advisor's calls go.

## Failures by cause (model, final dev runs)

The causes come from `evidence/01/exact-*-dev.json` (is the known fix a candidate?), combination recall (does any candidate pass?) and the decision logs.

| Cause | E1 | E2 | E3 | E4 | Items |
|---|---|---|---|---|---|
| Fix spans files or sites (no single candidate) | 3 | 5 | 3 | – | 0b7a9acc, 607316f9, 985ca165; 94cc293e, 9caedb92, b64ea071, d314f45b, 985ca165; conflicts-with, duration, max-value |
| Candidate kind missing (template or grammar) | 5 | 3 | – | 14 | 271effb3, 4271fe28, 61f8101f, aa6f3601, b36e3ede; 25a88794, 7de47088, 83af9bb5; E4: 10 flip-precedence and 4 flip-activate-env mutants (reordering or re-keying the sources is no template) |
| Generated, ranked too low | 3 | – | – | – | 047adef2 (an alternative passes at order 205), 2cc7244b (an alternative passed at order 84 before P4-D19), bf1e8be9 (its fix is 1,652nd at its site) |
| Not determined | – | – | – | 7 | E4 drop-validate, alter-help-template, drop-declare-check and alter-error-field mutants: there is no known wrong patch to compare with, so whether a candidate exists is unknown |
| Oracle accepted, replay rejected | 1 | – | – | – | 3d029e03 |
| Diagnose wrong | not separable | | | | 102 diagnoses: 87 `fill`, 15 `site`, 0 `template`. Exhaustion hides whether another answer would have reached a passing candidate within the budget |

Question mix over the final dev runs: 53 locate, 145 template, 273 fill, 102 diagnose (573 questions). Fill questions are the largest share, as P4-D18 intended; before P4-D18, diagnose was the largest.

**The largest group is "candidate kind missing" plus "fix spans sites".** Neither can be fixed by better answers. Both need new candidate kinds:
- multi-site stacking of partial edits;
- class-level and module-level definitions;
- statement reordering for precedence.

Those are the next phase's work (PHASE4_RESULTS.md). Within the existing kinds, the group this stage fixed was question allocation and ranking (P4-D18, P4-D20) plus one missing fill (P4-D19).

**Optional (a smaller installed model):** not run. Stage 3's model calls reached 984 of 1,000 on gemma4:26b, so there was no budget left for a second model.

## Per-item tables

Entries read `<verdict> · <compiles>c/<questions>q`. The Phase 3 column is the same item's Phase 3 record (model-only calibration for E1/E2; Stage 3 mutant writer for E4).

### E1
| Item | model | heuristic | random | Phase 3 |
|---|---|---|---|---|
| 00393594 | **accepted** · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 047adef2 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 5c/0q | faithful-only (unresolved, 4 calls) |
| 0b7a9acc | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 271effb3 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 28082793 | **accepted** · 1c/3q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 2c70a0c1 | **accepted** · 4c/5q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| 2cc7244b | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| 3d029e03 | faithful-only · 4c/5q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| 4271fe28 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 2 calls) |
| 607316f9 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 61f8101f | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 2 calls) |
| 6c4a77ba | **accepted** · 1c/3q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 2 calls) |
| 70c673d3 | **accepted** · 7c/6q | **accepted** · 7c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 3 calls) |
| 8967b81b | **accepted** · 14c/6q | **accepted** · 10c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| 985ca165 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| aa6f3601 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| b36e3ede | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| bf1e8be9 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |

- model: 6/18 accepted; 172 questions, 172 model calls, 0 invalid answers, 0 output-cap hits; 331 compiles
- heuristic: 2/18 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 417 compiles
- random: 0/18 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 430 compiles
### E2
| Item | model | heuristic | random | Phase 3 |
|---|---|---|---|---|
| 25a88794 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (llm, 1 calls) |
| 32eec714 | **accepted** · 1c/3q | **accepted** · 5c/0q | faithful-only · 25c/0q | encodable (llm, 1 calls) |
| 7de47088 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 2 calls) |
| 83af9bb5 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 94cc293e | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 4 calls) |
| 985ca165 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | encodable (deterministic, None calls) |
| 9caedb92 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 3 calls) |
| b64ea071 | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | ? (?, ? calls) |
| d314f45b | faithful-only · 25c/12q | faithful-only · 25c/0q | faithful-only · 25c/0q | faithful-only (unresolved, 2 calls) |

- model: 1/9 accepted; 99 questions, 99 model calls, 0 invalid answers, 0 output-cap hits; 201 compiles
- heuristic: 1/9 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 205 compiles
- random: 0/9 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 225 compiles
### E3
| Item | model | heuristic | random | Phase 3 |
|---|---|---|---|---|
| conflicts-with | no · 25c/12q | no · 25c/0q | no · 25c/0q | golden calibration (Stage 2): no patch i |
| duration | no · 25c/12q | no · 25c/0q | no · 25c/0q | golden calibration (Stage 2): no patch i |
| max-value | no · 25c/12q | no · 25c/0q | no · 25c/0q | unresolved |

- model: 0/3 accepted; 36 questions, 36 model calls, 0 invalid answers, 0 output-cap hits; 75 compiles
- heuristic: 0/3 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 75 compiles
- random: 0/3 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 75 compiles
### E4
| Item | model | heuristic | random | Phase 3 |
|---|---|---|---|---|
| 1b0e19f5/m4-drop-validate-foo-req | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| 3d029e03/m1-flip-precedence-verbose-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| bf1e8be9/m1-flip-precedence-name-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| count-range/m1-drop-help-fragment-help-default | **accepted** · 15c/6q | no · 25c/0q | **accepted** · 22c/0q | det False, accepted False |
| count-range/m2-alter-help-template-help-default | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| daa2d8e4/m1-drop-declare-check-count-multiple | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| default-context/m3-flip-precedence-tag-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| env-presence/m3-flip-precedence-quiet-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| env-presence/m4-flip-activate-env-upper-act | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| env-presence/m5-flip-activate-env-shout-act | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted True |
| envvar-default/m1-flip-precedence-color-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| envvar-default/m2-flip-precedence-pager-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| envvar-default/m3-flip-precedence-fast-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| envvar-default/m4-flip-activate-env-color-act | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| envvar-default/m5-flip-activate-env-pager-act | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| envvar-first/m2-flip-precedence-zone-src | no · 25c/12q | **accepted** · 14c/0q | no · 25c/0q | det False, accepted False |
| option-example/m1-flip-precedence-timeout-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| option-example/m10-alter-help-template-help-default | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted True |
| option-example/m4-flip-precedence-plain-src | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| option-example/m5-drop-validate-mode-choice | no · 25c/12q | no · 25c/0q | no · 25c/0q | det True, accepted False |
| option-example/m6-alter-error-field-bad-mode-value | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| option-example/m7-drop-help-fragment-help-envvar | **accepted** · 14c/8q | no · 25c/0q | no · 25c/0q | det False, accepted False |
| option-example/m8-alter-help-template-help-envvar | no · 25c/12q | no · 25c/0q | no · 25c/0q | det False, accepted True |

- model: 2/23 accepted; 266 questions, 267 model calls, 1 invalid answers, 0 output-cap hits; 554 compiles
- heuristic: 1/23 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 564 compiles
- random: 1/23 accepted; 0 questions, 0 model calls, 0 invalid answers, 0 output-cap hits; 572 compiles
