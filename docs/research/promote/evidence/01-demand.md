# Stage 1 — demand

**Chosen group: `g:text-layout:call`** (score 10: 2 items, 2 verified, size 1, Lean yes). **Held-out item: `task:step3b:format-help-list`** (seed 20261201).

Produced by `scripts/research/promote_demand.py` (data in `promote/demand/`). Rules: PR-D2 (sources), PR-D3 (grouping), PR-D4 (score). Example values and case tables were read only to compute shapes; none is written here.

## Demand items (15)

| Item | Source | Behaviour class | Example shape (input/outcome, n) | Effects | Verified |
|---|---|---|---|---|---|
| `task:step3b:format-help-list` | model-led-task | text-layout | call/text, 6 | pure | yes (Harbor ACCEPTED) |
| `task:step3c:format-help-list` | model-led-task | text-layout | call/text, 10 | pure | yes (Harbor ACCEPTED) |
| `world:cap:command-line-parsing:customize-documentation-output-via-callbacks` | world-gap | docs-render | call/text, 2 | time, writes-output | no |
| `world:cap:command-line-parsing:customize-rendered-command-links` | world-gap | docs-render | call/value, 2 | pure | no |
| `world:cap:command-line-parsing:disable-all-completion-descriptions` | world-gap | completion | decl/value, 2 | reads-config, time, writes-output | no |
| `world:cap:command-line-parsing:enabling-suggestions-for-mistyped-inputs` | world-gap | suggestion | call/value, 2 | raises-error | no |
| `world:cap:command-line-parsing:enforce-mandatory-individual-flags` | world-gap | presence | call/error, 2 | raises-error, reads-input, writes-output | no |
| `world:cap:command-line-parsing:inheriting-arguments-from-parent-parsers` | world-gap | inheritance | call/value, 2 | reads-input | no |
| `world:cap:command-line-parsing:prepend-content-to-rendered-files` | world-gap | docs-render | call/text, 2 | writes-output | no |
| `world:cap:command-line-parsing:reporting-errors-during-argument-creation-or-usage` | world-gap | error-report | call/error, 2 | raises-error | no |
| `world:cap:command-line-parsing:setting-default-values-for-processed-options` | world-gap | default | cli/value, 2 | pure | no |
| `world:cap:command-line-parsing:support-foreign-enum-values` | world-gap | value-set | cli/error, 2 | raises-error, reads-input, writes-output | no |
| `world:cap:command-line-parsing:combine-multiple-argument-validation-rules` | world-rejected | validator-combination | call/error, 2 | raises-error, reads-input | no |
| `world:cap:command-line-parsing:flag-value-file-completion-with-extensions` | world-rejected | completion | cli/value, 2 | reads-file | no |
| `world:cap:command-line-parsing:restrict-values-to-custom-enums` | world-rejected | value-set | cli/error, 4 | raises-error, reads-input, writes-output | no |

## Groups proposed by code, scored

| Group | Items | Verified | Size | Lean | Score | ≥ 2 items |
|---|---|---|---|---|---|---|
| `g:text-layout:call` | 2 | 2 | 1 | 1 | **10** | yes |
| `g:value-set:cli` | 2 | 0 | 1 | 1 | **4** | yes |
| `g:error-report:call` | 1 | 0 | 1 | 1 | **2** | no |
| `g:inheritance:call` | 1 | 0 | 1 | 1 | **2** | no |
| `g:presence:call` | 1 | 0 | 1 | 1 | **2** | no |
| `g:suggestion:call` | 1 | 0 | 1 | 1 | **2** | no |
| `g:docs-render:call` | 3 | 0 | 3 | 0 | **0** | yes |
| `g:completion:cli` | 1 | 0 | 2 | 0 | **-2** | no |
| `g:completion:decl` | 1 | 0 | 2 | 0 | **-2** | no |
| `g:default:cli` | 1 | 0 | 2 | 0 | **-2** | no |
| `g:validator-combination:call` | 1 | 0 | 2 | 0 | **-2** | no |

**Model merges (by id only):** the model was shown the 11 groups with their item names and proposed no merge. 

## Reference: the world engine's own labels as groups (not used for the choice)

The world results call these labels loose. Scored with the same formula:

| Label group | Items | Verified | Size | Lean | Score |
|---|---|---|---|---|---|
| `label:default:conditional-or-computed` | 1 | 0 | 2 | 0 | -2 |
| `label:error:message-customisation` | 1 | 0 | 1 | 1 | 2 |
| `label:parse:structured-value` | 1 | 0 | 1 | 1 | 2 |
| `label:source:file-or-config` | 6 | 0 | 3 | 0 | 6 |
| `label:structure:nested-or-subcommand` | 2 | 0 | 2 | 0 | 0 |
| `label:validate:custom-predicate` | 1 | 0 | 2 | 0 | -2 |
| `label:validate:enum-of-values` | 1 | 0 | 1 | 1 | 2 |

**`source:file-or-config` did not win.** Under the world's labels it has 6 items and would score 6. Under code grouping its 6 items fall into 4 classes (docs rendering 3, completion 1, presence 1, inheritance 1), because the label joined unrelated behaviours. Even scored as one group it stays below the chosen group (6 against 10); with equal weights (1 each) it would be 3 against 4. Its items need effects outside the pure set (time, configuration, file reading) and user callbacks, so its operation is large and Lean could not model it.

## Choice

- **Chosen:** `g:text-layout:call`: `task:step3b:format-help-list`, `task:step3c:format-help-list`. Two Harbor-ACCEPTED model-led tasks for one behaviour: rendering a list of items as wrapped, bulleted text.
- **Stopping rule:** 2 demand items, so no single-item exception.
- **Held-out:** `task:step3b:format-help-list`, chosen by `random.Random(20261201).choice` over the sorted item ids.
- **Disclosure (PR-D5):** this session had read the held-out item's rendered tests before the split. PR-D6 says how the operation's interface was drafted without that knowledge.
