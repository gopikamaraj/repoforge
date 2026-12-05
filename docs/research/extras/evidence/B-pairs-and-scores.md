# Part B: training pairs and per-rule scores

Command: `repoforge export pairs --out dist/pairs/` (`dist/` is git-ignored; README copy in `../PAIRS_README.md`, 3-record samples in `../samples/`).

## Pair counts

| source | tier | records |
|---|---|---|
| shipped wrong solutions | deterministic | 24 |
| shipped wrong solutions | hybrid | 16 |
| shipped wrong solutions | model-led | 13 |
| shipped wrong solutions | reference | 7 |
| shipped wrong solutions | **total** | 60 (53 from counted tasks) |
| agent runs, alternative_correct | deterministic | 5 |
| agent runs, rejected | deterministic | 10 |
| agent runs, alternative_correct | hybrid | 3 |
| agent runs, rejected | hybrid | 7 |
| agent runs, alternative_correct | model-led | 2 |
| agent runs, rejected | model-led | 3 |
| agent runs | **total** | 30 (10 alternative_correct, 20 rejected; 0 with an empty patch) |

Records dropped by the secret, URL, host-name and home-path scan: 0 (the public `https://github.com/pallets/click` URL is allowed).

## Do a wrong solution's failures fall on the rule it targets?

Source: the recorded v1.6 Harbor validations (`evidence/validation/*/v16/build1/**/validation.json`); nothing had to be re-run. Per-solution rows: `B/wrong-solution-rules.json`.

Definition: a spec mutant targets the spec op it names, plus (for an error message op) the ops that raise it; a model-led one targets its `R<n>`. A failing test *falls on the target* if one of its `rule(...)` markers names a target. Seeded differential rows carry no op (`*`) and are not counted as tagged.

- Counted tasks: 53 wrong solutions; 2 are mechanical mutants that name no rule and are left out; **51** measured.
- At least one failing test on the target rule: **45/51**.
- Every tagged failing test on the target rule: **25/51**.
- Of all tagged failing tests, on the target rule: **102/237** (43%).
- The 3 reference tasks (7 wrong solutions) have no rule markers and are not measured.

A test usually exercises several ops at once (a precedence mutant also breaks length and error tests), and carries only some of their markers, so a low share does not by itself mean a wrong solution is bad.

| task | wrong solutions measured | hit their target | all tagged failures on target | tagged failures on target |
|---|---|---|---|---|
| format-test-result | 3 | 3 | 3 | 12/12 |
| missing-prerequisite-error | 3 | 3 | 2 | 5/6 |
| pass-meta-key-factory | 3 | 3 | 3 | 9/9 |
| format-help-list | 2 | 2 | 0 | 5/9 |
| all-or-none | 4 | 4 | 1 | 30/47 |
| max-uses | 4 | 3 | 2 | 5/13 |
| key-value | 4 | 4 | 4 | 8/8 |
| env-presence | 2 | 2 | 1 | 3/5 |
| envvar-first | 2 | 2 | 2 | 2/2 |
| option-example | 4 | 2 | 0 | 2/32 |
| count-range | 2 | 0 | 0 | 0/12 |
| default-context | 2 | 2 | 0 | 4/40 |
| variadic-min | 4 | 3 | 0 | 3/21 |
| count-cap | 2 | 2 | 0 | 2/4 |
| value-pattern | 2 | 2 | 2 | 2/2 |
| trim-value-min-size-value-regex | 4 | 4 | 1 | 6/11 |
| trim-whitespace | 2 | 2 | 2 | 2/2 |
| strip-value | 2 | 2 | 2 | 2/2 |

No failure on the target at all:

- `max-uses` / `m1-flip-precedence-tag-src` (5 failing, 0 tagged; target tag_src)
- `option-example` / `m11-drop-help-fragment-help-example` (12 failing, 12 tagged; target help_example)
- `option-example` / `m12-alter-help-template-help-example` (12 failing, 12 tagged; target help_example)
- `count-range` / `m3-flip-range-help-verbose-count` (4 failing, 4 tagged; target verbose_count)
- `count-range` / `m4-drop-keyword-effect-verbose-count` (8 failing, 8 tagged; target verbose_count)
- `variadic-min` / `m2-shift-boundary-files-min-min` (17 failing, 3 tagged; target files_min)

These are marker gaps or breadth, not accepted wrong solutions: every one scores below 1.0.
`option-example` m1 and m2 are already known to be broader than their spec mutants (`LIMITATIONS.md`): each has 1 of 4 tagged failures on its target.

## One score card (max-uses, wrong solution m4 drop-validate on `tag_min`)

`repoforge score --task max-uses --junit <feature-junit.xml from the recorded run>`

```
Score card: max-uses (deterministic)
official reward  0.6
fail-to-pass     33/55 passed; guards failed 0/3; regression failures 0

rule / case kind                             passed failed
* / differential                                 27     13
tag_min / min-n                                   1      0
tag_min / min-n+1                                 1      0
tag_min / min-n-1                                 0      1
tag_src / guard                                   3      0
tag_src / single-source                           0      3
tag_src / source-pair                             0      6
tag_uses / env-uses                               3      0
tag_uses / max                                    1      0
tag_uses / max+1                                  1      0
tag_uses / max-1                                  1      0

missed boundaries:   tag_min / min-n-1
missed interactions: tag_src / source-pair
```

## Running a patch

`repoforge score --task max-uses --patch contracts/research-ir/max-uses/wrong/m4-drop-validate-tag-min.diff` runs the task's own verifier in Harbor: exit 0 in **54 s**, official reward 0.6, the same as the recorded v1.6 run. Output: `B/score-patch-demo.txt`.
