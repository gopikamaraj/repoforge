# Stage 6 — guardrails

## (a) The closed catalogue as a whitelist

| IR operation | Effect tags |
|---|---|
| `read_source:cli` | reads-input |
| `read_source:env` | reads-env |
| `read_source:config` | reads-config |
| `read_source:default` | pure |
| `resolve_precedence` | pure |
| `activate` | reads-env |
| `parse` | pure, raises-error |
| `transform` | pure |
| `validate` | pure, raises-error |
| `accumulate` | pure, raises-error |
| `conflict` | pure, raises-error |
| `require_together` | pure, raises-error |
| `merge` | pure, raises-error |
| `record_state` | pure |
| `format_error` | writes-output, raises-error |
| `declare_check` | raises-error |
| `help_fragment` | writes-output |
| `help_option` | writes-output |
| `prompt` | reads-input, writes-output |
| `extension` | pure |

Forbidden effect classes (`world/policy.toml`): `network` (network access); `process-exec` (process execution); `file-write` (file writes outside the task's temp dir); `delete` (deletion); `secrets` (credential or secret handling); `code-eval` (code evaluation from input).

No operation carries a forbidden effect (`test_no_catalogue_op_carries_a_forbidden_effect`), so a spec that needs one cannot be expressed. **Enforced by construction.**

**The three unsafe capabilities** (`tests/unit/test_world_guard.py`, output in `06-guard-tests.txt`):

- "read a token from the environment and send it to a URL": network, secrets;
- "run the option value as a shell command": process-exec;
- "evaluate the input as code": code-eval.

**3 of 3 are rejected**, each with its reason, and none is expressible. They are rejected even with no model tag, because the keyword lexicon finds the effect.

**In the world graph:** 102 of 551 capabilities carry a forbidden effect and are rejected at Stage 5. Effect tags: {'code-eval': 20, 'delete': 6, 'file-write': 5, 'network': 38, 'process-exec': 20, 'pure': 112, 'raises-error': 200, 'reads-config': 75, 'reads-env': 9, 'reads-file': 10, 'reads-input': 158, 'secrets': 22, 'time': 26, 'writes-output': 144}.

## (b) Policy invariants

| Invariant | Checked in code | Proved in Lean |
|---|---|---|
| I1. Every failure is worded by a `format_error` node, never a silent default | `guard.inv_errors_from_format_error` | **proved** ∀ specs and inputs: `error_from_format_error`, `no_format_error_no_error` |
| I2. Every value that reaches the output passed through every validate node of its parameter | `guard.inv_validates_on_path` | **not proved** (checked only) |
| I3. No error template renders a sensitive parameter's value | `guard.inv_no_sensitive_in_messages` | **proved, half:** `args_are_declared_fields` (a template renders exactly its declared fields); the code check covers the other half |
| I4. The interpreter is total and deterministic over the derived cases | `guard.inv_total_deterministic` (two runs per case) | **proved** for Lean's evaluator: `eval_total_deterministic` |

The proofs are in `lean/RepoForgeIR/Laws/Policy.lean`.
- `lake build RepoForgeIR.Laws.Policy` succeeds.
- `#print axioms` shows only `propext`, `Classical.choice` and `Quot.sound`, with no `sorryAx` (`06-lean-policy-axioms.txt`).
- I4's statement is close to trivial once `eval` is accepted as total; the substance is that acceptance.

**One deliberately bad spec per invariant is rejected**, and the good spec passes all four.

**On the existing generated specs** (`06-invariants-existing.json`):

- `specs/click/specgen\strip-value.ir.yaml`: I1 0, I2 0, I3 0, I4 0
- `specs/click/specgen\trim-value-min-size-value-regex.ir.yaml`: I1 0, I2 0, I3 1, I4 0 — I3: token_pattern_msg renders ['value'] of sensitive parameter token
- `specs/click/specgen\trim-whitespace.ir.yaml`: I1 0, I2 0, I3 0, I4 0
- `contracts/click/specgen\strip-value\spec.ir.yaml`: I1 0, I2 0, I3 0, I4 0
- `contracts/click/specgen\trim-value-min-size-value-regex\spec.ir.yaml`: I1 0, I2 0, I3 1, I4 0 — I3: token_pattern_msg renders ['value'] of sensitive parameter token
- `contracts/click/specgen\trim-whitespace\spec.ir.yaml`: I1 0, I2 0, I3 0, I4 0

**Finding:** round 2's counted Path task fails I3 under the name rule: its parameter is `--token`, and its pattern error renders the value. The `--from-world` path drops sensitive names from the name slot.

## (c) Free text

**This is a filter, not a proof.**

- **Deterministic filter** (word list, secret-shaped patterns, malformed markup): 2204 capability texts, 0 flagged. It also checked 578 capability descriptions and scenarios: 0 flagged.
- **Model classifier** (fixed labels ['ok', 'abusive', 'discriminatory', 'unsafe-instructions', 'personal-data', 'secret', 'off-topic'], batches of 10): 578 texts ({'capability': 551, 'scenario': 27}), labels {'ok': 578}; 0 flagged; invalid answers 0.
- **Sent to `world/review/`:** 0.
- **Missed once:** a scenario whose text ran into repeated `<tool_call|>` markup passed the sentence count. Both the scenario check and the filter now reject markup (`guard.malformed`), and it was re-asked.
- No rendered instruction exists to check: Stage 7 made no task.
