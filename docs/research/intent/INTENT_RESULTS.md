# Intent synthesis: results (4–5 Dec 2026, branch `research/ir-loop`)

> **Reading the labels (added in v1.8.1).** Where these records say `spec_provenance = "search"`, read model-chosen (gemma4:31b, ids from code lists), replayable from the decision log: the model chose the rules and names.

**Five generated packages were accepted by Harbor from one click pin. Both baselines produced none. The five are
mechanically valid but weak as tasks: read "Task quality" before quoting any number.** Everything here is
`counted = false`; nothing in `tasks/` changed.

## Design

```mermaid
flowchart LR
  R[repository pin] --> M[1 repo model<br/>code]
  M --> P[2-3 proposal from lists<br/>MODEL picks ids and slots<br/>code assembles the spec]
  P --> V[4 valid, grounded, novel,<br/>distinct, Lean<br/>code]
  V -. findings, 3 repairs .-> P
  V --> F[5 portfolio<br/>code]
  F --> C[6 code: bindings and search first,<br/>MODEL advisor and writer otherwise<br/>tests decide]
  C --> B[7 build twice, wrong solutions,<br/>Harbor oracle, nop, wrong, repeat<br/>code]
```

| Stage | What it does | Where the model acts |
|---|---|---|
| 1 repo model | surfaces from the syntax tree, built behaviour, capability map with peer evidence, coverage grid, operations | none |
| 2 spec builder | inserts the reads a rule implies; lint with machine-readable findings (24 of round 1's 27 lint-rejected specs now pass) | none |
| 3 proposal | anchor, surface, rules and slot values chosen from lists; code assembles the specification | ideas, choices, up to 3 repairs, one adaptation, `needs_new_op` text |
| 4 verification | interpreter, grounding, novelty on the pin, duplicate gate (< 0.5), Lean | none |
| 5 portfolio | greedy pick for new cells, new families, distance | none |
| 6 code | binding, search; then advisor and writer with the closest counted patch as a pattern; anchors chosen from a code-built list when no binding exists | advisor ranking, anchor choice, patch writing |
| 7 build | wrong solutions, instruction, two builds, Harbor, guardrails, secret echo | none |

## Evaluation

Pre-registered in `PREREG.md` (commit `72c8eccd`). 30 candidates per source, same verification, portfolio (≤ 8), code
ladder, gate and build. Source: `evidence/metrics.json` (`scripts/intent/metrics.py`) and `runs/eval-*`. Model:
`gemma4:31b`, local, temperature 0, seed 20261201. No source file changed between the start of the first evaluation
run and the end of the last.

| Step (alive after) | (a) intent synthesis | (b) enumerator | (c) round 1 free-form, repaired |
|---|---|---|---|
| candidates | 30 | 30 | 30 |
| spec exists | 16 | 30 | 30 |
| valid | 16 | 27 | 4 |
| grounded | 16 | 27 (not gating) | 4 |
| novel | 16 | 23 | 4 |
| distinct | 16 | 1 | 1 |
| Lean-certified | 11 | 1 | 1 |
| chosen | 7 | 1 | 1 |
| code produced | 6 | 1 | 0 |
| distinct as code | 5 | 1 | 0 |
| **Harbor ACCEPTED** | **5** | **0** | **0** |

| Metric | (a) | (b) | (c) |
|---|---|---|---|
| New cells, certified / validated | 3 / 3 | 1 / 0 | 1 / 0 |
| New families, certified / validated | 2 / 2 | 1 / 0 | 1 / 0 |
| Mean IR distance to counted, certified / validated | 0.967 / 0.977 | 0.980 / – | 0.996 / – |
| Grounded in peer evidence | 16 of 30 | 0 of 30 (cites none) | 7 of 30 (only specs that parsed are checked) |
| Model calls in the run | 90 | 5 | 14, plus round 1's proposal calls (not split out) |
| Stage time in the run | 94 min | 8 min | 3 min |
| Calls / minutes per validated package | 18 / 19 | none validated | none validated |

Where candidates stopped:
- (a): 7 `needs_new_op`, 6 duplicate gate after repairs, 1 invalid choices after repairs, 5 outside the Lean model.
- (b): 17 code sites of a counted task, 5 structure of an earlier candidate, 4 name exists, 3 dead rule. The one that
  reached the build passed its tests and 47 certificates, then had only 1 killed wrong solution (2 are required).
- (c): 19 lint, 3 dead rule, 3 code sites, 2 graph, 2 schema. The one certified got no code.

Round 1 as it ran, under its own chain: the primary free-form run wrote no spec (30 of 30 `needs_new_op`), the repair
round certified 1, the enumerator certified 1, and nothing was built (`docs/research/ir-loop/IR_LOOP_RESULTS.md`).

The pre-registered condition against intent synthesis (no more validated packages or new cells than the enumerator)
was **not** met. This is one model, one pin and one run per source.

## Validated packages
`examples/factory-run/click/eval-intent/<name>/` (`package/`, `contract/`, `provenance.json`). All five: oracle 1.0,
nop 0.0, oracle repeat 1.0, two builds byte-identical, guardrails and secret-echo clean.

| Name | What it does | Cited gap or capability | Cell | Surface | Rung | Lean | Wrong-solution rewards |
|---|---|---|---|---|---|---|---|
| `label` | accepts only a fixed set of values | `scn:restrict-values-to-custom-enums` | other × 1 | new type, option | search | 63/63 | 0.966, 0.983, 0.983 |
| `commalist` | trims surrounding whitespace | `extend:…argument-type-conversion` | normalise-trim × 1 | new type, option | deterministic | 60/60 | 0.965, 0.982, 0.982 |
| `hostname` | splits the environment variable at commas | `extend:…separating-consumed-options…` | source × 1 | new type, repeatable option | search | 65/65 | 0.900, 0.983, 0.967 |
| `ratio` | parses `NAME=VALUE` into a pair | `extend:…argument-type-conversion` | coercion × 1 | new type, repeatable option | search | 68/68 | 0.937, 0.937, 0.984, 0.984 |
| `port` | lower-cases the value | `extend:…number-of-positional-arguments` | other × 1 | new type, argument | deterministic | 48/48 | 0.841, 0.977, 0.977 |

## Task quality: what the checks do not catch
Found by reading the packages after the run. No check was changed.
- **Names contradict behaviour.** `CommaList` does not split on commas, `Hostname` does not check host names, `Port`
  does not parse a port, `Ratio` parses key-value text. The model picks the type name from a list of new names, and
  nothing checks that the name fits the rules.
- **Scenarios and anchors drift.** `commalist`'s scenario asks for a list of integers; the task only trims. `port`
  cites "number of positional arguments" and lower-cases a value. Grounding checks that the idea cites evidence of its
  anchor, not that the behaviour answers it.
- **All five are the same surface** (a new parameter type) with **one rule each**. The new cells are real by the grid's
  definition; the breadth is narrow. For click the lists leave almost no other surface open (`DECISIONS.md` IS-D3).
- **Thin separation.** Most wrong solutions score 0.93–0.98: one or two tests tell them apart from the reference.

These packages should not be counted without a rename, a scenario check and human review.

## No model code in the validated set; new bindings
- All five were coded by templates and search. The writer ran once in (a) (`intent-r1-05`): 3 rounds, stopped on a
  repeated prompt, no patch.
- **One new binding**, from (b) `click-enum-01`: a new keyword on `click.Argument`. The model chose
  `Argument.__init__` and `Argument.get_help_record` from the code-built list; the writer's patch passed the derived
  tests in 1 round. Its package was **rejected** (1 killed wrong solution), so Harbor never ran on it. Not added to
  the bindings.

## `needs_new_op` queue (7 ideas of (a))
Text in `runs/eval-intent/intents/<id>.json`.

| Idea | Operation the model asked for | Note |
|---|---|---|
| `r1-03` | pattern and length together | length exists; pattern is exclusive with the typed range rules |
| `r1-09` | minimum length | exists in the catalogue |
| `r2-07` | maximum length | exists in the catalogue |
| `r3-03` | coerce a string to a named object | |
| `r3-07` | require a value for a flag | |
| `r3-08` | collect a repeatable option | |
| `r3-09` | exact positional argument count | |

## Catalogue growth (Stage 9): nothing to grow
The only purpose shared by two or more ideas (a string-length bound) is already a catalogue operation; the lists do
not offer it on a new type. No draft, no Gate A run (`DECISIONS.md` IS-D7).

## zod reach
`factory run --repo zod --ideas 10 --through portfolio --run-id eval-zod`: 10 of 10 ideas cite real peer evidence,
none gets a specification. The zod adapter has no spec-to-test rendering or code placement. 1 model call, 29 s.

## Replay without a model
- **Development run `dev2` (4 ideas, 2 packages): byte-identical.** 16 record files and 50 package files, no
  difference, no model; 64 minutes.
- **Evaluation run `eval-intent`: identical** (the pre-registered check). 68 record files (records, specs, patches,
  code and build records) and 126 package files, no difference, no model. All five packages were rebuilt and ACCEPTED.
  Output: `evidence/replay-eval-intent.json`.
- It took three sessions: Claude Code stopped it twice for low memory (BLOCKERS IS-B3, IS-B4), and each time the same
  command continued it.
- **Outside the comparison**, by design: logs, timings and Harbor's own evidence. A comparison of every file in the run
  folder found differences only there: run ids, timestamps, trial paths and durations (rewards and test counts equal).
  The replay has no `log/calls.jsonl`, since it calls no model.

## Counted specs unaffected
`evidence/counted-after.json` is byte-identical to `docs/research/ir-loop/evidence/counted-before.json`: derived
tests, Lean modules and kernel verdicts of the 14 counted specs with an IR spec, and the contract bytes of the 4 tasks
without one.

## Checks
- Offline suite (`-m "not docker and not network"`, four parts, `scripts/intent/suite.sh`), twice: each pass 1,042
  passed, 1 skipped (no local `.env`), 29 Docker tests deselected. `evidence/offline-run*.txt`.
- Secret scan of every file new or changed on this branch since round 1, comparing with the endpoint values without
  printing them: `evidence/secret-scan.txt`.
- `git diff aed11389` is empty for `tasks/`, `specs/`, `contracts/`, `lean/`, `world/`, `src/repoforge/{ir,lean,synth}`.

## Deviations
From the prompt:
- The sibling pattern goes to the writer only; the advisor keeps its own question format.
- Binding synthesis is the model choosing anchor functions from a code-built list, then the ordinary writer.
- No temperature 0.7 pass.

From the plan (none changed after seeing evaluation results):
- Claude Code stopped `eval-intent` once for low memory (BLOCKERS IS-B2). It was resumed with the same command; the
  interrupted build started over. The 94 minutes exclude the lost partial build, and include memory waits.
- Replay-stability and `--minutes` fixes (`143125a1`) and a shorter memory poll (IS-D6) were made after
  pre-registration and **before** the first evaluation run.

## Limits
- The proposal lists were shaped on development results (IS-D3, IS-D5; disclosed in `PREREG.md`). The funnel measures
  the system as built, not the model unaided.
- The baselines are weak by construction in places: the enumerator cites no evidence; the free-form specs come from a
  brief that omitted a lint rule (round 1's own finding). Neither baseline uses Stage 2's builder or the filtered
  lists, so the comparison is of whole systems, not of the model alone.
- Names, scenario fit and usefulness are not checked (see above).
- Builds take about 19 minutes each on this machine, mostly Docker.
- zod stops after the idea step.

## Suggested lines for `PITCH_NUMBERS.md` (not applied)
1. "From one click pin, a local model choosing from code-built lists led to 5 Harbor-accepted research packages in 30
   ideas; the no-model enumerator and the free-form specs led to 0. Not counted; the five are single-rule tasks with
   misleading names." — `docs/research/intent/evidence/metrics.json`, `examples/factory-run/click/eval-intent/`
2. "The model never decides correctness: 30 ideas, 16 specs, 11 Lean-certified, 5 accepted, each step decided by
   code." — `docs/research/intent/runs/eval-intent/summary.json`
3. "A whole factory run replays without the model, byte for byte (evaluation run: 68 records, 126 package files, all
   five packages accepted again)." — `docs/research/intent/evidence/replay-eval-intent.json`
