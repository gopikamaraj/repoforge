# World Context Engine — results

Branch `research/world`, from `research/specgen2` at `a10c1a7`. Decisions: `DECISIONS.md` (WC-D1..WC-D13). Blockers: `BLOCKERS.md`. Architecture: ADR-R9.

**Model note:**
- The first 206 calls used `gemma4:26b` on the project's server.
- The owner then paused model calls, and the model-free parts were finished (WC-D10).
- The owner then gave a new endpoint. It has no `gemma4:26b`, so the remaining 330 calls used `gemma4:31b` (WC-D11).
- Every call log line names its model.

## In one paragraph

Does fitting repos into a world of evidence-backed capabilities give more varied, more realistic tasks? **On this run: more varied candidates, yes; tasks, no; realism, barely.**
- **What the engine does well:** it builds, before looking at any target, a 12-domain, 64-library world of 551 capabilities whose 663 evidence quotes all match the cached sources verbatim. It fits click, zod and a blind C# repository into it with no repository-specific code, and ranks the gaps.
- **Click's gaps are varied and real-shaped:** none is strip/trim. They are shell-completion controls, documentation generation, conditional defaults, combined argument-count validators, suggestions and error reporting: the kind of work click's real 8.x releases did.
- **Why no task:** **none of the 13 click gaps fits the IR catalogue's keyword-with-check-or-transform shape.** The mapping accepted 0, so no task was generated. The catalogue, not the source of ideas, is now the bottleneck.
- **Realism:** as a predictor of click's 27 real 8.x features, the gap ranking finds 1 in its top 10 and 2 in its top 30. That is barely above a seeded random order (0 and 1) and the enumerator (0 and 0), and below random at 100 (2 against 5). No hit survives the leakage filter, because peer docs are undated.

## Targets

| Measure | Target | Result | Met |
|---|---|---|---|
| Domains in the inventory, of which outside the hackathon repos | ≥ 8, ≥ 5 | **12, 9** | yes |
| Applications per domain, languages per domain | 4–6, ≥ 2 where available | 3–6 (date/time and regex engines have 3); every domain ≥ 3 languages | apps: **no** for 2 domains; languages: yes |
| Evidence quotes that match the cache verbatim | 100% of kept capabilities | **663 of 663** | yes |
| Repos fitted, including one blind | 3 | **3:** click 8.5.1, zod v4.6.7, blind entity-framework-core (seed 20261201); plus click 7.1.2 for Stage 8 | yes |
| Core modules naming a domain or repo | 0 (test-enforced) | **0** (`tests/unit/test_world_agnostic.py`) | yes |
| Unsafe capabilities rejected by the whitelist | 3/3 | **3/3**, each with its reason, and none expressible | yes |
| Policy invariants checked; proven in Lean where ops are covered | ≥ 3; report which | 4 checked in code. Proved ∀ in Lean: I1, I4, and the template half of I3. I2 checked only | yes |
| New counted tasks, capability families, strip/trim tasks | ≥ 3, ≥ 2, 0 | **0**, –, 0 | **no** |
| Realism recall@30 on click's 27 real features | report it; beat both baselines | **2/27** (engine), 1/27 (random), 0/27 (enumerator); @10: 1, 0, 0; @100: 2, 5, 0; leakage-filtered 0 | @10 and @30 yes, by 1–2 features; @100 no |
| Rebuild from cache and decision log, byte-identical | 100% | **36 of 36** files; model calls 536 → 536 | yes |
| Model calls | ≤ 900 | **536** (206 `gemma4:26b`, 330 `gemma4:31b`); 4 answers needed a retry, 0 left unanswered | yes |

## Inventory (Stage 2, `evidence/02-inventory.md`)

- **Domains:** the model proposed 12, and all qualified with ≥ 3 checked applications: the 3 hackathon domains plus HTTP client, logging, cryptography, date/time, ORM, unit testing, concurrency, regex engines and dependency injection.
- **Applications:** 64 across 11 languages.
- **Checks on each application:**
  - its repository answers `git ls-remote` on github.com;
  - a sparse depth-1 clone of its latest stable tag succeeds;
  - its licence file is recognised;
  - at least one doc file is cached.
- **What the checks caught:** the model invented 8 repositories and many module paths, and the checks caught every one.
- **The hackathon repos:** click, zod and jsoncpp were proposed by the model and passed the same checks.

## Capabilities (Stage 3, `evidence/03-capabilities.md`)

**Model-driven extraction: quotes verified, interpretation not.**
- **Sections:** 295 picked by code, all read.
- **Extraction:** 773 per-library capabilities returned; code kept 591 and dropped 182:
  - quote not found: 90;
  - example not literal: 54;
  - vague example: 24;
  - other: 14.
- **Merges:** 29 candidate groups shown to the model (WC-D12). It formed 27; code refused 2 members (rule kind differs) and merged 40 capabilities.
- **Result:** 551 canonical capabilities. Only about 20 have 2+ libraries: peer support is thin.

## Fits (Stage 4, `evidence/04-fit.md`)

| Target | Domains (model's pick) | full | partial | absent | undetermined | Model vs mechanical disagreements |
|---|---|---|---|---|---|---|
| click 8.5.1 | command-line parsing | 39 | 2 | 12 | 19 | 19 |
| zod v4.6.7 | schema/data validation, JSON | 21 | 25 | 12 | 39 | 49 |
| entity-framework-core (blind) | ORM (and proposed a new domain, "database-migration") | 6 | 6 | 5 | 12 | 13 |
| click 7.1.2 | command-line parsing (given) | 36 | 5 | 14 | 17 | 19 |

**The rule "the mechanical result wins" has a cost:** 5 of click's 12 absences are wrong (this session's spot check), and in each the model had cited the right click symbol (`required=True`, `Choice`, `BadArgumentUsage`, name suggestions, `File.shell_complete`). The mechanical check searched a peer's name that click spells differently. These are counted and shown.

## Gaps (Stage 5, `evidence/05-gaps.md`)

| Target | Gaps | Eligible | Rejected (forbidden effect) | upstream_later | Scenarios |
|---|---|---|---|---|---|
| click 8.5.1 | 14 | 13 | 1 | 0 (no commits after the pin) | 10 |
| zod | 36 | 25 | 11 | – (no history cached) | 10 |
| entity-framework-core | 10 | 7 | 3 | – | 7 |
| click 7.1.2 | 18 | 17 | 1 | 4 | – |

## Funnel and new tasks (Stage 7, `evidence/07-tasks.md`)

**Funnel:** click gaps 14 → novel and eligible 13 → mapped **0** → shaped 0 → certified 0 → code found 0 → ACCEPTED 0 → **counted 0**.

- **What happened to the 13:**
  - for 10, the model answered "no surface and rules fit";
  - for 3, it proposed a mapping, which the interpreter or the grounding check refused (`strip` for a case-insensitive match; Go list literals as command-line tokens; a probe with no setting).
- **The `--from-world` run** (`07-run.json`) made 0 attempts, 0 model calls and no Docker job.
- **No new task, and no strip/trim task.**

**Catalogue gaps, ranked by the top gaps they block** (the model's labels from a fixed list; some are loose):

| Missing behaviour | Blocks |
|---|---|
| `source:file-or-config` | 6 |
| `structure:nested-or-subcommand` | 2 |
| conditional defaults, error-message customisation, structured parsing, custom predicate, enum-of-values | 1 each |

Click's peer-relative gaps (completion, docs generation, suggestions, error reporting) need operations the catalogue does not have. No operation was added in this step.

## Realism (Stage 8, `evidence/08-realism.md`)

| Recall of the 27 entries | @10 | @30 | @100 |
|---|---|---|---|
| Engine (gaps at 7.1.2) | 1 | 2 | 2 |
| Seeded random order of the domain's capabilities | 0 | 1 | 5 |
| Specgen enumerator | 0 | 0 | 0 |
| Engine, leakage-filtered | 0 | 0 | 0 |

- **Matches:** 5 of 27 entries matched a capability.
- **The 2 hits:**
  - e005, suggestions for misspelled commands, is fair;
  - e014, a custom invalid-choice message, is loose.
- **The 22 misses:** no capability in the world graph matched them (termui, completion, testing and typing API work the peers' sampled docs did not cover).
- **The 3 matched misses:** the 7.1.2 fit says click already had the matched capability.
- **Leakage:** peer docs are undated depth-1 snapshots. No hit can be shown to predate click's release, and today's peer docs may postdate it.

## Guardrails (Stage 6, `evidence/06-guardrails.md`)

- **Enforced by construction:**
  - every IR op carries effect tags, and none carries a forbidden one (network, process execution, writes outside the temp dir, deletion, secrets, code evaluation);
  - 3 of 3 deliberate unsafe capabilities are rejected;
  - capabilities with a forbidden effect are rejected before ranking (click 1, zod 11, entity-framework-core 3).
- **Proven in Lean** (∀ specs and inputs, no `sorry`):
  - I1: every error comes from a `format_error` node;
  - I3, the template half: an error renders exactly its node's declared fields;
  - I4: the evaluator is total and deterministic.
- **Checked only:** I2, and the code half of I3.
- **Filtered, not proven:** free text. The deterministic filter and the model classifier checked 578 capability descriptions and scenarios; 0 were flagged.
  - The filter missed one malformed scenario (repeated `<tool_call|>` markup) the first time. Both the scenario check and the filter now reject markup.
  - **This is a filter, not a proof.**
- **Finding:** round 2's counted Path task renders the value of a `--token` option in its error message (I3 under the name rule).

## Status per stage

| Stage | Status |
|---|---|
| 0 Setup | done (suite at start 773 passed, 1 skipped) |
| 1 Schema | done |
| 2 Inventory | done |
| 3 Capabilities | done |
| 4 Fit | done (3 targets plus the back-test) |
| 5 Gaps | done |
| 6 Guardrails | done |
| 7 Tasks | done as a run: **0 tasks** (0 of 13 gaps mappable) |
| 8 Realism | done for click; zod's repeat not attempted |
| 9 Replay | done: 36 of 36 identical; no counted task to rebuild twice |
| 10 Results | this document. **Final suite** (no model endpoint, no network; `evidence/10-suite-final.txt`): **782 passed, 1 failed, 1 skipped.** The failure is `test_trace_import_ui.py::test_read_only_and_safe_paths` (WinError 10053, the intermittent Windows race recorded in rounds 1 and 2). In isolation it passed 3 of 5 runs (`10-flaky-ui-test-5x.txt`). `src/repoforge/ui`, `src/repoforge/trace` and the test are unchanged since `a10c1a7`. It is reported as failing, not as passing. |

## Surprises and limitations

- **The model's inventory proposals** include confident inventions; only the code checks make the inventory trustworthy.
- **The mechanical absence check is blind to synonyms.** Since the prompt makes the mechanical result win, the model's correct verdicts are overridden in 5 of click's 12 absences.
- **Section picking by code density** brings in build instructions (getting-started pages, `CMakeLists.txt`), so some capabilities describe a project's build.
- **Merging is conservative,** so most gaps have a single peer and the peer-support part of the score barely varies.
- **The family lexicon is coarse.**
- **The model changed mid-run** from `gemma4:26b` to `gemma4:31b`, because the owner's endpoint did not have 26b. About 60% of the extraction answers come from 26b.
- **Not attempted:** new IR operations (out of scope by the prompt), new generator surfaces (BLOCKERS B2), and a zod Harbor package.
