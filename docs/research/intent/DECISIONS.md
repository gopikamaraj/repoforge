# Decisions (intent synthesis)
- IS-D1: continue in `repoforge-irloop` on `research/ir-loop` (as the prompt says). New code in `src/repoforge/intent/`; round 1's `docs/research/ir-loop/` stays unchanged. Environment, endpoint loading and the record/replay layer are round 1's (IL-D2, IL-D3).
- IS-D2: the interrupted README "claims" request on `release/submission` is not part of this run; nothing was written there. Its fresh clone remains in `%LOCALAPPDATA%/Temp/rfv`.

## IS-D3. What the proposal lists contain
Code builds the menu in `src/repoforge/intent/menu.py` (repository vocabulary from `specgen.enumerate`). Names are
offered only if code finds them new; targets and rules are offered only if the rule alone can pass the duplicate gate
(`precheck.py`, result cached in `model/<repo>/gate.json`). In the development run before this filter, 7 of 10 ideas
spent their repairs on targets that no choice could pass. For click the open targets are the new parameter types,
`help-show` on arguments and `group-together`; every plain `Option` keyword is closed by the counted set's code sites.

## IS-D4. Grounding
An anchor is a gap with at least one evidence id, or `extend:<capability>` for a full or partial capability that has
peers and evidence. The idea must cite an evidence id of its own anchor. `extend` anchors are reported separately
from gap anchors.

## IS-D5. Development runs
`docs/research/intent/runs/smoke/` is development, run before the pre-registration; its numbers are not evaluation
results. Defects it found and that were fixed: a repair loop that stopped after one trial, a message template field the
bindings cannot render, anchors without evidence on offer, used type names on offer.

## IS-D6. Memory wait
When only free memory blocks a Docker job, check every minute (was 5). The 3 GB threshold is unchanged, and the 5-minute poll while another session has a container is unchanged. The running dev2 replay keeps the old timing.

## IS-D7. Stage 9: no operation to grow
`eval-intent` logged 7 `needs_new_op` requests. The only purpose shared by at least two of them is a bound on a
string's length (`intent-r1-09`, `intent-r2-07`, and part of `intent-r1-03`). The catalogue already has it
(`validate` with a `length` predicate, `ir/interpreter.py`), so drafting it would add a duplicate and Gate A was not
run. The finding is about the lists, not the catalogue: the model was not offered a length rule on the target it
chose, and asked for it as a new operation. The other requests name different purposes, one idea each.
