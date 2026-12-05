# Tier promotion — decisions

- **PR-D1. Model: `gemma4:31b`.** The owner's endpoint (the one the world run used, WC-D11) lists no `gemma4:26b`; it lists `gemma4:31b`, the documented failover. The URL is passed as an environment variable from the git-ignored `workspace/promote-env.sh`; logs show only `https://host#4b67dd84`. The main worktree's settings file is not read (no other server's access headers go to this host). Every line of `evidence/model-calls.jsonl` names the model.

- **PR-D2. Demand sources.**
  - *Model-led tasks:* the prompt names the local flow (Step 3b, Step 3c). Two local-flow contracts were Harbor-ACCEPTED: Step 3b's `format-help-list` (validation `20261125T162936Z-81b3be`) and Step 3c's `format-help-list` (`20261126T145359Z-6d2c00`). They are two different contracts (different signatures, rules and case tables) for the same idea, so they are two items. The Step 3 tasks drafted by Gemini and claude-cli are not local-flow tasks and are left out.
  - *World catalogue gaps:* the 10 click gaps for which the model proposed no mapping (`world/mappings/click.json`).
  - *World candidates rejected for a missing operation:* the 3 click gaps whose proposed mapping the interpreter or the grounding check refused.
  - Only click was mapped in the world run (zod and the blind repo have gaps but no mappings), so there are 15 items.

- **PR-D3. Grouping by code.** The behaviour class is the first matching class of a fixed lexicon (`promote/lexicon.json`) over the item's name and rule text. The example shape is the dominant (input, outcome) pair of its examples or cases (`cli`/`call`/`decl`, `error`/`text`/`value`). Items with the same class and input shape form a group. The model may then name merges by group id; code refuses unknown ids and merges across input shapes. The world engine's own missing-behaviour labels (which the world results call loose) are scored as reference groups only.

- **PR-D4. Score, fixed before scoring.** `S = 2·items + 3·verified − 2·size + 2·lean`.
  - *size* (1 small … 3 large): 1, +1 if an item carries an effect outside {pure, reads-input, raises-error, writes-output}, +1 if its rule needs a user-supplied callback.
  - *lean*: 1 when size is 1 (pure, first-order: the Lean IR can model it).
  - Eligible: ≥ 2 items. Ties: verified, items, smaller size, id.
  - Verified tasks weigh more than world gaps because only they carry a Harbor-checked case table; world examples are peer-library snippets.

- **PR-D5. Disclosure: material seen before the split.** Before the split was coded, this session read Step 3b's `format-help-list` instruction and rendered feature tests (its 6 cases) and Step 3c's instruction (its 2 rule examples), while looking for the local flow's accepted tasks. It did not read Step 3c's case table. The world gaps' rule texts were read; their examples were not. If the held-out item is one whose material was seen, the held-out check is weaker than the prompt intends, and the results say so.

- **PR-D6. The operation's interface is drafted by the model, from the calibration item only.** Because of PR-D5, this session could not design the operation without knowing the held-out item. The model has no memory of it, so it drafted the interface (`promote/op-draft.json`, `scripts/research/promote_draft_op.py`, 1 call) from Step 3c's API, rules and case table, plus a generality requirement that names no other item. The implementation follows the draft. Changes after it are allowed only when a calibration disagreement on a non-held-out item forces them (Stage 3 triage), and each is recorded with the case that forced it.

- **PR-D7. Baseline suite in this worktree: 778 passed, 1 failed, 5 skipped.** The failure and 4 skips need target checkouts in `workspace/` (a click clone at the pin), which this worktree does not have; making one needs web access, which this step forbids, and copying one from another worktree would touch it. The final suite is compared with this baseline, and the failure is reported, not hidden.

- **PR-D8. Disclosure: the session's own prompt shaped the drafted value language.** The op-draft question (PR-D6) told the model that "a parameter's value in a spec is either a literal or a reference to one of the function's arguments", and its form check required exactly one of the two. The model's **first** answer bound `bullet_prefix` to the template `"{bullet} "` *and* the argument `bullet`. The check rejected it, and the retry (2 calls in all) gave the literal `"- "`. So v0's missing concatenation, which F1 fixed in Stage 3, was induced by the session's constraint rather than chosen by the model. The held-out result does not depend on this: a `{bullet}`-style template still cannot repeat a space `indent` times. Both tries are in `promote/decisions/s2.jsonl`.

- **PR-D9. The freeze digest covers the operation's code only.** At the freeze, the digest also covered the package's `PROPOSAL.md`. Correcting a fact in that document (PR-D8: the draft took 2 calls, not 1) would then have reported the operation as changed when no code had changed.
  - **The change:** the digest is now taken over the package's `.py` files and `ir/function.py`.
  - **How it was set:** the value (`625afa91…`) is computed from the files as committed at the freeze commit `55ae2bc` (`git archive`), and equals the current one.
  - **Independent check:** `git diff 55ae2bc -- src/repoforge/ir/extensions/wrap_bulleted_list/ src/repoforge/ir/function.py` shows that no code changed; the only change is the proposal document.
