# Package runner blockers

None so far.

## UB1 (found in Stage 4, not caused by this branch): `tasks/MANIFEST.json` `package_sha256` is stale in v1.6
All 21 `package_sha256` values in the v1.6 manifest are the hashes from before commit 2c58e330 ("regenerate 21 packages (rule-6 generator)"), which changed each package's tests after the manifest was written. Recomputing the hash from the files committed in `v1.6-submission` gives a different value for all 21 (checked for step2-conflicts-with: manifest 08ece9412cbf = the hash at commit 77ead27d; tag content 56ab7fe1c4de). So the prompt's check "byte-identical to the manifest hashes" cannot hold as written. What was verified instead (`scripts/ui/verify_packages.py`, output `docs/ui/evidence/byte-identity.json`): all 21 packages hash identically to their content in the tag, and `git diff v1.6-submission -- tasks examples contracts evidence lean/certificates` is empty with no untracked files. The manifest field is NOT corrected here (frozen); the owner should regenerate it in a later release.

**Resolved in v1.7.1:** `scripts/release/manifest_v15.py` regenerated `tasks/MANIFEST.json` (only the 21 `package_sha256` lines changed) and `tests/unit/test_manifest_hashes.py` recomputes every package hash. No package file changed.
