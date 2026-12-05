# World Context Engine — blockers

## B1. Model calls paused by the owner (resolved)

- **The pause:** at about 10:33 UTC on 2026-11-30, after 206 calls, the owner said "pause" and "stop using local LLM now". The model-free parts were finished (WC-D10).
- **The resumption:** the owner then gave a new Ollama endpoint, and all model-dependent work ran on `gemma4:31b` (WC-D11): 330 more calls, 536 in all.

## B2. Stage 7: no gap maps onto the catalogue (open)

- **What happened:** none of click's 13 novel gaps maps onto the IR catalogue, so no new task was generated.
- **The blocking behaviours** (`evidence/07-tasks.md`): completion controls, documentation generation, conditional defaults, combined argument-count validators, suggestions and error reporting. The catalogue cannot express any of them. Adding operations was out of scope for this step.
- **A second wall, behind this one:** the generator's existing surfaces are saturated under the conservative duplicate rule. Specgen2's three counted tasks took Path, Choice and Context. So a mappable gap would probably also need a new owner surface (IntRange is the nearest, but the interpreter and the Lean model do not yet convert it).
- **What would move it:** first, the highest-ranked catalogue gaps; then a new owner surface per counted task.
