# What changed after the submission

**The submitted release is tag submission-v1.8.5-public (6 Dec 2026) and is unchanged. Everything listed here came after it.**

The branch `preview` holds this work. Nothing here was counted in the submission, and none of it changes the 18
counted tasks or their packages. Dates are commit dates (IST, +0530) from `git log v1.8.5-submission..<head>`.
World version times are UTC, as recorded in each version's manifest.

Development branches (private repository): `release/v185` (9 commits after the tag), `preview/v1.9` (44 commits,
tag `v1.9-preview`), `preview/v2.0` (all of the above plus v2.0). `preview/v1.9` starts with the 9 `release/v185`
commits, cherry-picked, so `preview/v2.0` holds everything.

## 1. Release records (6 Dec 2026, 21:45)
- The v1.8.5 report and the ZIP-verification and identity-scan records of the submission snapshot. These are
  documentation of the release only (`docs/release/v185/`).

## 2. Web UI fixes (8 Dec 2026, 15:57 to 19:09)
Seven fixes to the existing pages:
- the team name and team leader on the Code Factory and Submission pages;
- the source drawer shows Markdown files rendered;
- the Judging criteria page shows its five cards (it showed "[object HTMLDivElement]");
- the recorded run on Run it no longer shows the Lean step as "pending";
- the Submission page links to the public repository, the release, the demo video and the deck;
- Run it groups tasks by who made them and shows recorded drafting and factory runs.

Main files: `src/repoforge/ui/product_api.py`, `ui/static/factory.js`, `ui/static/product.js`,
`ui/content/submission.yaml`, and the static export in `docs/site/`. These fixes were deployed to the demo VM's main
site on 8 Dec (V19-D1). The publish step moves them to the preview site.

## 3. v1.9: factory (8 Dec 2026, 19:43, to 9 Dec 2026, 04:01)
- **Four new spec operations.** Each comes with interpreter semantics, case and wrong-solution kinds, an instruction
  line, a hand-written click binding, menu rules, and a Lean operation with laws:
  - `config_lookup`: a value from a configuration key or section (E1);
  - `default_rule`, mode `extend`: the declared default is the starting value (E3);
  - `parse(value_map)`: named values map to stored values (E5);
  - `validate(suffix)`: allowed file extensions (E6).

  Lean and Python agreed on every fixture (0 disagreements).
- **19 new example tasks, all ACCEPTED by Harbor** with full validation, in `examples/v19/`. They are shown, not
  counted. Runs: `v19-e1-code` 5/5, `v19-e5-code` 5/5, `v19-e3-code` 5/5, `v19-e1-model` 2/2, `v19-e3-model` 2/2;
  the model runs used `gemma4:31b`.
- **The "Create a task" page.** You choose a gap and a chooser (code or the local model); code writes and checks the
  spec, then builds and validates it from block 2 of Run it. Tasks made there are never counted.
- **Blocked or left out:**
  - E2 (`pass_down`) is blocked: it needs a two-level tokenizer and a new IR shape (v1.9 B4).
  - E4 (`message_override`) was deferred (B5).
  - zod and jsoncpp are spec-only and were not built: the page shows them as "not supported yet" (B7).
  - The two mix runs were planned but not built into tasks (B8).
  - The v1.9 VM deploy was skipped (B6).
- **Regression:** every task submitted earlier is byte-identical after the changes (`scripts/v19/regress.py
  --lean --kernel --packages`, 34 tasks).

Main files: `src/repoforge/ir/`, `src/repoforge/catalogue/`, `lean/RepoForgeIR/`, `src/repoforge/ui/create.py`,
`adapters/page_repos.py`, `examples/v19/`, `docs/v19/`.

## 4. v2.0: the world engine pipeline, connected to the UI (9 Dec 2026, 04:05 to 13:06)
- **The update pipeline and its commands.**
  - `repoforge world update` runs 10 steps: domain, discovery, fetch, extraction, merge, review, version, re-fit of
    click, zod and jsoncpp, operation queue, and report. Every step is recorded, and every run replays with the
    network and model off.
  - Also: `world experiment`, `adopt`, `revert`, `compare`, `review`, `reset-demo`, `queue`, `prune-cache`,
    `correct`, and `repoforge ops draft`.
- **World versions.** Each update makes an immutable version. An `ACTIVE` pointer and an audit log record every
  change, and `revert` and `adopt` move between versions without rewriting them.
- **UI.**
  - World engine pages: Overview, Browse, Update, Review, Versions, Compare, Spec language, and Gaps.
  - A Settings page and one model-source selector shared by the pages.
  - A visitor can add their own Anthropic or Gemini key for the session. These sources are labelled "tested with
    mocked providers only". No live call with a real key was checked.
  - The house frontier source is hidden.
- **Operation drafting (experimental).** A model drafts a new spec operation, and code checks it in order. 0 of 3
  gap groups passed. There were 9 runs with `gemma4:31b`, 5 attempts each: 3 first runs that had two faults, 3
  counted runs, and 3 after the B8 fix. Adoption also needs the factory proof, which is not wired. The catalogue is
  unchanged.

Main files: `src/repoforge/world/` (update pipeline, versions, providers, `cli.py`), `src/repoforge/catalogue/draft.py`,
`src/repoforge/ui/world_api.py`, `ui/settings_api.py`, `ui/static/world.js`, and `docs/v20/` (DECISIONS V20-D1 to D34).

## 5. World data added by running the pipeline (9 Dec 2026; versions 2 to 15, 00:39 to 06:56 UTC; version 16 (correction C2) and version 17 (gap coverage), 10 Dec)
Version 1 is the world as committed before v2.0: 12 domains, 64 libraries, 551 capabilities. **The active version is
17: 14 domains, 88 libraries, 638 capabilities**, which is +2 domains, +24 libraries and +87 capabilities. Each step
of the active line:

| version | run | what it added |
|---|---|---|
| 2 | `s31-cli-c` (CLI domain) | +8 libraries, +34 capabilities; capabilities with 2+ peers went from 4 to 8 |
| 4 | `s32-json-c` (JSON, discovery only) | +4 libraries (simdjson, SwiftyJSON, flatbuffers, redisson), +0 capabilities |
| 5 | `s33-peers` (CLI, manual peers) | +6 libraries (CLI11, cxxopts, kong, and 3 wrong discovery finds) |
| 6 | `s36-d`, adopted from the JSON experiment matrix `s36-a..d` | +3 libraries (jackson-databind, jsoncons, yyjson), +16 capabilities |
| 11 | `s32-new-yaml-b` and its review `-r2` | new domain "YAML parsing and serialisation": +4 libraries, +29 capabilities |
| 14 | `retry-on-v11-b` and its review `-r1` | new domain "Retry and backoff policies": +4 libraries, +15 capabilities |
| 15 | correction C1 | -5 libraries, -7 capabilities (see section 6) |
| 16 | correction C2 | no count change: the wording of two provenance entries (see section 6) |
| 17 | coverage recomputed for the v1.9 operations | no count change: which gaps the catalogue covers (see section 7) |

- Versions 3, 7, 8, 9, 10, 12 and 13 are kept for the record. Each was reverted or replaced, and `PROGRESS.md` says
  why. Version 10 is the owner's own UI run, which was not activated.
- **Gaps at versions 15 to 17:** click 26, jsoncpp 27, zod 25. They rose from 14, 20 and 16 at version 8 when the review
  decided which disputed absences are real. Covered by the catalogue at version 17: click 5 of 26 (the four
  v1.9 gaps and "combine multiple argument validation rules"), zod 0 of 25 and jsoncpp 0 of 27 (not supported yet).
- **Who decided.** A Claude Code session, at the owner's request, decided the review queues: 113 items for YAML and
  the Retry review. It also chose the manual peers and wrote the two "human-entered" capabilities.
- Model use: local models only (Ollama: 265 calls to `gemma4:31b`, 64 to `gemma4:26b`). No paid frontier call was made.

## 6. Corrections (C1 before publishing, 9 Dec 2026, 12:42 to 13:06; C2 and C3 on 10 Dec 2026)
- **Provenance (correction C1, world version 15).** Versions 5 to 14 record some items as decided or entered by a
  "person". The owner entered none of them. They are now labelled "Claude Code session (at the owner's request)":
  - 5 peer libraries;
  - 2 capabilities;
  - 18 review approvals, which now also say the model's own check did not support them;
  - 96 absence decisions.

  The UI shows the label, and for capabilities also who approved them in review. The old versions stay as they were.
- **Wrong discovery finds removed (C1).** Each was removed with its reason; flatbuffers was kept.

  | library | reason |
  |---|---|
  | bat, fd, ui-ux-pro-max-skill | not a library (discovery limit) |
  | redisson, nestedtext | wrong domain (discovery limit) |

  The limit is now in `LIMITATIONS.md`, and `docs/v20/CORRECTIONS.md` records the correction.
- **Correction C2 (world version 16, 10 Dec 2026).** C1 relabelled who proposed the two s36-d capabilities but left
  their `verified_by` saying "person (entered with its source)". It now says "code (verbatim quote); entered by Claude
  Code session (at the owner's request)". Only `graph/provenance.json` changed, and the correction replays identically
  (139 files). The pipeline was fixed at the source too: a command-line run records its human input as entered by
  the Claude Code session unless `--entered-by person` is given, and the UI passes `--entered-by person` (V20-D34).
  Older runs keep their records and replay unchanged.
- **Correction C3 (audit wording, 10 Dec 2026; no new version).** 233 audit entries of the 9 Dec reviews
  (s32-new-yaml-b-r1, -r2 and retry-on-v11-b-r1) said "approved/rejected/verdict stated by a person"; the Claude
  Code session made those decisions at the owner's request. No audit line was edited: the Versions page renders them
  through the correction with the session's name and marks them "C3", and one appended audit line records C3.
  `world review` from the command line now records the session unless `--by person` is given (the UI passes it), and
  peers named on the command line follow the same `--entered-by` rule as human input.
- **argc reviewed and kept.** The acceptance test asked whether `sigoden/argc` (a Bash CLI framework written in Rust)
  is a library. The owner kept it: its 7 capabilities quote its own docs. No correction C4.
- **Labels.**
  - The house frontier source is hidden unless the owner configures it. The code is kept.
  - Visitor keys are labelled "tested with mocked providers only".
  - "Draft an operation" is labelled experimental.
  - zod and jsoncpp in Create a task are labelled "not supported yet".
- **Regression before publishing.** On this tree, every task submitted earlier is still byte-identical: 34 of 34
  packages rebuilt identical, and 1,993 Lean certificates kernel-checked again with 0 failures
  (`docs/v20/evidence/regress-full.json`).
- **Withheld from this snapshot.** The raw run folders are withheld; the drafts from before V20-D29 held absolute
  local paths. Their summaries are included (`docs/v20/evidence/drafts-summary.json`), and `DISCLOSURE.md` says so.

## 7. Fixes found by the live checks (9 to 10 Dec 2026)
- **Research pages on a public clone.** These pages read 4 files from research branches that a public clone does not
  have: Results lost its Phase 5 and Wave 1 rows, 5 headline numbers showed "–", and Limits and next failed with
  HTTP 400. The submitted release has the same gap.
  - The preview now ships byte-for-byte copies of those 4 files in `docs/branch-copies/`, read only when the branch
    is missing (`scripts/post/branch_copies.py`, with a test that they equal the branches).
- **Rate limits are shown.** When GitHub or a registry refuses requests during an update (HTTP 403/429), the step
  now says which site refused and that its results are missing. Before, it showed only smaller counts.
- **The v2.0 report** marks its superseded statements and lists the current facts at the top.
- **Experiment form (10 Dec).** Choosing the local model as the source now ticks the `local` input, and starting
  with the local source but without that input is refused with an explanation. Before, such a run used no model.
  The inputs are explained under their checkboxes. Browser suite `scripts/v20/ui_e2e.py`: 34 of 34
  (`ui-e2e-20261210.json`; two of its checks updated because Vertex is now hidden rather than shown disabled).
- **Create a task works again (10 Dec, found by the acceptance test).** Every create run had crashed after about
  13 s with `KeyError: 'config_lookup'`: the brief a model reads listed effect tags for 17 operations, and the v1.9
  operations were missing. The tags now live in one module keyed to the catalogue's operations (`ir/effects.py`),
  read by the brief and the guardrails, and a test fails naming any operation without them (V20-D36).
- **Gap coverage (world version 17).** The Gaps page read a stored mapping made by a model in world v1, before the
  v1.9 operations, so every click gap said "not covered". Coverage is now computed by code from the factory's own
  rules and the catalogue's operations, with no model (V20-D35): `config_lookup`, `default_rule`, `parse(value_map)`
  and `validate(suffix)` cover their four v1.9 gaps. "Use this gap" is offered only on covered gaps, which are
  exactly the gaps Create a task honours (before, it quietly picked another gap).
- **A failed create run says why.** The page shows the run's last error line with paths cut to file names, not only
  "exit code 1".
- **Build and validate works on the VM (10 Dec, found by the live proof).** The Docker wait read free RAM through
  PowerShell, so every build of a page-made spec on the Linux VM stopped with `build_error`; it now reads
  `/proc/meminfo` there (V20-D39). The Lean manifest no longer records the spec's absolute path.
- **Lineage panel (10 Dec).** Block 2 shows each page-made spec's lineage: gap, operations, spec, Lean certificates
  with a "Re-check in Lean" button (kernel-checks them again on the server; one job at a time, rate-limited per
  session) and the Harbor runs (V20-D38).
- **Block 2 shows the oracle repeat (10 Dec).** Right after a build, the summary read "oracle repeat –" although
  Harbor had recorded it; it now shows the recorded reward (the lineage panel always listed it).
- **Live proof on the VM preview (10 Dec):** `docs/post-submission/live-proof-20261210/` holds the screenshots and
  timings of each run.
- **Limits seen in the live model runs (10 Dec, `PROGRESS.md`):**
  - Discovery shares GitHub's anonymous limits from the VM (no token is ever sent), so a discovery run can be
    refused; the step says so. Experiments that name their peers do not need GitHub search.
  - The local model server is shared. One run stopped when it did not answer a call; there is no automatic
    retry, and the same run succeeded when started again.

## 8. Deployment
- 8 Dec: the section 2 UI fixes were deployed to the demo VM's main site.
- v1.9 and v2.0 were not deployed before this publish.
- This publish deploys `preview` as a separate service beside the submitted release, at its own address. The main
  site stays on `submission-v1.8.5-public`.
- 10 Dec: Lean (elan, `leanprover/lean4:v4.36.0`) was installed on the VM and `lean/` built once in the preview's
  checkout, so the preview's create gates and Run it's Lean step run there (V20-D37). The submitted release never
  calls Lean; its checkout was not touched.
- 10 Dec, for building specs made on the preview's page (V20-D37), all outside git and for the preview only:
  - `workspace/click-full`, the packaging clone, copied locally from the VM's own full click clone at
    `cf19179e8e2f` (no network fetch);
  - the click adapter's two pinned base images, pulled by digest:
    `python:3.12-slim@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5` and
    `ghcr.io/astral-sh/uv:0.13.1@sha256:4a1f3666816dafadd20ceb71eac9a7d56d7ef30279f7d64048519ab901ada336`;
  - the preview's proxy allows `POST /api/made/lean-recheck` (Re-check in Lean). Only that line of the preview
    block changed; the main site's block is byte-identical.
  - The research test image on the VM uses the current environment recipe (pinned apt versions, agent user); the
    phase 0 image was never rebuilt after release Stage 3. (V20-D39: `research-click-env:8.5.1` is a tag on the
    VM's click environment image, checked before tagging; undo with `docker rmi research-click-env:8.5.1`.)
- During the publish (9 Dec), the section 2 fixes were removed from the main site, which again runs exactly
  submission-v1.8.5-public. From 8 Dec to 9 Dec the main site ran the release plus those fixes.
