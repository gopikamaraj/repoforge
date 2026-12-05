# Merge of `research/phase5` into `research/specgen`

- **Base:** `research/specgen` was created from `research/lean` (139553c).
- **Merged:** `research/phase5` (6944c5d), with `git merge --no-ff`, as the owner approved for this new branch only.
- **Preconditions, checked first:** `docs/research/phase5/PHASE5_RESULTS.md` is committed on `research/phase5`, and the `repoforge-debug` working tree was clean (0 changed files).

## Conflicts and how they were resolved

| File | Conflict | Resolution | Changes how a flow behaves? |
|---|---|---|---|
| `ARCHITECTURE_DECISIONS.md` | Both branches appended an ADR at the end, both numbered **ADR-R5**: Lean certificates, and Phase 5's code-creating edits | Kept both, Lean first then Phase 5. The Lean ADR is renumbered **ADR-R6**; Phase 5's keeps ADR-R5 | no (documentation) |
| `KNOWN_LIMITATIONS.md` | Both branches appended a section at the end | Kept both, Lean then Phase 5 | no (documentation) |

## Merged without a conflict, and checked

- **`src/repoforge/stepper/capture.py`:** both branches changed it, in different functions, and the result keeps all three changes:
  - Phase 5's blob-store race fix (`Blobs.put` retries `os.replace` on Windows);
  - Phase 5's `_safe_env` prefixes (`ADVISOR_`, `P4_`);
  - the Lean branch's UTF-8 decoding in `_git`.
- **Flow behaviour:** no code conflict needed a choice, so no flow's behaviour was decided by the merge. Stage 0's baseline re-runs the suite and a max-uses session with `certify` on the merged tree.
