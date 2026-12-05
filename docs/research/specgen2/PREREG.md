# Pre-registration: the round-2 duplicate measure

**Frozen** by the commit that adds this file, on Sun 29 Nov 2026 at 22:26 IST (the commit time of fdc26e1; corrected from an earlier misstatement, see the next commit).
- No generated task had been scored when it was written.
- Round 1's six generated tasks are not in the calibration set, and were not scored with S_struct or S_behav before the freeze.
- After this commit, the measure, the thresholds, the decision below and the targets do not change.
- If a bug in the measure is found later, it is fixed, **everything** is re-scored with both versions (the calibration items included), and both are reported.

**Code (frozen):**
- `src/repoforge/specgen/similarity.py`: the measure;
- `scripts/research/sg2_calibrate.py`: calibration;
- `scripts/research/p2_d7.py` and `repoforge.packaging.variation.measure`: S_site, round 1's measure, unchanged.

## The measure

For every pair of tasks:
- **S_site**, round 1's code-site measure unchanged:
  - `max(function-level D7 Jaccard, changed-line Jaccard)`;
  - the function-level part is the Jaccard of the functions the references touch;
  - the changed-line part is `p2_d7.line_elements`, with fresh identifiers normalised to `<new>`;
  - the strict gate flags a pair when `S_site ≥ 0.5`.
- **S_struct**, IR structure:
  - **Nodes:** every op except `read_source`, and except a `resolve_precedence` in the standard order `cli > env > config > default`, which every parameter has. Also the `format_error` nodes those rules word their errors with, and the parameters they act on.
  - **Labels:** op type and kind only, with no names, values or messages. Examples: `validate:range`, `transform:strip`, `help:extra:attr`, `accumulate:count:capped`, `precedence:reordered`, `format_error:usage:2`.
  - **Parameter labels:** `param:<kind>:<domain>`, where the domain is `items`, `count` or the type; a type the spec itself declares is `new-type`.
  - **Edges:** typed `acts`, `error` and `data`.
  - **Score:** Weisfeiler–Lehman relabelling to depth 2, then the multiset Jaccard of the labels of depths 0–2.
- **S_behav**, behaviour:
  - **Signature:** each rule node gets `kind`, `trigger` and `outcome` tokens, plus one `source` token for each source involved.
  - **Kind:** the label above.
  - **Trigger classes:** count, presence, value-range, pattern, source, combination, help-request, declaration.
  - **Outcome classes:**
    - an error, as `error:<class>:<exit code>`;
    - value-transform;
    - value-selection;
    - help-change;
    - state-exposed;
    - definition-error;
    - prompt.
  - **Score:** the multiset Jaccard of all signature tokens.
- **Rule:** a pair is a duplicate when `S_site ≥ 0.5 AND max(S_struct, S_behav) ≥ τ`. If either task has no IR spec, the pair falls back to the strict gate.

## Calibration

**Tasks:** all 31 accepted contracts (`contracts/**/contract.toml`, 465 pairs), 21 of them with IR specs.

**Positives, which must all be flagged:**
- **Known duplicates (from the prompt):** together-with vs conflicts-with, and envvar-default vs envvar-first.
- **Synthetic controls**, made by code from each of the 21 IR specs, so 63 in all:
  - **rename:** every declared name changes: parameters, option declarations, new API keywords and new type names;
  - **value:** every limit and value changes: bounds, caps, clamp bounds, choices, defaults, non-boolean API arguments and patterns;
  - **message:** the literal text of every error template is reworded.

  Each control's reference is the original reference with the same substitution applied to its added lines. Its S_site is therefore measured on code, not assumed.
- **Judged duplicates**, hand labels, below.

**Negatives:**
- **Strict-distinct pairs:** 449 pairs the strict gate already calls distinct (`S_site < 0.5`). The rule requires `S_site ≥ 0.5`, so it can never flag these. **They cannot inform τ**, which is why the judged set exists.
- **Judged distinct pairs.**

**Judged set.** Hand labels of all 16 pairs the strict gate flags, made by this Claude Code session (the person rung).
- They were committed in `ce3caa9` (`evidence/calibration-labels.json`) **before any S_struct or S_behav score was computed**.
- **The labelling rule:** a pair is a duplicate when a solver who implemented one would have implemented the other's behaviour up to names, values, wording or source order.
- **Result:** 7 duplicates (3 same-task pairs, 3 prompt pairs, and option-example vs option-hint) and 9 distinct.

**Pre-freeze fixes**, all found by calibration (SG2-D4, SG2-D5):
- The rename generator also renamed schema keys.
- The message generator replaced a lone `.` in code.
- `S_struct` used a declared type's class name in parameter labels, so it was not invariant under renaming.

## Result (`evidence/calibration-scores.json`, `evidence/calibration-confusion.md`)

| Category | Expected | n | τ=0.1 | τ=0.2 | τ=0.25 | τ=0.3 | τ=0.5 | τ=0.6 | τ=0.8 | τ=1.0 | strict gate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| known duplicate (prompt) | duplicate | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 0 | 0 | 2 |
| judged duplicate | duplicate | 5 | 5 | 5 | 5 | 5 | 5 | 4 | 4 | 4 | 5 |
| control: rename | duplicate | 21 | 19 | 19 | 19 | 19 | 19 | 19 | 19 | 19 | 19 |
| control: value | duplicate | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 |
| control: message | duplicate | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 |
| judged distinct | distinct | 9 | 7 | 5 | 4 | 3 | 3 | 1 | 1 | 0 | 9 |
| strict-distinct pair | distinct | 449 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

- **No τ flags every positive.**
  - The rename controls of duration and key-value have S_site 0.359 and 0.143. Renaming a task's new class (Duration, KeyValue) changes every function it touches, so the site measure, keyed by function name, sees different code.
  - Their S_struct and S_behav are both 1.0, but the rule requires `S_site ≥ 0.5`, so no τ reaches them. The strict gate misses them too.
- **The measure is also weak where it can act.**
  - envvar-default vs envvar-first is a known duplicate, but it has `max(S_struct, S_behav) = 0.219`. The two tasks share only the reordered precedence; envvar-default adds two activations and three help items.
  - Catching it needs τ ≤ 0.219, and at τ = 0.2 the measure flags 5 of the 9 judged-distinct pairs.

## Decision (binding)

**The pre-registered measure fails calibration.** By the rule set in advance, **the strict gate is the only gate for this round.**

- **Counted generated task:**
  - Harbor ACCEPTED;
  - Lean-certified where its ops are covered;
  - `S_site < 0.5` against every accepted task and every task generated earlier in the run.
- **Information only, reported beside every task:** the pre-registered verdict at **τ = 0.2**.
  - This τ is the one the calibration rule chooses once the two positives no τ can reach are set aside: every other positive flagged, then the fewest false flags, then the smallest τ.
  - It failed calibration and counts for nothing.
- **Strict-gate blind spot:** the strict gate also misses renamed new classes. A generated task that adds a new class is checked by hand against the existing new-class tasks (duration, key-value, missing-prerequisite-error) and reported.

## Targets (copied from the prompt; "counted" is per the decision above)

| Measure | Target |
|---|---|
| **Counted generated tasks** (ACCEPTED, Lean where covered, not a duplicate under the gate in force: the strict gate, per the decision above) | **≥ 3** (headline) |
| Generated tasks distinct under the strict round-1 gate | ≥ 1 |
| Generated task with 2–3 interacting rules, counted | ≥ 1 |
| Calibration: known duplicates and synthetic controls flagged | 100%. **Not met: the AND rule flags 68 of 70 at its best τ; the 2 renamed-new-class controls are missed at every τ.** |
| Lean certification where ops are covered | 100% |
| Spec replays from its own decision log (no recorded-choice fallback) | 100% |
| Rebuild twice, identical | 100% |
| Manual edits to generated output | 0 |
| Model calls | ≤ 400 |
