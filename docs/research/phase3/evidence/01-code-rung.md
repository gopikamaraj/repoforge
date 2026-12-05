# Stage 1: the code rung

## What was built
| piece | where | provenance |
|---|---|---|
| model access through the hackathon's drafting client (`load_settings` → `OllamaBackend` → `Drafter`); local backend only; budget, call log, one-request lock | `src/repoforge/synth/model.py` | code |
| the rung: context selection, prompt, strict edit parser, applier, leak check, counterexample loop | `src/repoforge/synth/llm_patch.py` (repo-agnostic) | code |
| click hooks: anchors per op kind, instruction intro, compact spec, test module, counterexample describer | `src/repoforge/adapters/click_bindings/llm_hooks.py` | code |
| ladder: binding and search first; the model only for what they leave unresolved, or alone (`ladder=("llm",)`) | `src/repoforge/synth/compile.py` (`compile_feature`, `_llm_rung`) | code |
| replay integration: leak guard (forbidden lines), upstream line overlap, model flags | `src/repoforge/synth/replay.py`, `scripts/research/replay.py` (`--model`, `--model-only`) | code |
| model-written wrong solutions (Stage 3) | `src/repoforge/synth/llm_mutant.py` | code |

Every accepted model patch records:
- its rung (`llm`);
- the model (`gemma4:26b`) and the seed (20261201);
- each round's prompt SHA-256 and the number of rounds and calls;
- tokens and seconds.

Every call is one line of `model-calls.jsonl`, with the full redacted record under `workspace/p3-drafts/`.

## Design, as built (decisions in DECISIONS.md)
- **Context (P3-D4).** The anchor functions for the spec's ops, resolved at the target checkout, plus the files of the API owners. The whole files are rendered, then whole functions are dropped, furthest from the anchors first, down to 22,000 estimated tokens. Each dropped function leaves a `# [omitted: …]` marker, and the dropped list is recorded per run.
- **Edit format (P3-D5, P3-D12).** SEARCH/REPLACE blocks under `FILE:` lines. Format 2 lets one `FILE:` line cover the blocks after it. The parse is strict: prose, unknown paths, unterminated or empty blocks are rejected. Each SEARCH text must occur exactly once in the current file.
- **Counterexample loop (P3-D5).** At most 4 rounds. Rounds are cumulative, and the next prompt shows the edited source. Only the first failing case goes back: its invocation, the interpreter's expected outcome and pytest's assertion lines. Never test source, never the list of tests.
- **Acceptance (P3-D6).** The full interpreter-derived module passes locally. Regressions and upstream fail-to-pass tests are judged afterwards by the replay or the task pipeline.
- **Leak check (P3-D10, P3-D15).** Every prompt is checked, before it is sent, against the lines only C could tell the model: its message, the code lines it adds that occur nowhere at the parent, and the test lines it adds. Lines in the spec or its instruction (allowed sources), at the parent, or in the model's own earlier answers are not forbidden. A hit refuses the prompt, and the check and its counts are recorded per round.
- **Repeated prompt (P3-D7, P3-D16).** A byte-identical prompt is not re-sent. Stage 1 showed the model is not deterministic on long prompts, so this is a known downward bias.

## Unit tests (no model needed)
`tests/research/test_llm_patch.py`: **27 pass**. They cover:
- the parser: formats 1 and 2, and each rejection kind;
- the applier: unique match, missing or ambiguous SEARCH, order;
- the leak check;
- context selection: whole functions only, furthest first, files without anchors first, deterministic;
- failure parsing: assertion lines, never source;
- the loop with a scripted model: malformed, then wrong, then right; stopping at the round cap; refusing a leaking prompt.

The whole research suite: 266 pass (last run, after Stage 7 spec work).

## First run on a real commit
3d029e03, model-only at its parent (`01/trial/`):
- accepted in **1 round** (1 call, 17,690 input and 126 output tokens, 14.5 s);
- replay verdict **encodable**: faithful, f2p 1/1, 0 regressions;
- the patch is the model's own guard (`if not (self.count and not self.multiple)`), with 0% line overlap with upstream.

## Reproducibility (Stage 1.7)
5 specs accepted in Stage 2, each run twice from scratch (`01/reproducibility.json`, `scripts/research/p3_repro.py`):

| spec | run 1 | run 2 | identical accepted patch |
|---|---|---|---|
| 1b0e19f5 | accepted, 1 round | accepted, 1 round, **same prompt** | no |
| 2c70a0c1 | accepted, 1 round | accepted, 1 round | **yes** |
| 3d029e03 | accepted, 1 round | accepted, 1 round | **yes** |
| 8967b81b | accepted, 3 rounds | accepted, 1 round (same first prompt) | no |
| bf1e8be9 | accepted, 1 round | accepted, 2 rounds (same first prompt) | no |

**Rate: 2/5.** All 10 runs were accepted. The patches differ even when the prompt is byte-identical, so temperature 0 and a fixed seed do not make the server deterministic for prompts of about 20,000 tokens (P3-D16). The deterministic rungs are unaffected: spec, oracle, tests, instruction and mutant semantics are reproducible by construction. Only which correct patch the model writes varies, and every one is accepted by the same code.
