# Stage 0: what already exists (Sat 5 Dec; no model, no Docker)

Base: v1.7.2 plus the intent-synthesis code (FS-D1). "Works?" says how it was checked: **run** = executed in this
session; **read** = read in the code; **recorded** = in the branch's committed evidence, not re-run here.

| # | Claim | Where | Works? | Gap |
|---|---|---|---|---|
| 1a | World engine → capability map → repo model | `intent/model.py` `build`; `irloop/brief.py` `capability_map`, `gap_list`; `world/graph/`, `docs/research/ir-loop/repos.json` | run: 13 gaps, 10 with peer evidence; 31 `extend:` anchors | none |
| 1b | Intent synthesis reads the world engine's gaps | `intent/propose.py` `Run.__init__` (anchors = gaps with evidence **plus** `extend:<capability click already has>`) | recorded | **4 of the 5 accepted intent tasks cite no gap**: `commalist`, `hostname`, `ratio`, `port` use `extend:` anchors. Only `label` cites a gap (`scn:restrict-values-to-custom-enums`). Counting those five: 1 gap, 4 `extend:` |
| 1c | Grounding checks the idea answers its gap | `intent/verify.py` `ground` | read | only that cited evidence ids belong to the anchor; **fit between behaviour and gap is not checked** |
| 2a | `factory run` stages, one command | `intent/factory.py` `run` | recorded (eval-intent: 5 accepted) | none |
| 2b | `--replay` without a model | `factory.run(replay=True)`, `factory.compare` | recorded: 68 records, 126 package files identical | not re-run here |
| 2c | A fully model-free new run | `code.code_intent(use_model=...)` exists | read: no CLI flag; `factory.run` never passes it; proposal always calls the model; `--source enumerator` still lets the code step call it | **missing** |
| 3 | Chooser fallback chain (local → deterministic → cloud) | `irloop/llm.py` (one endpoint, one model) | read | **missing** |
| 4a | Instruction text is a pure function of the IR | `synth/instruction.py` `render_instruction` | read: title, goal and API sentences are the spec's `title`, `summary`, `api[].doc` strings. Intent specs build those in code (`menu.assemble`); the model's scenario does not ship | nothing enforces it: any string in the spec would ship |
| 4b | `transform` rules appear in the numbered Rules | `synth/instruction.py` `_rule_lines` | run (read the shipped `commalist` instruction: its Rules list has precedence only) | **missing branch** for strip, lower, clamp |
| 5 | Names fit behaviour | `intent/menu.py` `TYPE_NAMES`, `PARAM_NAMES`, `free_names` | read: the model picks a type name from 18 fixed names; only novelty is checked | **missing** (`CommaList` only trims; `Port` only lower-cases) |
| 6 | Each wrong solution fails enough tests | `scripts/research/pipeline.py` `s_mutants`, `s_contract` | run (read the 5 accepted validations): feature tests failed per wrong solution are 1 to 7; most are 1 or 2 | **nothing enforces a minimum**; only "at least 2 killed" |
| 7 | Rules per task | `intent/menu.py` `choice_problems` allows 1–3; `irloop/brief.py` `interacting_rules` measures | recorded: eval-intent certified 10 single-rule specs and 1 with 2 interacting | allowed but not preferred; none of the 5 accepted tasks has 2 |
| 8 | Provenance labels per spec source | `menu.assemble` writes `provenance: search`; `build.py` `provenance.json` writes `model: gemma4:31b` | read | no chooser per decision, no run id in the spec; "search" hides that a model chose |

Other facts that shape set B:

- **Few surfaces are open.** The duplicate gate (`model/click/gate.json`, code) leaves only a new parameter type (option,
  argument, repeatable option), `help-show` on arguments and `group-together`. Every plain `Option` keyword is closed by
  set A's code sites. Set B will therefore be mostly "new parameter type" tasks.
- The wrong solution `flip-precedence` breaks the standard source order, which is not the feature's own rule.
- `tests/research/test_intent.py`: 8 passed in this session.
