# v2.0 preview — progress

## Setup — done

- Worktree `repoforge-v20` on `preview/v2.0` from `v1.9-preview`; venv from `requirements.lock`; click clones copied
  from the v1.9 worktree's git-ignored `workspace/`.

## Stage 1b (part): versions, ACTIVE, audit — done

- `repoforge world versions [--init] [--json]`, `world revert --to N --reason ...`, `world audit`.
- Version 1 recorded: 48 files, each hash equal to the committed file (test `test_committed_version_1_matches_the_committed_world`).
- Tests: `tests/unit/test_v20_versions.py`, 6 passed.

## Stage 1 (code): the update pipeline — built, unit-tested

- `repoforge world update --domain <id|new:"name"> [--peers] [--sources auto,local,frontier] [--provider]
  [--review auto|queue] --run-id <id> [--mode replay]`; modules `world/update/{net,discover,sections,refit,pipeline}.py`.
- Tests: `tests/unit/test_v20_update.py`, 8 passed (mocked network and fetch, scripted model): a peer and a
  capability added with provenance; list and existing repositories excluded; `CMakeLists.txt` and build sections
  dropped; version 2 written and active, version 1 restorable; replay identical; queue mode accepts nothing;
  frontier recorded as not run; robots wildcards; host allowlist; a 429 stops the host.

## Session pause (usage limit), 9 Dec
- Stage 1c committed (3d018ccd): checks 1-5 run end to end on a hand-written plug-in in a no-network container; 7 tests pass.
- Language ids fixed (c++, c#); a stale update is no longer activated (7 version tests pass).
- Stage 2 started: `world/providers.py` (anthropic, gemini, vertex ADC) with 8 mocked-HTTP tests passing. Not yet wired
  into `WorldModel`; no live smoke test was run (paid, B3).
- Stage 3.1 live run `s31-cli-c` was still running in the background at the pause; its results are not yet recorded.

## Stage 3.1 — existing domain, no manual input (run `s31-cli-c`, local model gemma4:31b; Vertex not available)
- Attempts: `s31-cli` stopped by me (ranking kept CLI tools; fixed by V20-D15); `s31-cli-b` stopped by me to fix
  language ids (`c++`); `s31-cli-c` lost the shared Ollama endpoint after 46 calls (exit 6), then finished with
  `--resume` (V20-D19): exit 0, 91 model calls, 99,348 tokens in, 35,765 out, $0.
- Discovery: 56 candidates, 8 kept: argh (c++), clikt (kotlin), kingpin (go), clamp (ruby), picocli (java),
  argc (rust), urfave/cli (go, suggested by the model, confirmed by lookup), yargs (javascript, model, confirmed).
- Extraction: 89 kept, 37 dropped by code (14 quote not found, 8 not literal, 7 vague, 6 empty, 2 identical); the
  second check supported 43.
- Review (auto): 34 new capabilities and 1 merge accepted; 42 items queued for a person.
- **Version 2**: +8 libraries, +34 capabilities; capabilities with 2+ peers in the domain 4 -> 8. Required: >= 5
  libraries, >= 30 capabilities, a rise in 2+ peers — **met**.
- Re-fit gap diffs: **click** 13 -> 14 gaps (6 new, 5 closed, 8 kept; 28 disagreements to review; 72 verdicts reused,
  34 asked; the v1 rule reproduces the previous fit). **zod** 25 -> 8: no new world data reached zod; 22 "partial"
  verdicts where model and mechanical check disagree now wait for review instead of counting as gaps (V20-D8).
  **jsoncpp** first world fit: 13 gaps, 9 to review.
- Replay (network and model off): **78 of 78 files byte-identical** (after writing `settings.json` from the recorded
  `run.json`; the first replay differed only there, because Settings gained fields after the run started).
- Cosmetic issue (kept so the replay stays identical): the discovery "dropped" counts are keyed by the reason's first
  word ("not": 23, "relevant,": 14); the report's prose list is correct.

## Stage 3.4 — synonym fix: the 5 click absences the mechanical rule overrode in v1
| capability | v1 (mechanical won) | model | now |
|---|---|---|---|
| default-file-completion-for-arguments | absent | partial (`File.shell_complete`) | review |
| enabling-suggestions-for-mistyped-inputs | absent | full (`Choice.convert`) | review |
| enforce-mandatory-individual-flags | absent | full (`Parameter`) | review |
| reporting-errors-during-argument-creation-or-usage | absent | full (`BadArgumentUsage`, `MissingParameter`) | review |
| restrict-values-to-custom-enums | absent | full (`Choice`) | review |

None is overridden silently any more: each is in the review queue with both verdicts and the checks side by side.
A person decides with `world review --run s31-cli-c --approve <q:id>` (take the model's verdict) or `--reject`
(keep the mechanical one); the decision is audited and recorded as `decided_by: person`. I did not decide them:
that is a person's call.

## Discovery v2 fix check — replay of s31-cli-c after renaming `STOP` to `NAME_STOP`
- Replay 3 (network and model off): **78 of 78 files byte-identical**. The renamed stop list no longer shifts the
  TF-IDF scores of runs recorded with discovery v1.

## Stage 3.2 — JSON domain with discovery v2 (`s32-json-c`, version 4 from base 2)
- Discovery v2: 135 candidates found, 5 kept (simdjson, SwiftyJSON, flatbuffers, redisson,
  Administrative-divisions-of-China); the last had no recognised licence file and was not fetched. Drops by kind:
  63 outside the README pool, 24 registry finds beyond the first 20, 23 READMEs closer to another domain, 7 under 300
  stars, 6 already in the world, 2 registry finds not confirmed by a GitHub lookup, 2 unknown languages, 2 READMEs
  missing, 1 fork.
- Version 4: +4 libraries, **0 capabilities** (extraction verified nothing new); 2+ peers in the domain 3 -> 3.
- The domain now has 10 libraries in 4 languages (c++, java, rust, swift). Target ">= 8 verified peers across >= 3
  languages": **met on libraries**, but the new libraries added no capabilities, so jsoncpp's fit did not move
  (13 gaps -> 13, 9 to review).
- Honest reading: redisson (a Redis client) and the Chinese administrative-divisions dataset are off-topic finds
  that discovery v2 still let through on README text similarity; v1's run (version 3, reverted) let in 4 off-topic
  crates. v2 is better but not clean. Version 3 is kept for the record; ACTIVE is 4.

## Stage 4 / 4b — World engine pages, Settings page, shared model-source selector
- `static/world.js`: Overview (counts with their source files, version timeline), Browse (domains, libraries,
  capabilities each with a verbatim quote and a provenance badge), Update (exact command shown before start, one job
  at a time, steps streamed over SSE, cancel), Review queue (approve/reject starts a review run), Versions and
  experiments (revert/forward, audit log, experiment form with human capabilities, adopt, reset demo with an inline
  two-click confirmation and no browser dialog), Compare (metrics table, unique contributions, two bar charts),
  Spec language (catalogue, drafts, "Draft an operation" on the local model only), Gaps per repo ("Use this gap").
- Settings (`#/settings`): Anthropic and Gemini key fields (password, autocomplete off, Save/Test/Forget, last 4 only,
  throwaway-key advice) and a status panel refreshed every 60 s.
- One shared model-source selector (code first) on every page that runs a model; the factory's Create page uses it
  in place of the chooser menu (code or local only) and preselects repo and gap from "Use this gap" (`--gap`).
- Browser checks (`scripts/v20/ui_e2e.py`, Playwright 1.65.3 from the local uv cache, Chromium): **34 of 34 passed**
  on a scratch copy of the world with the real pipeline, a scripted model and mocked HTTP (no network, no model, no
  paid call, fake keys). Evidence: `docs/v20/evidence/ui-e2e.json` and 4 screenshots.
  Not exercised in the browser: Approve/Reject (the scripted run queued nothing; the review run is covered by the
  unit tests). Unit tests: 67 passed (v2.0 UI, update, versions, providers; v1.9 create).

## Stage 3.8 — regressions
- World version 1: unchanged since its commit (a273e039); its 48 objects all match their SHA-256 names; parent none.
- v1.9 regression (`scripts/v19/regress.py --lean`, `evidence/v19-regress.json`): **identical to the v1.8.5
  baseline**, exit 0: 324 spec outputs over 27 spec tasks, 0 differences; 32 Lean modules regenerated, identical. The
  10 set-B tasks whose rendered tests or instruction differ from their committed files are the same 10 as at the v1.9
  tag (they already differed in the baseline). Not run here: `--kernel` and `--packages` (Docker rebuild of 34
  packages). The Lean modules regenerate identically; v2.0's only factory change is the optional `--gap`
  (choose one gap), which `task build` does not use.

## Stage 5 — local part
- `repoforge world prune-cache` (dry run unless `--apply`): on the real cache, 4,972 files referenced by a version
  kept, 0 files older than 30 days, nothing deleted. The VM steps wait for the owner (B6).

## Stage 3.3 — manual peers (`s33-peers`, CLI domain, `--peers CLIUtils/CLI11,jarro2783/cxxopts`, auto discovery, code only)
- Both peers kept, fetched (CLI11 v2.7.2 BSD-3-Clause, cxxopts v3.3.1 MIT) and in **version 5 with provenance
  "person"** — **met**.
- Discovery added 4 more: `alecthomas/kong` (a Go argument parser: right), and 3 wrong: `sharkdp/bat` and
  `sharkdp/fd` (command-line tools, not parsing libraries) and `nextlevelbuilder/ui-ux-pro-max-skill` (unrelated).
  Discovery v2 has no test for "a library, not an application"; the README similarity still lets popular CLI tools in.
- Code only (I believed the local model was down; it was not, see below), so extraction added 0 capabilities; 2+ peers 8 -> 8; gaps unchanged (click
  14, zod 8, jsoncpp 13). Version 5 stays active: its person peers and kong are right, and the 3 wrong finds carry no
  capabilities. I did not edit the generated world by hand; the owner can revert to 4 (`world revert --to 4`).

## Stage 3.6 — experiment matrix, first half (JSON domain, demo base = version 5)
- (a) `s36-a`, `peers` (FasterXML/jackson-databind, danielaparker/jsoncons, ibireme/yyjson): 3 libraries, 0
  capabilities; ACTIVE unchanged.
- (b) `s36-b`, `peers,discovery`: 141 candidates, 4 libraries fetched (1 fetch failed), 0 capabilities.
- Both ran on code only by design ((a) and (b) have no model input), so neither could add capabilities.

## Stage 3.7 — replays so far (network and models off)
| run | files compared | identical |
|---|---|---|
| s31-cli-c | 78 | yes (3 replays) |
| s32-json | 90 | yes |
| s32-json-c | 90 | yes |
| s33-peers | 102 | yes |
| s36-a | 114 | yes |
| s36-b | 114 | yes |
s31-cli and s31-cli-b never finished (superseded by s31-cli-c); s32-json-b was stopped (the STOP bug), so none of
the three can be replayed.

## Correction — the local model was never down
For about an hour I reported the local model as down. It was not: my status check ran without the settings file the
real runs use (`REPOFORGE_WORLD_ENV_FILE`), so it failed at configuration before sending any request, and the probe
reported every failure as "did not answer". Both Ollama servers answered with gemma4:31b as soon as the check used
the right settings. Cost: (c), (d), drafting and the new-domain demo started about an hour late; no result is
affected. Fix: the Settings probe now says "no local model is configured on this server" when no request could be
sent, and "did not answer" only when a server was asked.

## Stage 3.6 — experiment matrix, second half (local model gemma4:31b; base version 5)
- (c) `s36-c`, `peers,discovery,local`: 15 capabilities accepted, 12 queued; extraction kept 27, dropped 11
  (7 examples not literal, 1 vague, 3 quotes not found); 29 model calls, 34,039 tokens in / 12,042 out.
- (d) `s36-d`, `peers,discovery,local,human` (the prompt's `frontier` left out: paid calls need the owner, B3):
  16 capabilities accepted, 13 queued; **both human capabilities passed code verification** (yyjson trailing
  commas, Jackson unknown properties; input file `evidence/s36-d-human.json`); 29 calls, 35,580 / 11,853 tokens.
- `world compare s36-a s36-b s36-c s36-d` (`evidence/compare-s36/COMPARE.md`):

| run | inputs | +libs | +caps | review pending | gaps click / jsoncpp / zod | unique |
|---|---|---|---|---|---|---|
| s36-a | peers | 3 | 0 | 86 | 14 / 13 / 8 | 0 |
| s36-b | peers,discovery | 4 | 0 | 86 | 14 / 13 / 8 | 0 |
| s36-c | +local | 3 | 15 | 111 | 14 / 23 / 11 | 7 |
| s36-d | +local,human | 3 | 16 | 109 | 14 / 20 / 16 | 8 |

- What each input added: manual peers add libraries but no capabilities on their own; discovery added one more
  library (and nothing verified); the local model is what turns documents into verified capabilities; the human
  input added its 2 capabilities on top. (c) and (d) ran the same model on the same documents yet overlap only 0.348
  (Jaccard): extraction by the local model is not deterministic between runs (each run is replayable, since its
  answers are recorded).
- More capabilities raise jsoncpp's gap count (13 -> 20-23): the fit has more peer capabilities to compare against.
- **Model note:** (c) and (d) ran on **gemma4:26b**, not the gemma4:31b of Stage 3.1: I launched them without
  `REPOFORGE_OLLAMA_MODEL=gemma4:31b`, so the settings file's model answered. (c) and (d) are comparable with each
  other (same model); their numbers are not a 31b result. Replays: s36-c and s36-d 118 of 118 files identical.

## Stage 3.5 — first draft attempt (`s35-local-1..3`): no usable result, two faults found
- All 15 attempts stopped at the first check, "answer". Cause: in every answer the model wrote `gate_cases` values
  as bare strings (`-option`) where the contract asks for JSON text (`"-option"`), so the format check rejected
  them. The check is right and stays.
- Fault 1 (mine to fix): the retry said only "not valid JSON for the schema", so the model repeated the mistake,
  and attempts 3-5 had byte-identical prompts, which the decision log answers from the record (2 real calls each).
  Fix (V20-D26): the retry names the failed check and shows how JSON text is written; versioned as `retry_v` so the
  old runs replay unchanged (they do: 3 of 3 files identical each).
- Fault 2: the drafts ran on gemma4:26b although they asked for gemma4:31b; the draft ignored its own `--model`.
  Fix: a live local draft now refuses to start unless the configured model is the one it names.
- These runs stay on record; the counted drafts are the re-run `s35-31b-1..3`.

## Stage 3.5 — operation drafts, counted runs (`s35-31b-1..3`, gemma4:31b, from s33-peers' queue, 5 attempts each)
| group (gaps) | attempts: where each stopped | furthest | verdict |
|---|---|---|---|
| unmapped:structure (6) | safety, answer, safety, answer, safety | safety | rejected |
| source:file-or-config (4) | safety, **lean**, **lean**, schema, safety | Lean (laws passed: 3 laws x 2,000 examples; mutants 1 of 2 killed) | rejected |
| unmapped:choice (4) | safety, schema, schema, schema, schema | schema (an item with no gate case) | rejected |

- **No operation passed; nothing entered the catalogue; no task or spec was built from a new operation.** Gate A
  was never reached, so there are no Gate A numbers. Frontier drafting: not run (paid, B3).
- Failure breakdown over 15 attempts: safety 6, schema 5, answer (no valid structured answer) 2, Lean 2.
- The Lean stops: the model's `Model.lean` does not parse (`theorem` where `:=` is expected, `⇒` instead of `→`) and
  projects fields its `Args` does not declare.
- **Defect found (B8), not fixed here:** all 6 safety stops are `bindings/click.py: syntax error line 1`. The
  draft contract tells the model the binding is "text; it is not executed", but the safety lint parses every `.py`
  file as Python, so a prose binding fails. Contract and check disagree; the fix is to state in the contract that
  the binding is Python source (comments allowed), versioned so old runs replay. I did not change the check.
- 14 model calls, all gemma4:31b (the model check now enforces it).

## Stage 3.6 — adopt, reset, revert and forward
- **Adopted `s36-d` as version 6** (the JSON domain's new version). Why: the most verified capabilities (16,
  including both human-entered ones), fewer items pending review than s36-c (109 vs 111), and the same libraries.
- **reset-demo** (domain JSON, demo base 5): ACTIVE 6 -> 5, `hash_check: true` (the working files equal version 5's
  manifest byte for byte); the unadopted s36-a, s36-b, s36-c were marked discarded; s36-d stays adopted.
- **Revert and forward:** 5 -> 6 -> 5 -> 6; at every step the working files equal the active manifest, and the
  page's gaps match that version's re-fit: version 5 = click 14 / zod 8 / jsoncpp 13 (s33-peers' re-fit),
  version 6 = 14 / 16 / 20 (s36-d's re-fit). ACTIVE is 6.
- **Bug found and fixed (V20-D27):** the Gaps page read `world/gaps/<repo>.json`, which are v1's lists: an update
  re-fits `fits/` but never rewrote `gaps/`. So the page showed click 13 and zod 25 (version 1) and no jsoncpp fit,
  whatever the active version. The route now ranks gaps from the active version's fit and study with the same
  function as step 8; a new test checks the page against the step-8 record of the run that made the active version.
  The browser test had only checked that gap rows exist, so it missed this.

## Stage 3.2 (new-domain path) — `new:"YAML parsing and serialisation"`
- First run `s32-new-yaml` (gemma4:31b, discovery v2): the domain was created (the local model proposed the
  description and scope; code checked them against the schema), but discovery kept **0 of 78** candidates: 29 were
  dropped as "README closer to another domain" with a score of **0.0** for the new domain. A domain with no
  libraries has no README centroid, so nothing can ever be closest to it: the new-domain path could not find peers.
  It made version 7, an empty domain; ACTIVE reverted to 6 (version 7 kept for the record). Replay: 132 of 132
  files identical.
- Fix (V20-D28, discovery v3): a domain with no libraries gets a centroid seeded from its definition, and candidates
  are ranked by it without the closeness test (a short definition is never "closest" against centroids from whole
  READMEs). Offline on that run's 31 cached READMEs the seed ranks strictyaml, js-yaml, go-yaml first; pyyaml is 8th;
  yamllint and yq (tools, B7) also score high. Older runs keep their version and replay unchanged.

## Final checks
- Replays: every finished run identical, including all six draft runs after V20-D29 (s35-31b-2: 296 of 296 files;
  before the fix it stopped at 143 of 144).
- Full unit suite 917 passed (run before V20-D29; the operation tests, 8, pass after it); browser checks 34 of 34;
  v1.9 regression identical; no secret pattern in any of the 366 files v2.0 changed. ACTIVE = 8.

## B8 re-measure (`s35-b8-1..3`, gemma4:31b, retry_v 4, same groups and input s33-peers, 5 attempts)
- Started once free RAM reached 2 GB (one Docker job at a time). Calls: 4, 5, 3 (all gemma4:31b); local, cost 0.

| group | before (s35-31b) | after (s35-b8) | furthest |
|---|---|---|---|
| unmapped:structure | safety, answer, safety, answer, safety | answer, schema x4 | safety -> schema |
| source:file-or-config | safety, Lean, Lean, schema, safety | safety, answer, safety x3 | Lean -> safety |
| unmapped:choice | safety, schema x4 | schema x5 | schema (same) |

- **B8 is gone:** no attempt stops on `bindings/click.py`. The remaining safety stops are real syntax errors in
  `schema.py` and `cases.py`, plus a Lean `sorry`.
- **New limit found:** the schema stops are `items_without_cases`; those items' examples are Rust `json!(...)` macros
  and JavaScript method calls (`interpolate-variables-into-json-values`, `immutability-through-schema-cloning`,
  `build-json-values-with-natural-syntax`), which no parameter operation can take as input. The contract demands a case
  for every example of every item, so these groups cannot pass as grouped. Step 9's grouping, not the model, is the
  limit here.
- Identical retry prompts are answered from the run's decision log (no new call): when the model repeats its answer,
  the remaining attempts repeat it too (s35-b8-3: 3 calls, 5 attempts).
- Nothing passed; the catalogue is unchanged. Replays: 36/36, 36/36, 44/44 identical.

## Review queue of s32-new-yaml-b decided (owner: "you handle review queue items")
- 113 items, each with a reason: `docs/v20/evidence/review-s32-new-yaml-b.json`. Capabilities: 12 added, 5 not added
  (corrupted or invented examples, or an example contradicting the docs). Absences: 45 model verdict, 34 mechanical,
  17 stated full (V20-D31). Rule used for absences: pick what the pinned code does; a rule that does not apply to
  the target's kind of library (SAX handlers or ABI policy for zod, cobra's completion command for click, build
  options) keeps "undetermined" so it is not a false gap.
- First applied as `s32-new-yaml-b-r1` -> version 9 (approve/reject only: 10 false gaps). Reverted to 8 and re-applied
  with stated verdicts as `s32-new-yaml-b-r2` -> **version 11, active**. 0 model calls; replay identical (134 files).
- Gaps vs version 8: click 14 -> 26, jsoncpp 20 -> 27, zod 16 -> 25 (rows that sat in "review" were not gaps; the
  decided true absences now are). YAML domain: 29 capabilities (17 + 12).
- **Version 10** is the owner's UI run `ui-u-20261209T033604Z` (new domain "Retry and backoff policies", base 8,
  4 libraries, 9 capabilities). It was not activated: ACTIVE moved 8 -> 9 (my r1) while it ran. Left for the owner.

## The owner's Retry domain on top of the review (owner: "yes")
- `retry-on-v11` (version 12): the owner's settings, base 11: same 4 libraries (cockatiel, exponential-backoff, backoff,
  retry-axios) and 9 capabilities as version 10, 21 calls on gemma4:31b; but all 96 decided absences were queued
  again (gaps back to 14/20/16). Fixed (V20-D32), reverted to 11.
- `retry-on-v11-b` (**version 13, active**): Retry domain plus every review decision; gaps click 26, jsoncpp 27, zod
  25 (unchanged from 11); queue: only the 7 new Retry capabilities. 21 calls, local, cost 0. Replay identical (150).
- Versions 10 (the owner's original run) and 12 are kept for the record.

## Retry domain review decided (`retry-on-v11-b-r1`, **version 14, active**)
- 7 queued capabilities: 6 added (cockatiel handleResultType and stateful backoff; exponential-backoff delayFirstAttempt
  default, numOfAttempts, maxDelay, retry predicate), 1 not added (context-aware termination: examples are not valid
  JavaScript and one is invented). Reasons: `docs/v20/evidence/review-retry-on-v11-b.json`.
- Retry domain: 15 capabilities. The 96 earlier absence decisions carried forward (refit_v 2): gaps click 26, jsoncpp
  27, zod 25, unchanged. Review queue: 0. 0 model calls; replay identical (150 files).

## Post-submission Step 0.1 and 0.2: correction C1 (version 15, active)
- Owner: none of the "person" items were the owner's; remove the 3 non-libraries plus redisson and nestedtext, keep
  flatbuffers. See `docs/v20/CORRECTIONS.md`. Tests: `test_v20_correct.py` (2) and the update tests pass. Every
  affected run replays identically (s36-d after the adopt-replay fix).

## Post-submission Step 0.5: labels
- The house frontier source (Gemini via Vertex) is shown nowhere unless the owner sets both `REPOFORGE_ALLOW_PAID=1`
  and `REPOFORGE_HOUSE_PROVIDER`: not in Settings, the model-source selector, or the free-runs counter. No code was removed.
- Visitor-key sources are labelled "tested with mocked providers only". "Draft an operation" is labelled experimental:
  no drafted operation has passed yet, and adoption also needs the factory proof, which is not wired. zod and jsoncpp
  already show "not supported yet" in Create a task (`adapters/page_repos.py`).

## Post-submission Step 0.4: full regression on the preview tree (9 Dec 2026, 07:49 to 08:26 UTC)
- `scripts/v19/regress.py --lean --kernel --packages` at 153866fb (`evidence/regress-full.json`): identical to the
  v1.8.5 baseline, exit 0. 324 spec outputs, 0 differences; 32 Lean modules kernel-checked again, 1,993 certificates,
  0 failed; 34 of 34 packages rebuilt identical. The 10 set-B instructions that differ from the committed files
  differed at the tag too (V19-D3): set B's shipped instructions came from the pipeline's own instruction step.

## Post-submission Steps 2 and 3: published and deployed (9 Dec 2026)
- Public branch `preview`: c5a528e3 (tag `preview-20261209`), then f7186ebc (banner and landing generator),
  one child commit each of public `main` b0f6fd16. `main` and the `submission-*` tags are unchanged (`ls-remote`).
- VM: the main site's checkout is clean again at `submission-v1.8.5-public`. Its 10 uncommitted 8 Dec UI files are
  byte-identical to `release/v185` and are backed up on the VM. `rf-preview-ui` (port 8766) runs f7186ebc at the
  `preview.` host; Caddy allows only the 16 POST routes its pages use; `/start/` is generated by `scripts/post/landing.py`.
- Live checks (`scripts/post/live_check.py`, through the public URLs):
  - Run 1, with a discovery-only experiment: 82 of 93. The experiment ran 11 steps with 0 console errors, and ACTIVE
    stayed 15.
    - 9 failures were faults in the check script: detail pages have no tab of their own; the submitted Submission page
      never named the tag; Browse shows badges only inside a domain; drafting is not offered without an update run.
  - Run 2 (`--no-run`, with the script fixed): 87 of 91. 2 GitHub links got HTTP 429 (rate limit); both files exist
    (checked with `gh api`) and passed in run 1.
  - The remaining 2 are real and predate the preview: Research › Limits and next asks for section "^Next phase" of
    `PHASE5_RESULTS.md` and gets HTTP 400, on the submitted release too.
