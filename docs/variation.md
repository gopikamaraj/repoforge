# Variation: axes and how each is measured

RepoForge engineers variation into the contracts it builds, then measures it, rather than claiming it. Two kinds of axis exist:
- **Declared axes:** the contract author sets them in `[task.variation]`, and the schema restricts their values.
- **Measured axes:** `repoforge variation report` computes them from the contract files and the pinned repository.

The current result for click is in `docs/evidence/step2/variation.md`.

```bash
repoforge variation report --contracts contracts/click --clone workspace/click --out docs/evidence/step2/variation.md
```

## Declared axes (`contract.toml`)

| Axis | Values | Meaning |
|---|---|---|
| Task type (`task.type`) | `feature`, `change`, `bugfix` | **feature:** new capability; nop fails with a missing API. **change:** existing behaviour changes on purpose. **bugfix:** wrong behaviour at the pin, which a reproduction must show. |
| Area (`variation.area`) | free slug, for example `types`, `core-parsing`, `core-context`, `help-formatting`, `error-reporting` | Which part of the code base the task is about. |
| Rule kinds (`variation.rule_kinds`) | `source-precedence`, `boundary`, `ordering`, `error-format`, `output-format`, `cross-parameter`, `cross-command`, `parsing`, `state`, `compatibility` | The kinds of rules the instruction states and the feature tests pin. Each kind should be backed by at least one feature test and, ideally, one wrong patch. |
| API surface (`variation.api_surface`) | `new-parameter`, `new-type`, `new-function`, `changed-behaviour` | What the public API gains, or whether only the behaviour of an existing call changes. |
| Prior attempt (`public_prior_attempt.kind`) | `none`, `rejected_ai_pr`, `closed_pr` | Whether a public attempt exists that a model may have seen (contamination). |

## Measured axes (`repoforge variation report`)

| Measure | How | Why |
|---|---|---|
| **Files touched** | Paths in the reference diff. | Coarse locality. |
| **Functions touched** | Each non-blank line the reference diff adds or removes is mapped to its innermost enclosing `def` or `class` in the post-patch file (added lines) or the pre-patch file (removed lines), using Python's `ast`. Lines outside both map to `<module>`. | Two tasks in the same file can still be independent; two tasks that touch the same function are close to duplicates. |
| **Size** | Added and removed non-blank lines in the reference diff. | Effort proxy, next to the declared time estimates. |
| **Test API** | From the feature tests' AST: dotted names rooted at the adapter's module (for example `pkg.Thing`, `pkg.sub.Enum`), names imported from it, and method names called that the repository defines (`.make_metavar()`). | What behaviour the tests actually exercise. |
| **Pairwise overlap** | Jaccard similarity of files, functions and test API for every pair of tasks. Names used by every task's tests (the shared harness) are listed once and left out of the test-API figure. | One number per pair and axis: 0 means disjoint, 1 means identical. |
| **Guards** | Feature tests that already pass at the pin (build record). | Shows how much of a change or bugfix task is "must not change". |
| **Wrong patches** | Count per task, each with its declared broken rule and expected-failing tests, all checked by `task validate`. | How many distinct plausible mistakes the tests are proven to catch. |

## Limits of the measurement

- **Function mapping is Python-only.** Files in other languages are counted at file level (`path::<file>`) until an adapter supplies a parser.
- **Method names are matched by name only.** `CliRunner.invoke` and `Context.invoke` both count as `.invoke()`, so test-API overlap is an upper bound.
- **Declared tags are the author's judgement.** The report prints them next to the measurements so a reader can check one against the other, for example a task declared `changed-behaviour` that adds a new public function.

## Variation cards (behaviour level)

`repoforge variation cards` writes `docs/variation/VARIATION_CARDS.md`: one card per task (repository, task type,
API surface, behaviour family, rules and interactions, sources, phases, code sites), a family x type x repository
grid, and an IR-structure distance. The rules are pre-registered in `docs/research/variety/PREREGISTER.md`.
The distance is **descriptive**: the two-part duplicate measure of specgen round 2 failed its calibration, so the
strict code-site gate stays the only gate.
