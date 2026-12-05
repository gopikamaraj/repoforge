# Stage 3 — Gate A: calibration and confirmation

**Verdict: FAIL.**
- **Calibration:** after triage, the calibration item agrees on **10 of 10** cases (4 of 10 before the fix).
- **Held-out:** re-expressed with the operation frozen, it agrees on **5 of 6**.

So the behaviour is **not promoted**: it stays model-led. The recorded result is `03-gate-a.json`, from `repoforge.promote.gate.run`. Run `repoforge promote calibrate --group g:text-layout:call` to repeat it from committed files, with no model.

## Items
| Item | Role | Spec | Case table | Before fixes | After fixes / frozen |
|---|---|---|---|---|---|
| `task:step3c:format-help-list` | calibration | `promote/specs/v1/step3c-format-help-list.json` | `promote/items/step3c-format-help-list/local_flow.json` (10 cases, Harbor-ACCEPTED task) | **4 / 10** (`v0`: the model's own spec) | **10 / 10** |
| `task:step3b:format-help-list` | held-out | `promote/specs/v1/step3b-format-help-list.json` | `promote/items/step3b-format-help-list/local_flow.json` (6 cases, Harbor-ACCEPTED task) | – | **5 / 6**, with no change to the operation |

Step 1's re-expression covers every demand item except the held-out one: in this group that is Step 3c alone.

## Triage of every calibration disagreement (Step 3c, v0)
| Cases | Expected | v0 gave | Class | Action |
|---|---|---|---|---|
| R1-boundary-1, R2-normal-1, R2-boundary-2, R2-boundary-3 | `* short\n* medium length` | `- short\n- medium length` | **interpreter/operation bug** | F1 |
| R1-interaction-1 | `+ item 1\n+ item 2` | `- item 1\n- item 2` | interpreter/operation bug | F1 |
| R2-interaction-1 | `+ item one\n  continued\n+ item two` | `- item one\n  continued\n- item two` | interpreter/operation bug | F1 |

- **The cause:** in the drafted value language, a value is a literal or one argument. Step 3c's first-line prefix is the `bullet` argument followed by a space, so no spec could express it, and the model's own spec fixed it to `"- "`.
- **Where the cause came from:** the session's draft question imposed this value language, and its form check rejected the model's first answer, which had a template (PR-D8). F1 restores what that first answer attempted.
- **F1:** a text value may be a concatenation of literals and arguments (`schema.Concat`, `semantics.text_of`). F1 was the only fix. After it, all items were re-run: Step 3c gave 10/10, and the laws and unit tests gave 11/11 (`03-laws-frozen.txt`).
- **Case errors in the original task:** none found. The task was not edited.
- **Spec ambiguity:** one, recorded and not a disagreement. Step 3c's continuation indent (`"  "`) could be a fixed two spaces or a hang as wide as the bullet prefix. Every Step 3c case uses a one-character bullet, so both readings agree on all 10 cases. The spec takes the fixed reading, which is what the task's reference patch does (`subsequent_indent="  "`).

## Freeze
- **Commit:** `55ae2bc061bc9a8e787639ed45271b1771b8b023` ("Stage 3 freeze").
- **Digest:** `625afa91…`, over the package's code and `ir/function.py` (PR-D9; first taken over the package's documents too), recorded in `promote/groups/g-text-layout-call.json`. `git diff 55ae2bc` on the package's code and `ir/function.py` is empty.
- **The gate re-checks the digest** on every run. At the held-out check it was unchanged.

## Confirmation on the held-out item
The held-out item's material was opened only after the freeze. PR-D5 discloses that its rendered tests had been read before the split; PR-D6 is the countermeasure: the operation's interface was drafted by the model, which had not seen this item.

**What Step 3b's function does** (reference patch):
- first line `bullet + " "`;
- continuation lines `bullet + " " * indent`, where `indent` is an **int argument**;
- width counts the prefix.

**Re-expression under the frozen op:**

| Continuation prefix in the spec | Agreement |
|---|---|
| `bullet` + `"  "`: the default indent of 2 (**chosen, the best available**) | **5 / 6** |
| `bullet` + `"   "` | 4 / 6 |
| `"  "` (a hang) | 3 / 6 |
| `bullet` + the `indent` argument (an int is not text) | 0 / 6 (`Unsupported`) |

(`promote/calibration/held-out-alternatives.json`)

**The disagreement:** `R2-interaction-1`, with `indent=3`. Expected `'* line one\n*   line two'`; the frozen op gives `'* line one\n*  line two'`.
- **Class:** missing expressiveness in the operation. The value language cannot repeat a text a number of times given by an int argument.
- **Not a case error:** the case agrees with the task's reference patch, and Harbor accepted the task.
- **No fix is allowed here.** Changing the operation now would fit it to the held-out item.

**Post hoc, outside the operation and not counted:** with the frozen wrapping rule and the prefix computed the way the reference does (`bullet + " " * indent`), all 6 cases agree. The drafted wrapping rule therefore generalised. Only the prefix language did not.
- **The next round's change would be F2:** a repeat part, `{"repeat": " ", "times": {"arg": "indent"}}`.
- **F2 needs fresh confirmation:** the held-out item is now used up, so F2 would need a new held-out item from new demand.

## Gate A
| Condition | Result |
|---|---|
| Calibration agreement after triage, other items | **100%** (10/10) |
| Held-out item reproduced with no change to the operation | **no** (5/6) |
| Operation unchanged since the freeze | yes (digest equal) |
| **Verdict** | **FAIL** |
