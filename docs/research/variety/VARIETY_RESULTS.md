# Variety night: results

Branch `research/variety`, base `v1.3-submission` (`90bb414`). Run on 1 and 2 Dec 2026 on one Windows 11 laptop
(15.7 GB RAM, about 1 to 2 GB free throughout, Docker Desktop 28.5.1, Harbor 0.25.0). Every number below comes from a
file in `docs/research/variety/evidence/` or `evidence/var/`; the generator for the tables is
`scripts/research/var_results.py` (`evidence/07-results.json`, `07-tables.md`).

## Verdict in one paragraph

All three pre-registered targets are met. **11 new tasks were ACCEPTED through the full Harbor matrix**: 7 bugfix tasks
on click's existing code (4 behaviour families) and 4 zod tasks, of which 2 share a byte-identical IR spec and an
unchanged Lean certificate with a click task. The counted set goes from **18 to 29** (click only: 18 to 25). No model
was called. Stage 4 (change tasks, new click families) produced nothing: the change search found no implementable edit,
and the model-led flow was not run. Lean covers few of the new bugfix specs. Two bugfix tasks and two cross-repository
pairs have an IR-structure distance of 0.0, reported below.

## Pre-registered targets (`PREREGISTER.md`, committed before any measurement)

| Target | Required | Result | Met |
|---|---|---|---|
| T1 bugfix tasks ACCEPTED and counted | at least 4, in at least 3 families | **7**, in **4** families (prompt 2, shared-destination merge 2, flag activation 2, validation 1) | yes |
| T2a zod tasks ACCEPTED, full matrix | at least 2 | **4** (`zod-trim-value-min-size-value-regex`, `zod-together-with`, `zod-key-value`, `zod-duration`) | yes |
| T2b zod task sharing an IR spec and Lean certificate with a click task | at least 1 | **2**: `zod-trim-value-min-size-value-regex` (click Path task) and `zod-key-value` (click `key-value`). Same spec SHA-256; certificate manifest and Lean module files are the click task's, unchanged (`evidence/04-lean/reuse.json`) | yes |
| T3 stretch | no target | change tasks 0; new families not run | n/a |
| T4 integrity | 23 packages byte-identical, suite passes twice, at most 1,500 model calls, local only | see Integrity | yes |

## Before and after (counted tasks)

| | before (v1.3) | after |
|---|---|---|
| counted tasks | 18 | **29** (27 without the 2 that share a spec with a click task) |
| repositories | 1 (click) | 2 (click, zod) |
| click feature | 16 | 16 |
| click change | 2 | 2 |
| click bugfix | 0 | **7** |
| zod feature | 0 | **4** |
| behaviour families covered | 12 | **15** |
| occupied (family, type, repo) cells | 12 | **19** |

Grid of the 29 counted tasks, family by repository and type (from `evidence/05-variation-cards-after.md`):

| behaviour family | click bugfix | click change | click feature | zod feature | total |
|---|---|---|---|---|---|
| accumulation | . | . | 1 | . | 1 |
| computed default | . | 1 | . | . | 1 |
| context state | . | 1 | . | . | 1 |
| cross-parameter | . | . | 1 | 1 | 2 |
| declaration check | . | . | 2 | . | 2 |
| diagnostic output | . | . | 1 | . | 1 |
| error reporting | . | . | 1 | . | 1 |
| flag activation | 2 | . | . | . | 2 |
| help | . | . | 2 | . | 2 |
| parsing | . | . | 1 | 1 | 2 |
| prompt | 2 | . | . | . | 2 |
| shared-destination merge | 2 | . | . | . | 2 |
| text layout | . | . | 1 | . | 1 |
| transform | . | . | 1 | . | 1 |
| validation | 1 | . | 5 | 2 | 8 |
| **total** | **7** | **2** | **16** | **4** | **29** |

### IR-structure distance (M2, descriptive, not a gate)

SG2's two-part duplicate measure failed its calibration, so nothing here decides what counts; the strict code-site gate
(S_site < 0.5) stayed binding and unchanged.

| pairs | number | minimum | median | closest pair |
|---|---|---|---|---|
| before, 18 counted (14 with a spec: 91 pairs) | 91 | 0.167 | 0.600 | `max-uses` / `variadic-min` |
| after, all pairs (25 with a spec) | 300 | **0.000** | 0.750 | `all-or-none` / `zod-together-with` |
| after, without cross-repository pairs that share one spec | 298 | **0.000** | 0.757 | `all-or-none` / `zod-together-with` |
| M2c, post hoc (labelled; not pre-registered): click only, after | 210 | **0.000** | 0.750 | `bug-01-era-prom` / `bug-05-607316f9` |

The median rose from 0.60 to 0.75, but **the minimum fell from 0.167 to 0.0**, and that is the honest reading:

- `bug-01-era-prom` and `bug-05-607316f9` are both a prompt `show_default` bug. Their op multisets are the same, so M2
  gives 0.0. They differ in the bug (which rule of the prompt line is altered), in the code site (`_build_prompt` in
  `termui.py` against `Option.prompt_for_value` in `core.py`) and in the reported case. M2 sees ops, not the altered
  rule; this is a weakness of the measure that the descriptive status was meant to cover.
- `all-or-none` (click) and `zod-together-with` (zod) are the same rule kind (all-or-none groups) in two languages.
  The specs are not byte-identical, so the pair is not removed by the shared-spec exclusion.
- S_site between a zod task and a click task is 0 by construction (different files). It is not evidence of behavioural
  difference and is not used as such here.

## The new tasks

All 11: ACCEPTED, oracle 1 on both runs (repeat identical), nop 0, every wrong solution 0, strict gate passed against
every task counted before it, no instruction leak, no secret or home-path hit, tier **deterministic**, built twice
identically (see Integrity). `evidence/07-tables.md` has the same table with the nearest-distance column.

| Task | Repo, type | Family | Wrong solutions (all 0) | Feature tests (behaviour / guards) | Lean |
|---|---|---|---|---|---|
| `bug-01-era-prom` | click bugfix | prompt | 4 | 56 (15 / 41) | uncertified: `prompt` attribute outside the model |
| `bug-02-1b0e19f5` | click bugfix | validation | 2 | 66 (48 / 18) | uncertified: target era other than the pin |
| `bug-03-1c20dc6e` | click bugfix | shared-destination merge | 2 | 61 (14 / 47) | uncertified: shared destination outside the model |
| `bug-04-era-flag` | click bugfix | flag activation | 2 | 62 (30 / 32) | original partial (cases 22/22, rows 40/40); mutant uncertified (`default_true_sentinel`) |
| `bug-05-607316f9` | click bugfix | prompt | 4 | 35 (7 / 28) | uncertified: target era other than the pin |
| `bug-06-0f71fe77` | click bugfix | shared-destination merge | 2 | 71 (40 / 31) | uncertified: target era other than the pin |
| `bug-07-06847da9` | click bugfix | flag activation | 3 | 53 (25 / 28) | original partial (cases 13/13, rows 40/40); mutant uncertified |
| `zod-trim-value-min-size-value-regex` | zod feature | validation | 4 | 108 (105 / 3) | click task's certificate reused unchanged (67 of 67 checked) |
| `zod-key-value` | zod feature | parsing | 4 | 80 (80 / 0) | click task's certificate reused unchanged (71 of 71 checked) |
| `zod-together-with` | zod feature | cross-parameter | 3 | 46 (43 / 3) | original spec certified here (cases 20/20, guards 3/3, mutants 3/3) |
| `zod-duration` | zod feature | validation | 4 | 168 (168 / 0) | none: the click task is uncertified |

Harbor evidence per task: `evidence/var/<task>/<run>/validation.json`. Each Harbor matrix is 5 to 7 runs (oracle twice,
nop, and 2 to 4 wrong solutions).

### What a bugfix task is here

- A bug is **one rule of an existing IR spec, altered** (a spec mutant), implemented as a **single code edit** of click
  8.5.1 found by a fixed-order search (`synth/bug_search.py`), so these tasks are tier **deterministic** (search rung of
  the ladder). Accepted only if the mutant spec's tests pass on the buggy tree and the original spec's tests fail.
- The buggy tree is the **only commit** in `/app`. `repoforge-build.json` records for all 7: 1 commit, `git diff` 0
  bytes, the pin object absent, 0 patch copies, 0 stashes, 0 unreachable objects.
- The instruction is a bug report from a template: one public failing program, what the original rule says, what
  happens now. No file names. The solution is the reverse patch; the tests are the original spec's derived tests, guards
  and click's full suite (2,434 tests at baseline).
- Wrong solutions: a lookup cheat (all 7), a patch that deletes the check (5 of 7), and partial fixes from other mutants
  of the same spec (5 of 7). Each scored 0 in Harbor.
- Search effort: 32 candidate bugs tried; 7 became tasks. 20 failed with "no single edit implements the mutated spec",
  3 had mutant tests that already pass at the pin, 2 had passing edits that failed the gate (`evidence/02/build.json`).
- An earlier search run was stopped after the strict gate rejected one-function bugs in click's busiest functions
  (V-D7); the gate was not changed.

### What the zod tasks are

- Adapter `src/repoforge/adapters/zod/`: zod v4.6.7 at a recorded SHA, a pinned Node image, pnpm from the lockfile,
  vitest; `test.sh` writes JUnit and the same `reward.json` schema as click's. Core `ir/` and `synth/` name neither repo.
- The shared specs are compiled by the interpreter into vitest tests with a zod outcome mapping (an IR error becomes a
  `ZodError` issue); for click it stays an exit code and message. The Lean certificate is about the IR, so it was reused:
  same spec SHA-256, same manifest and module file hashes; the regenerated module differs from the committed one only in
  the header comment that names the spec path (1 line).
- The zod reference code is written by **bindings hand-written by this session** (`human-authored` binding), not by a
  model (V-D10).

## Integrity

- **23 existing packages unchanged:** `git diff v1.3-submission` over `tasks/` (outside `tasks/variety`), `contracts/`
  (outside the new folders), `lean/` and `docs/release/` is empty. A rebuild with the new code:
  4 of the 23 were rebuilt from their
  contracts with the final code (`all-or-none`, `key-value`, `variadic-min`, `format-help-list`; chosen as a sample
  of click-specific, type, advisor and model-led packages; `evidence/05-rebuild-sample.json`): **every package file is
  byte-identical to the shipped one and to the v1.3 baseline hash** (package tree hash equal, 0 differing files). The
  script labels each "differs" because the build record's `calibration` block differs; checked on `all-or-none`, the
  differences are the image names (the `research-var-` prefix this run sets), image IDs, timings and log paths, all
  volatile fields. The other 19 were not rebuilt (about 4 hours with the memory rule); their files are untouched by the
  diff above, but a rebuild by the changed builder is **not** shown for them.
- **New packages built twice, byte-identical:** 11 of 11 (`evidence/05-twice.json`: no differing file, no differing
  record field outside the documented volatile ones).
- **Suite, twice, on the final code:** 918 passed, 1 skipped, 29 deselected, both times (28 min and 32 min;
  `evidence/05-suite.txt`). The base had 901; the 17 new tests are `tests/unit/test_variation_cards.py`,
  `test_variety_bugfix.py`, `test_variety_zod.py`.
- **Leak, secret and home-path scans:** 0 hits on every new package, contract and the evidence folder at the end of the
  run. One slip on the way (V-D23): three Lean manifests held an absolute home path and were committed once before the
  scan caught them; the generator now writes relative paths and the files were regenerated. The old commit remains in
  this branch's history.
- **Model calls: 0.** No Ollama call was needed (code search and bindings made every artefact), so
  `evidence/model-calls.jsonl` was never created. No cloud model, no `.env` read or printed.
- **Docker:** one Harbor job at a time; before each job the memory rule applied (always under 6 GB free here; own
  stopped containers removed, 5-minute wait, recorded in `evidence/jobs.jsonl`). No foreign container was running.
  Disk stayed above 20 GB. Containers and images are prefixed `research-var-` (Harbor's own trial containers are not).

## Surprises

- The strict code-site gate rejected the obvious bugs (one-function edits in `Parameter`/`Option` core methods that
  counted tasks already touch), which steered the search to different functions: this is where bugfix variation came
  from, not from planning.
- A rule-wide mutant (the rule altered for every parameter that states it) was the only kind a single code edit could
  implement; per-parameter mutants almost never could (V-D17).
- zod v4.6.7's lockfile lacked its own entry, so a frozen install failed; the adapter adds that one entry and restores
  the file (V-D9).
- Memory, not CPU, set the pace: Harbor validation of a click bugfix took 13 to 22 minutes, a zod task 32 to 40.

## Limitations

- **Bugfix tasks come from specs of behaviour that already existed; they are one-rule bugs.** Real bugs are messier.
  Seven tasks cover 4 families; bugs in help rendering and settings had no implementable edit.
- **No change tasks and no new click families** (V-D19, V-D20). Both stretch items are open.
- **Lean is thin on the new bugfix tasks:** 0 of 7 fully certified. Five specs use features outside the Lean model
  (prompt attributes, shared destinations, target eras other than the pin); two have a partial original. Certification
  was never a condition of ACCEPTED.
- **The IR-structure distance is blind to which rule a bug alters** (see the 0.0 pairs above). Two prompt bugfix tasks
  are structurally identical to it.
- **zod is one more repository, not a second run of the whole factory.** The model-led flow was not run on it (its
  renderer and reference step are Python) and the zod references are hand-written bindings (V-D10).
- The zod verifier runs the `zod` and `@zod/mini` runtime and type tests, not zod's integration, resolution and tree-shake
  packages (V-D11). Artifacts are the two source folders, not `/app` (V-D12).
- Three of the four zod tasks reuse specs that exist as click tasks, so counted behaviours are fewer than counted tasks:
  27 distinct-spec counted tasks against 29.
- This branch's history holds one commit with a home path in three Lean manifests (V-D23).
- Everything was measured on one laptop in one night; wall times are not benchmarks.

## What I must decide in the morning

1. **Which set to submit.** The candidate adds 11 tasks to the 23 of v1.3; counted 29. Or keep v1.3 and use the variety
   run only as evidence of the method.
2. **The label of the zod tasks:** deterministic, with bindings hand-written by Claude Code in this session (V-D10)? If
   you want bindings counted as human input only, the tier for them could be called hybrid.
3. **How to count the 2 zod tasks that share a spec with a click task:** 29 counted, or 27 distinct specs.
4. **`release/submission` has untagged v1.4 commits** (head `1bb0518`) that this run did not use. The candidate
   (`release/v1.5-candidate`) is built on v1.3, so it needs merging with v1.4 before anything is published.
5. **Publishing:** the branch history contains the home-path commit (V-D23). Publish a tree snapshot (as `public/main`
   does), not this history.
6. Whether to spend the next night on: the zod local flow, a TypeScript renderer for model-led tasks, Lean coverage for
   prompt and shared-destination operations, or change tasks with a looser reference search.
