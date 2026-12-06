# v1.8.2 report (written after the tag; this commit is not in the tagged tree)

**Nothing was pushed. No model was called.** Sun 6 Dec 2026, about 01:40 IST.

## Not done

- **README verify row 7 (rebuild byte for byte) was not run** on the v1.8.2 tree. It needs Docker, and free memory
  stayed at 1.7 to 2.5 GB, under the 3 GB rule; it waited about 20 minutes and was given up. It passed on v1.8.1's
  tree. Part E changed no contract and no package.
- **Row 8 skipped:** it would have waited on memory.
- No Docker build with `--chooser` or `--no-model` was run from this tree.

## Part E

| item | result |
|---|---|
| copy from `research/factory-set` (18a7c545), no merge | 13 packages with contracts and evidence in `examples/factory-set/`; report, VERIFY, DECISIONS in `docs/research/factory-set/`; the `--chooser` profile, gates and tests. Package, contract and evidence files byte for byte the same; only `set.json`, `MANIFEST.json`, `SUBMISSION_SET_B.md` rewritten by script |
| one implementation of `--no-model` and the strength gate | v1.8.1's `intent/heuristic.py` removed; strength gate is one module (V182-D2) |
| set A and `tasks/MANIFEST.json` | unchanged; set B marked `counted: false` |
| older specs | all 319 committed specs render as before (V182-D4) |
| raw Harbor archives of set B | none in the copy |
| README | `--chooser`, `--no-model`, set B with the caveat |

## Checks

- **Full suite twice** (`-m "not docker and not network"`): 1122 passed, 1 skipped, 0 failed, both times. After the
  last document commit the unit and security tests were rerun: all passed.
- **Fresh clone of the public tree** (one parentless test commit, `requirements.lock` with hashes; click cloned from a
  local copy at the pin, not from GitHub): 1099 passed, 24 skipped, 0 failed; tree clean.

| row | result |
|---|---|
| 1 | five parts listed |
| 2 | reward 0.0 (75 s) |
| 3 | reward 1.0 (80 s) |
| 4 | reward 0.763636 (75 s) |
| 5 | `YES` |
| 6 | `Build completed successfully` (82 jobs, 182 s) |
| 7 | **not run** (memory) |
| 8 | skipped |

- **Identity scan** (`scripts/release/identity_scan.py`: account name and short form, home path, machine name, domain,
  UTF-16, base64, inside archives): **0 hits** in the ZIP (18,538 files) and in the snapshot's archive. Control: one
  withheld archive gives 7 account-name and 7 home-path hits.
- **Secret scan** of the public tree: no token, key or `.env` assignment. 58 path-shaped matches are placeholders
  (`/home/agent`, `/home/u`, `C:\Users\someone`, `C:/Users/a`) and 5 tunnel addresses are test fixtures.
- Docker priority: no container of another session was running at any Docker step.

## Release

- Tag `v1.8.2-submission` (object `f46e942a`) on `117c013e`. Older tags unmoved.
- ZIP `dist/repoforge-submission.zip`: **78,379,280 bytes**, 18,538 files, SHA-256
  `eedacf95b8eb09ed22bcba1fd44e09cad4340be685880b6731972bc030dbb4cc`; `verify_zip.py` 0 problems. The v1.8.1 ZIP is kept
  as `dist/repoforge-submission-v1.8.1.zip`.
- `git ls-remote https://github.com/gopikamaraj/repoforge`: exit 0, no refs (empty).
- **Snapshot commit `510104aa093e3d06ae0fd6531aa4b8b3400b8cbc`**: no parent, tree `7f69eff6`, author, committer and
  tagger `gopikamaraj <gopikamaraj@users.noreply.github.com>`; the tag's tree without 123 `evidence/**/*.tar.gz`.
  Annotated tag `submission-v1.8.2-public` (object `06029cd3`); `public/main` moved to it from `5a64188c` (still
  reachable from `submission-v1.8-public`; do not push that).

To publish (not done):

```bash
git ls-remote https://github.com/gopikamaraj/repoforge     # must print nothing
git push https://github.com/gopikamaraj/repoforge refs/heads/public/main:refs/heads/main
git push https://github.com/gopikamaraj/repoforge refs/tags/submission-v1.8.2-public
```

## For the deck

**Set A (counted): 18 tasks, click 8.5.1 only; 16 feature, 2 change; 12 behaviour families.** Families are the `family`
field of `tasks/MANIFEST.json` (`tasks/SUBMISSION_SET.md` has no family column; `PITCH_NUMBERS.md` states 12).

| family | tasks | which |
|---|---|---|
| validation | 5 | variadic-min, count-cap, value-pattern, trim-value-min-size-value-regex, trim-whitespace |
| declaration check | 2 | env-presence, envvar-first |
| help | 2 | option-example, count-range |
| accumulation | 1 | max-uses |
| computed default | 1 | default-context |
| context state | 1 | pass-meta-key-factory |
| cross-parameter | 1 | all-or-none |
| diagnostic output | 1 | format-test-result |
| error reporting | 1 | missing-prerequisite-error |
| parsing | 1 | key-value |
| text layout | 1 | format-help-list |
| transform | 1 | strip-value |

| by tier | count | | by origin (`SUBMISSION_SET.md`) | count |
|---|---|---|---|---|
| deterministic | 8 | | spec-compiled (hand-specced) | 8 |
| hybrid | 6 | | Phase 5 (advisor) | 3 |
| model-led | 4 | | specgen round 2 | 3 |
| | | | LLM-first flow | 4 |

Who wrote the spec: Claude Code sessions 11; model-chosen from code lists (gemma4:26b) 3; no spec (model-led) 4.
Reference examples, shipped and not counted: 3.

**Set B (shown, not counted): 13 tasks**, all accepted by Harbor; new parameter types from 5 rules; 5 families
(normalise-trim 5, normalise-case 5, pattern 1, source 1, other 1); 12 with two or more interacting rules; attach point:
option 5, argument 4, repeatable option 4; chosen by the deterministic chooser 7, by `gemma4:31b` 6; gaps cited 2
("combine multiple argument validation rules" 10, "restrict values to custom enums" 3); every wrong solution fails at
least 4 feature tests.
