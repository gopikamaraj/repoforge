# Stage 7: the factory case (B-1 resolved with new keyword templates at the 8.5.1 pin)

There are six new human-authored specs (`specs/click/new-p3/`, P3-D14). Every keyword is novel: absent at the pin and in every later upstream commit (`07-novelty.txt`). Each spec goes through four steps:
- the pipeline with the full ladder (`scripts/research/pipeline.py --model`) produces a contract;
- the D7 changed-line gate requires a score under 0.5 against every task;
- `repoforge task build`;
- `repoforge task validate`, which runs Harbor's oracle, nop, every wrong patch and an oracle repeat.

Nothing generated or model-written was edited by hand. Each spec was allowed at most 2 retries, and the pipeline was fixed between tries:

| try | when | code | pipeline fixes before it |
|---|---|---|---|
| first pass | 15:30Z | c6e7363 | – |
| retry 1 | 17:10Z | 1002a56 | P3-D19 (an unparseable edit is rejected, not kept; it crashed `argument-envvar-help`), P3-D20 (an answer cut at the output cap is named) |
| retry 2 | 17:18Z | 6f46fd9 | P3-D22 (the argument error hint is rendered as click 8 prints it, an oracle fault), P3-D23 (the mutant prompt names the rule that changes) |

## Verdict: 3/6 ACCEPTED. Target at least 5/6: missed.
| spec | reference | wrong patches (killed, of non-equivalent) | contract | D7 worst changed-line | build | Harbor validate | try |
|---|---|---|---|---|---|---|---|
| option-hint | **search** (2 deterministic holes and 1 search hole; ratio 1.0) | 5/5: llm ×2, search ×2, deterministic ×1 (4 chosen) | yes | 0.0 | ok (46 s) | **ACCEPTED** (573 s) | first |
| argument-hint | **llm** (2 rounds) | 2/2: llm ×2 (1 round each) | yes | 0.161 (vs argument-envvar-help) | ok (46 s) | **ACCEPTED** (407 s) | retry 2 |
| argument-envvar-help | **llm** (3 rounds) | 2/2: llm ×2 (1 round each) | yes | 0.161 (vs argument-hint) | ok (34 s) | **ACCEPTED** (392 s) | retry 2 |
| variadic-min | **llm** (1 round) | 1/5: llm ×1; 4 model attempts failed (malformed, repeated prompt, tests failed) | no (fewer than 2 killed) | – | – | – | 2 retries used |
| max-value | none: no accepted model patch in 4 rounds, in all 3 tries | – | no | – | – | – | 2 retries used |
| count-cap | none: no accepted model patch in 4 rounds, in all 3 tries | – | no | – | – | – | 2 retries used |

Each accepted package's validation table (`07/option-hint/task-validate.txt` and `07/retry2/<id>/task-validate.txt`) shows:
- baseline ok;
- oracle reward 1 and oracle repeat reward 1;
- nop reward 0;
- every wrong patch reward 0, with the guard tests passing.

The contracts carry their provenance (`contract.toml`): `reference_provenance` and `wrong_patches_provenance`; plus `llm_model`, `llm_seed`, `llm_reference_rounds` and `llm_reference_prompts` (the prompt hashes).

### Coverage required by the prompt
| requirement | spec | accepted? |
|---|---|---|
| one `nargs` | variadic-min | **no**: the reference was accepted (model, 1 round), but only 1 of 5 mutants got a wrong patch |
| one interacting across 3 or more op families | max-value (precedence, range validate, format_error, help) | **no**: no reference |
| one declaration plus help | option-hint | **yes** |
| 2 or more whose code site no binding covers | argument-hint, argument-envvar-help (help on `Argument`) | **yes, both**: reference and every wrong patch written by the model |

### Duplicate scores (D7, `07/retry2/d7/d7.md`)
- **Changed-line Jaccard**, the gate:
  - option-hint: 0.0 against every task;
  - argument-hint vs argument-envvar-help: 0.161.
- **Function Jaccard**, not gated: option-hint vs option-example is 1.0, since both touch `Option.__init__` and `Option.get_help_record`; argument-hint vs argument-envvar-help is 0.667. They edit the same functions but change different lines, which is why the gate is the changed-line measure (P2-D14).

## Re-validation of the 8 earlier tasks (`07/revalidate/`)
All **8/8 ACCEPTED** again on this tree: all-or-none, max-uses, key-value, option-example, env-presence, envvar-first, count-range, default-context. Each took 379–730 s.

## Cost
| | value |
|---|---|
| model calls (all tries) | 79 (1,400,018 / 144,721 tokens in/out; 788 s model time) |
| calls on the three accepted specs | 37 (option-hint 5, argument-hint 17, argument-envvar-help 15) |
| **calls per accepted task** | **79 / 3 = 26.3** (all tries, failed specs included) |
| calls spent on the three failed specs | 42 (variadic-min 20, max-value 11, count-cap 11) |
| wall time | first pass 15:30–17:09Z, including the 8 re-validations (about 80 min); retry 1 5 min (no contract); retry 2 21 min |

## What went wrong, and what each fix did
- **The crash (P3-D19).** Fixed: argument-envvar-help got a model reference in retries 1 and 2.
- **Mutant patches without the changed rule (P3-D23).** Before the fix, the two Argument specs failed on one mutant each. The model answered "Wait, I see the current source already has the logic …", or tests failed. After it, all 4 of their mutant patches were accepted in 1 round each. The model's 3-round cap for mutants is unchanged.
- **The argument error hint (P3-D22).** An oracle fault, not a model fault. In retry 1, variadic-min's model patch failed only because the test expected `'FILES'` where click prints `'[FILES]...'`. After the fix, its reference was accepted in 1 round.
- **Still failing:**
  - variadic-min's mutants: a source-precedence flip, a boundary shift, a dropped validation and a message field. These are mostly edits inside click's value processing, the same kinds the model missed in Stage 3.
  - max-value's and count-cap's references: SEARCH texts not in the file, `max_count` passed through to `Parameter.__init__`, and answers cut at the output cap.
