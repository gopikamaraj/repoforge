# Stage 5.3 evidence: tracing does not change factory output

`max-uses` (spec `specs/click/new/max-uses.ir.yaml`) built four times from this worktree: `scripts/research/pipeline.py` then `repoforge task build`. Builds 1-2 with tracing off, 3-4 with `REPOFORGE_TRACE=1` (each traced build wrote one trace run of 42 events; the untraced builds wrote none). SHA-256 prefixes below; full hashes in the run's `byte-identity.json` (scratch).

Log:

```
b1-off untraced pipeline exit 0 280s
b1-off task build exit 0 124s
b2-off untraced pipeline exit 0 145s
b2-off task build exit 0 190s
b3-on traced pipeline exit 0 285s
b3-on task build exit 0 206s
b4-on traced pipeline exit 0 280s
b4-on task build exit 0 153s
b1-off contract 9 files; identical to b1-off
b1-off pkg 15 files; identical to b1-off
b1-off evidence 36 files; identical to b1-off
b2-off contract 9 files; identical to b1-off
b2-off pkg 15 files; 1 differ: ['click-max-uses/repoforge-build.json']
b2-off evidence 36 files; 23 differ: ['06/max-uses/mutants/m1-flip-precedence-tag-src/junit.xml', '06/max-uses/mutants/m1-flip-precedence-tag-src/pytest-output.txt', '06/max-uses/mutants/m2-shift-boundary-tag-uses/junit.xml', '06/max-uses/mutants/m2-shift-boundary-tag-uses/pytest-output.txt', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/junit.xml', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/pytest-output.txt', '06/max-uses/mutants/m4-drop-validate-tag-min/junit.xml', '06/max-uses/mutants/m4-drop-validate-tag-min/pytest-output.txt']
b3-on contract 9 files; identical to b1-off
b3-on pkg 15 files; 1 differ: ['click-max-uses/repoforge-build.json']
b3-on evidence 36 files; 23 differ: ['06/max-uses/mutants/m1-flip-precedence-tag-src/junit.xml', '06/max-uses/mutants/m1-flip-precedence-tag-src/pytest-output.txt', '06/max-uses/mutants/m2-shift-boundary-tag-uses/junit.xml', '06/max-uses/mutants/m2-shift-boundary-tag-uses/pytest-output.txt', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/junit.xml', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/pytest-output.txt', '06/max-uses/mutants/m4-drop-validate-tag-min/junit.xml', '06/max-uses/mutants/m4-drop-validate-tag-min/pytest-output.txt']
b4-on contract 9 files; identical to b1-off
b4-on pkg 15 files; 1 differ: ['click-max-uses/repoforge-build.json']
b4-on evidence 36 files; 23 differ: ['06/max-uses/mutants/m1-flip-precedence-tag-src/junit.xml', '06/max-uses/mutants/m1-flip-precedence-tag-src/pytest-output.txt', '06/max-uses/mutants/m2-shift-boundary-tag-uses/junit.xml', '06/max-uses/mutants/m2-shift-boundary-tag-uses/pytest-output.txt', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/junit.xml', '06/max-uses/mutants/m3-shift-boundary-tag-min-min/pytest-output.txt', '06/max-uses/mutants/m4-drop-validate-tag-min/junit.xml', '06/max-uses/mutants/m4-drop-validate-tag-min/pytest-output.txt']
contract vs committed (git diff --stat): contracts/research-ir/max-uses/contract.toml       | 16 +++----
 contracts/research-ir/max-uses/test_feature.py     | 13 +++++-
 .../wrong/m3-shift-boundary-tag-min-min.diff       | 51 ----------------------
 3 files changed, 20 insertions(+), 60 deletions(-)
```

## Contract written by the pipeline

| file | b1-off | b2-off | b3-on | b4-on | same in all four |
|---|---|---|---|---|---|
| `contract.toml` | 4b71b6327f62 | 4b71b6327f62 | 4b71b6327f62 | 4b71b6327f62 | yes |
| `instruction.md` | c140b3a900ae | c140b3a900ae | c140b3a900ae | c140b3a900ae | yes |
| `reference.diff` | c0d6da76f7bc | c0d6da76f7bc | c0d6da76f7bc | c0d6da76f7bc | yes |
| `spec.ir.yaml` | 363309b9772c | 363309b9772c | 363309b9772c | 363309b9772c | yes |
| `test_feature.py` | 159f8c043946 | 159f8c043946 | 159f8c043946 | 159f8c043946 | yes |
| `wrong/m1-flip-precedence-tag-src.diff` | 86e80fd8c789 | 86e80fd8c789 | 86e80fd8c789 | 86e80fd8c789 | yes |
| `wrong/m2-shift-boundary-tag-uses.diff` | b77f9e225c10 | b77f9e225c10 | b77f9e225c10 | b77f9e225c10 | yes |
| `wrong/m4-drop-validate-tag-min.diff` | f76d4c951cd4 | f76d4c951cd4 | f76d4c951cd4 | f76d4c951cd4 | yes |
| `wrong/m5-alter-error-field-too-many-msg-option.diff` | a7b8be134ce8 | a7b8be134ce8 | a7b8be134ce8 | a7b8be134ce8 | yes |

## Task package written by `task build`

| file | b1-off | b2-off | b3-on | b4-on | same in all four |
|---|---|---|---|---|---|
| `click-max-uses/.gitignore` | 9a8dd8d9b6c3 | 9a8dd8d9b6c3 | 9a8dd8d9b6c3 | 9a8dd8d9b6c3 | yes |
| `click-max-uses/README.md` | e68f84a97665 | e68f84a97665 | e68f84a97665 | e68f84a97665 | yes |
| `click-max-uses/environment/Dockerfile` | 93e59399452d | 93e59399452d | 93e59399452d | 93e59399452d | yes |
| `click-max-uses/instruction.md` | c140b3a900ae | c140b3a900ae | c140b3a900ae | c140b3a900ae | yes |
| `click-max-uses/repoforge-build.json` | 8df091aea01d | 1cf9188bc46c | 4154aa3558d7 | 4bc4363c1b82 | NO |
| `click-max-uses/solution/patch.diff` | c0d6da76f7bc | c0d6da76f7bc | c0d6da76f7bc | c0d6da76f7bc | yes |
| `click-max-uses/solution/solve.sh` | b2c3e94258de | b2c3e94258de | b2c3e94258de | b2c3e94258de | yes |
| `click-max-uses/task.toml` | c89d46a3b591 | c89d46a3b591 | c89d46a3b591 | c89d46a3b591 | yes |
| `click-max-uses/tests/Dockerfile` | b65a64209f91 | b65a64209f91 | b65a64209f91 | b65a64209f91 | yes |
| `click-max-uses/tests/feature_tests.txt` | 5d5b45d2f07c | 5d5b45d2f07c | 5d5b45d2f07c | 5d5b45d2f07c | yes |
| `click-max-uses/tests/regression_baseline.txt` | a5bc07c18c9e | a5bc07c18c9e | a5bc07c18c9e | a5bc07c18c9e | yes |
| `click-max-uses/tests/score.py` | d4b0017f36d1 | d4b0017f36d1 | d4b0017f36d1 | d4b0017f36d1 | yes |
| `click-max-uses/tests/test.sh` | dc26b71474c9 | dc26b71474c9 | dc26b71474c9 | dc26b71474c9 | yes |
| `click-max-uses/tests/test_feature.py` | 159f8c043946 | 159f8c043946 | 159f8c043946 | 159f8c043946 | yes |
| `click-max-uses/tests/verifier.json` | 6e53147f0bd0 | 6e53147f0bd0 | 6e53147f0bd0 | 6e53147f0bd0 | yes |

`repoforge-build.json` is the build record: build id, `built_at`, Docker image ids, durations, log paths and the contract path. It differs between the two untraced builds exactly as between the traced ones, so the difference is not caused by tracing. Every file of the task itself is byte-identical across all four builds.

The pipeline evidence (Docker junit/pytest output under `evidence/`) differs in 23 of 36 files between the two untraced builds as well (timings in the test output), and is identical in structure.

Note: the rebuilt contract differs from the one committed in Phase 0 (`contract.toml`, `test_feature.py`, and the chosen wrong patches). All four builds agree with each other, so this is earlier generator drift (later phases changed the deriver, e.g. P3-D13), not tracing. The committed contract was restored after the check.
