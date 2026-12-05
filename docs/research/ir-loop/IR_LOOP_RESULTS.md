# IR loop: results (Fri 4 Dec 2026, branch `research/ir-loop`, base `v1.7.2-submission`)

**No task was accepted.** The local model (`gemma4:31b`) did not produce one candidate that reached a built task. The no-model enumerator did not either. Nothing in `tasks/` or the catalogue changed. Everything here is `counted = false`.

## Brief (Stage 1, no model)
| Repo | sha256 | est. tokens | gaps | capabilities absent / partial / undetermined / full | ops | built specs |
|---|---|---|---|---|---|---|
| click | `48a422726d4d113a1511f89805e5ab0b0b4db980391dc6142a2dec6762ec816a` | 15,969 | 13 | 12 / 2 / 19 / 39 | 17 | 14 counted + 47 dev |
| zod | `6f8fcb283c5dea1e50625c91ee7729b1c997657ef63a75b9b2c901552431f290` | 15,566 | 25 | 12 / 25 / 39 / 21 | 17 | 4 |

## Funnel (code decides every step)
Numbers are candidates still alive after each step. Source: `evidence/09-metrics.json`.

| Repo / source | cand. | valid | grounded | novel | distinct | certified | code | built |
|---|---|---|---|---|---|---|---|---|
| click, **LLM primary** (T=0) | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click, **enumerator** (no model) | 30 | 30 | (0, not gating) | 26 | 1 | 1 | 0 | 0 |
| click, LLM T=0.7 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click, LLM v2 schema | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click, LLM specs only (exploratory) | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click, LLM specs only, v2 (exploratory) | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click, LLM repair round (exploratory) | 30 | 5 | 5 | 5 | 1 | 1 | 0 | 0 |
| zod, LLM primary | 30 (20 distinct) | 0 | 0 | 0 | 0 | 0 | not available | not available |
| zod, LLM specs only (exploratory) | 30 | 4 | 2 | 0 | 0 | 0 | not available | not available |

Where candidates stopped:
- **LLM primary, T=0.7, v2 (click) and zod primary:** every answer was `needs_new_op`. No spec was written.
- **Specs only:** graph errors 26/30 (v1) and 21/30 (v2); lint 1 and 7; schema 3 and 2.
- **Repair:** lint 19, code sites of a counted task 4, duplicate id 2, graph 2, schema 2, code ladder 1.
- **Every lint stop in the three specs passes (27 of 27) is one rule:** click always reads command line, config and default, and the spec did not. The brief's checker rules do not state it. This is a fault of the brief, found by the run, not fixed after the fact.
- **Enumerator:** name exists 4, code sites of a counted task 20, structure of an earlier candidate 5, code ladder 1.

### Stage 5 comparison (click)
| | LLM primary | LLM repair | enumerator |
|---|---|---|---|
| Cites a real gap id | 10/30 | 28/30 | 0/30 (cites none by construction) |
| Cites peer evidence | 10/30 | 27/30 | 0/30 |
| Families (of the specs that parsed, or proposed targets) | targets: help-docs 6, default 5, choice 4, pattern 3, presence 3, collection 3, bound-range 3, other 3 | choice, help-docs, pattern | collection, help-docs, normalise-trim, other, pattern |
| Duplicates among those reaching "distinct" | none reached | 4/5 | 25/26 |
| Mean IR distance to counted tasks | none reached | 0.963 (n=5) | 0.971 (n=26) |

The primary column's families are what the model said it was aiming at, not computed cells: it wrote no spec.

## The two candidates that reached code
| Candidate | Cell | Lean | Code step |
|---|---|---|---|
| `click-repair-r1-05` `disable-completion-descriptions` (gap `scn:disable-all-completion-descriptions:eefd2ffe`, peer `ev:c43cdc1b0c`) | help-docs x 1 | 4/4 certificates | unresolved after 320 s: no binding for a new function, advisor compile budget, model writer repeated itself |
| `click-enum-01` `units-label` (no gap) | help-docs x 1 | 46/46 | unresolved after 51 s: new parameter bound on options only, advisor compile budget |

**Accepted tasks:** none. **Harbor jobs run:** none. The build stage (`irfunnel --stage build`) was written but never exercised.

## Promotion attempt (Stage 4)
- **`needs_new_op` groups (click, v2 pass, 30 proposals):** 3 each for custom enums, mandatory flags, combine validation rules, foreign enum, completion descriptions, command links, completion file extensions, documentation callbacks, default for processed options; 2 for inheriting parent arguments; 1 for suggestions. Data: `promotion/demand.json`.
- **Chosen:** "combine multiple argument validation rules" (score by `repoforge.promote.demand`). Held out before drafting: `click-v2-r1-03`.
- **Drafting:** 4 rounds, `validate_all` then `validate_chain`. No round passed all checks. Round 1: the Lean used `sorry` and a Python test failed. Round 2: Python test and Lean errors. Rounds 3 and 4: Python laws and tests pass and Lean agrees with Python on 1,000 seeded inputs, but the Lean law proofs do not compile.
- **Gate A (unchanged code, informational only since no draft passed):** **FAIL**. Calibration 0/3 and 2/3; held-out 0/3. Most misses are the model restating examples with names such as `is_int`, which the case format cannot read as literals; one is a wrong value.
- **Result:** not promoted; no operation registered; Stage 3 was not re-run. Evidence: `evidence/05-promotion.txt`, `promotion/`.

## zod (Stage 6, partial)
- Brief, 30 primary and 30 specs-only proposals, static funnel up to "grounded".
- Primary: all 30 `needs_new_op`. Only **20 are distinct**: with no spec in round 2, round 3's prompt was identical, so temperature 0 returned the same answer. (click's rounds did not repeat.)
- No code, certify or build steps: zod has no automatic test surface or code placement for a new spec (IL-D13).

## All `needs_new_op` topics
- **click:** the eleven listed above.
- **zod:** alphanumeric strings, base64 padding, required values, input type for JSON schema, variables in JSON values, JSON parse errors, extending type validation, strict mode without transformations, schema cloning, data type validation, error-type results. Full text: `propose/zod/proposals.json`.

## Model statistics
All `gemma4:31b` on the local Ollama endpoint; no cloud model.

| Use | Calls logged | Answers not JSON | Output-cap hits | Infra errors logged | Tokens in / out |
|---|---|---|---|---|---|
| click proposals + repair | 45 | 0 | 0 | 0 | 651,594 / 76,662 |
| zod proposals | 5 | 0 | 0 | 0 | 69,213 / 27,597 |
| click code step | 14 | 0 | 0 | 0 | 48,775 / 2,140 |
| promotion | 7 | 0 | 0 | 0 | 7,989 / 4,627 |

Proposal answers that failed the answer schema: 0. Specs that then failed the feature schema in the funnel are counted above under "schema".

## Replay without the model
- **Byte-identical:** the proposals of click primary, T=0.7, specs, v2, specs-v2, the repair round, zod primary and zod specs; and the promotion result. Hashes: `evidence/06-replay.txt`.
- **Not replayed:** the code step's model calls (its records contain run times).

## Counted specs unaffected
- `evidence/counted-before.json` and `counted-after.json` are byte-identical: derived tests, Lean modules and kernel verdicts of the 14 counted specs with an IR spec (867 of 867 certificates checked across 14 specs, 0 failed), and the contract bytes of the 4 model-led tasks, which have no IR spec.
- `git diff v1.7.2-submission` is empty for `tasks/`, `specs/`, `contracts/`, `lean/`, `world/`, `src/repoforge/{ir,lean,synth}`.

## Checks
- **Offline suite, twice** (`-m "not docker and not network"`, in four parts, `scripts/irloop/suite.sh`): each run 1,034 passed, 1 skipped (no local `.env`), 29 Docker tests deselected. `evidence/08-offline-run*.txt`.
- The first attempt found one real failure: this branch's code named a target repository in core. Fixed (`renders_tests` in `repos.json`); the static decisions came out the same.
- **Secret scan:** `evidence/11-secret-scan.txt`.

## Limitations
- One model, one prompt design, small samples. "The model cannot do this" is not shown; "this loop with this brief did not" is.
- The brief omits the one lint rule that stopped 27 specs, and does not say which API kinds the code step can bind.
- The extra passes (T=0.7, v2, specs only, repair) were added after seeing the primary result (IL-D8, IL-D9, IL-D10). They are exploratory.
- The enumerator is not a neutral baseline for grounding: it cites no evidence by construction.
- The distinct step is strict (code sites against 14 counted tasks) and removes most candidates of both sources.
- Promotion used the model's own restatement of its examples as Gate A cases (IL-D12).

## Next, if continued
1. State the "always reads command line, config, default" rule in the brief, or let code add those operations, and re-measure.
2. Tell the model which API kinds have a code binding.
3. Gate A needs example cases in a literal form at proposal time.

## Up to 3 lines for `PITCH_NUMBERS.md` (proposed, not applied)
1. "Unattended IR loop, local model only: 0 tasks accepted; code rejected every proposal it could not verify." — `docs/research/ir-loop/evidence/09-metrics.json`
2. "Model proposals replay byte for byte from the decision log, with no model." — `docs/research/ir-loop/evidence/06-replay.txt`
3. "A model-drafted operation was refused: its proofs did not compile and Gate A failed." — `docs/research/ir-loop/evidence/05-promotion.txt`
