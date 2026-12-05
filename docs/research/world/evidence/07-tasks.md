# Stage 7 — from gap to IR, then end to end on click

**No new task.** The model mapped 13 click gaps (the novel ones, none `upstream_later`); **0 mappings were accepted**, so `factory generate --repo click --from-world world/gaps/click.json` had no shape to build (`07-run.json`: 0 attempts, 0 model calls, no Docker job).

## Mappings

The model's answer is ids only (surface, ordered rules), plus probes. Code checks the probes against the examples and translates them into click's API names. The IR interpreter must reproduce every probe.

| Gap rank | Capability | Model's mapping | Accepted | Why not / missing behaviour |
|---|---|---|---|---|
| 1 | restrict values to custom enums | opt-choice: strip | no | expected accept, interpreter says reject — missing: `validate:enum-of-values` |
| 2 | Setting default values for processed options | none | no | the model found no surface and rules — missing: `default:conditional-or-computed` |
| 3 | Customize rendered command links | none | no | the model found no surface and rules — missing: `source:file-or-config` |
| 4 | Disable all completion descriptions | none | no | the model found no surface and rules — missing: `source:file-or-config` |
| 5 | support foreign enum values | none | no | the model found no surface and rules — missing: `parse:structured-value` |
| 6 | Enforce mandatory individual flags | none | no | the model found no surface and rules — missing: `source:file-or-config` |
| 7 | Combine multiple argument validation rules | arg-var: length-max → length-min | no | expected accept, interpreter says reject — missing: `structure:nested-or-subcommand` |
| 8 | Flag value file completion with extensions | opt-path: pattern | no | probe 1: setting None of pattern is not in example 1's input — missing: `validate:custom-predicate` |
| 9 | Customize documentation output via callbacks | none | no | the model found no surface and rules — missing: `source:file-or-config` |
| 10 | Inheriting arguments from parent parsers | none | no | the model found no surface and rules — missing: `source:file-or-config` |
| 11 | Enabling suggestions for mistyped inputs | none | no | the model found no surface and rules — missing: `structure:nested-or-subcommand` |
| 12 | Reporting errors during argument creation or usage | none | no | the model found no surface and rules — missing: `error:message-customisation` |
| 13 | Prepend content to rendered files | none | no | the model found no surface and rules — missing: `source:file-or-config` |

**Reading the three attempted mappings:**
- **Custom enums.** The model chose `strip` for a case-insensitive match (probe `minor` → `Minor`); the interpreter rejected it.
- **Combined argument rules.** The probes were Go list literals (`[]string{"a", "b"}`), not command-line tokens, so the interpreter saw one token.
- **File-extension completion.** A probe had no setting for its rule.

In each case the code refused the mapping. Nothing the model said was taken as correct.

## Catalogue gaps, ranked by how many top gaps they block

| Missing behaviour | Blocks | Gaps |
|---|---|---|
| `source:file-or-config` | 6 | Customize rendered command links; Disable all completion descriptions; Enforce mandatory individual flags; Customize documentation output via callbacks; Inheriting arguments from parent parsers; Prepend content to rendered files |
| `structure:nested-or-subcommand` | 2 | Combine multiple argument validation rules; Enabling suggestions for mistyped inputs |
| `default:conditional-or-computed` | 1 | Setting default values for processed options |
| `error:message-customisation` | 1 | Reporting errors during argument creation or usage |
| `parse:structured-value` | 1 | support foreign enum values |
| `validate:custom-predicate` | 1 | Flag value file completion with extensions |
| `validate:enum-of-values` | 1 | restrict values to custom enums |

The model chose the missing-behaviour labels from a fixed list, and some choices are loose ("disable completion descriptions" as `source:file-or-config`). The clear reading is that **click's gaps against its command-line peers are completion, documentation generation, suggestions and error reporting, none of which the catalogue's keyword-with-check-or-transform shape covers.** No operation was added in this step.

## Funnel

| gaps | mapped | shaped | certified | code found | ACCEPTED | counted |
|---|---|---|---|---|---|---|
| 13 novel (14 in all, 1 rejected by policy) | 0 | 0 | 0 | 0 | 0 | **0** |

No Harbor job ran, so the Docker etiquette check was not needed. The release run's containers were seen in `docker ps` and left alone.
