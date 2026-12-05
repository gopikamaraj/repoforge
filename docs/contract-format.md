# Feature contract format (`repoforge-contract/1`)

A **feature contract** is RepoForge's input. It describes one coding task: the requirements, a reference implementation, the tests that check it, and patches that look plausible but are wrong. `repoforge task build` turns a contract into a Harbor 0.25 task package. `repoforge task validate` decides whether that package is accepted, using evidence from real `harbor run` runs. The schema is defined in `src/repoforge/contracts/models.py`.

## Layout

One directory per contract:

```
contracts/<repo>/<task-id>/
  contract.toml          the contract itself
  instruction.md         what the agent is asked to do (copied verbatim to the package)
  reference.diff         reference implementation, a `git diff` against the pinned commit
  test_feature.py        feature tests (copied verbatim to the package's tests/)
  wrong/<id>.diff        at least two plausible but incorrect implementations
  repro.py               bugfix tasks only: shows the bug at the pin
```

Every path in `contract.toml` is relative to the contract directory and must stay inside it. Absolute paths, `..` and backslashes are rejected. **Every file must use LF line endings**: a CR byte is rejected, because Windows checkouts would otherwise change patch bytes. `.gitattributes` enforces LF for `contracts/**`.

TOML was chosen over YAML because Python reads it with the built-in `tomllib`, so there is no new dependency, and it is the same format as Harbor's `task.toml`.

## `contract.toml`

```toml
schema_version = "repoforge-contract/1"
instruction = "instruction.md"
reference_patch = "reference.diff"
feature_tests = "test_feature.py"
reproduction = "repro.py"             # required when task.type = "bugfix", otherwise optional

[repo]
url = "https://github.com/pallets/click"
tag = "8.5.1"
commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"   # full 40-character SHA, required
adapter = "click"                                       # name in src/repoforge/adapters/

[task]
id = "conflicts-with"                 # slug; the package becomes <out>/<adapter>-<id>
title = "..."
type = "feature"                      # feature | change | bugfix
description = "..."
difficulty = "medium"                 # easy | medium | hard
expert_time_estimate_min = 45
junior_time_estimate_min = 180
keywords = ["..."]
guard_note = "..."                    # one sentence: what the guard tests protect (required if guards exist)

[task.variation]                      # declared here, measured in docs/variation.md
area = "core-parsing"                 # which part of the code base
rule_kinds = ["source-precedence", "ordering"]   # see below
api_surface = "new-parameter"         # new-parameter | new-type | new-function | changed-behaviour

[task.public_prior_attempt]           # required: can a model have seen a solution?
kind = "rejected_ai_pr"               # none | rejected_ai_pr | closed_pr
issue = "https://github.com/<org>/<repo>/issues/123"    # optional
urls = ["https://github.com/<org>/<repo>/pull/456"]     # empty for "none", at least one otherwise

[[wrong_patches]]                     # at least two
id = "w1-..."
path = "wrong/w1-....diff"
breaks = "the one rule this patch gets wrong"
expect_failing = ["test_name", "..."] # JUnit test names that must fail with an assertion
derived_from = "https://github.com/<org>/<repo>/pull/456"   # optional: must be one of the urls above

[resources]                           # optional; these are the defaults
cpus = 2
memory_mb = 4096
agent_timeout_sec = 1800
verifier_timeout_sec = 600
build_timeout_sec = 900
```

- **`rule_kinds`** values: `source-precedence`, `boundary`, `ordering`, `error-format`, `output-format`, `cross-parameter`, `cross-command`, `parsing`, `state`, `compatibility`.
- **Unknown keys** are rejected everywhere.
- **`public_prior_attempt`** is copied into `task.toml` `[metadata]` (`public_prior_attempt`, `public_prior_attempt_urls`, `upstream_issue`). A wrong patch with `derived_from` is labelled `derived from public rejected PR <url>` in the build record and the validation summary. Only the PR's source change is ported to the pin; its tests are dropped.
- **`reproduction`** is a Python script run in the agent image with networking off. At the pin it must exit 1 and print a line starting `REPRODUCED:`. With the reference patch it must exit 0 and print `FIXED:`. Both outputs are kept in `repoforge-build.json` under `calibration.reproduction`.
- **Guard tests:** feature tests that already pass at the pin. They are allowed (change and bugfix tasks need them to pin what must not change) and recorded in the build record. Every other feature test is a **behaviour** test. The validator enforces both groups separately:
  - **oracle:** every behaviour test and every guard passes;
  - **nop:** every behaviour test fails and every guard passes.

  Reports show the split, for example `nop 0 (behaviour 0/6 pass, guards 7/7 pass)`.
  - A build in which no feature test fails at the pin is rejected.
  - A build with guards but no `task.guard_note` is rejected.
- **Contract hash:** `contract_sha256` covers `contract.toml` and every file it names. It is written into the package's `task.toml` and its build record. `task validate` refuses to run if the contract has changed since the build.
- **`[extensions.local_flow]`** (optional; written only by `factory generate --flow local`, ADR-028):

  ```toml
  [extensions.local_flow]
  format = "repoforge-local-flow/1"   # the only accepted value
  data = "local_flow.json"            # a file in the contract directory, hashed like every other file
  ```

  - `local_flow.json` records how code built the contract from the model's small answers:
    - the idea and its backups, the API, the rules, and every case (id, rule, kind, visibility, origin);
    - arbitrations, gap fills, dropped cases, setup fixes and cases reclassified as guards;
    - the wrong patches and mutants tried;
    - the context pack and provenance.
  - Build and validate do not read it. Contracts without the table load exactly as before.
- **Other `[extensions.<namespace>]` tables** (e.g. `[extensions.repoforge_ir]`, written by the research track's `scripts/research/pipeline.py`) are kept as given and not interpreted; only `local_flow` is typed. The whole file is hashed as usual.

## What the factory does with it

1. **`task build <contract-dir>`:**
   - Loads and checks the contract. Unknown adapters, fewer than two wrong patches, a bad SHA, and unsafe or missing paths are all errors.
   - Renders the package. Everything repository-specific comes from the adapter: Dockerfiles, `test.sh` values, the pristine test paths and the test-id shapes.
   - Calibrates in Docker: it runs the package's own `tests/test.sh` in the package's own verifier image, against the pristine checkout and against the checkout with the reference patch applied.
   - Writes `tests/regression_baseline.txt`, `tests/feature_tests.txt` and `repoforge-build.json`.
   - Runs the reproduction, if any, at the pin and with the reference patch.
   - **Fails loudly** in any of these cases:
     - the repository's own suite fails at the pin;
     - the reference patch doesn't apply, doesn't pass every feature test, or breaks a baseline-passing test;
     - no feature test fails at the pin;
     - the reproduction doesn't show the bug and its fix.
2. **`task validate <package>`:** runs oracle, nop, each wrong patch (from a temporary copy of the package), and an oracle repeat, all through `harbor run`. The verdict is `ACCEPTED`, `REJECTED` (with reasons) or `UNVERIFIED` (infrastructure failed twice).
3. **`factory run --contracts <dir>`:** runs both steps for every contract found and writes one report.
4. **`variation report --contracts <dir> --clone <clone>`:** measures how the contracts differ (`docs/variation.md`).

**Generated packages are never edited by hand.** To change a package, change its contract and rebuild.
