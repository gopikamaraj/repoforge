# v1.8.4: Process flow labels from provenance

Tag `v1.8.4-submission` (commit `269923ba`), branch `release/v184`, from `v1.8.3-submission`. Nothing pushed.

## 1. Where the labels came from
The "Process flow" card (`src/repoforge/ui/static/factory.js`, `processDiagram`) read a **static flow definition**, the
list under "## Process flow" in `src/repoforge/ui/content/factory.md`. Each item carried a hand-typed kind in brackets
(`- **Plan** (human)`, `- **Idea** (human)`, `- **Spec (IR)** (human)`), the same for every task. No provenance field was read.
The "draft" badge came from the section's `status: draft`.

## 2. What changed (UI files only)
- New route `p/flow` (`factory_data.flow`, `product_api`, `export`) returns, for every task, who made Plan, Idea and Spec (IR).
- The card (`factory.js`) has a task selector and draws the flow of the chosen task; the badge is removed; the legend says
  "Claude Code (dev)", "model", "code". `factory.md` now says `(per task)` for the three steps. `svg.js` and `product.css`
  get a "dev" kind that reuses the existing colour. `docs/site` re-exported.
- Set A (21 cards, 18 counted + 3 reference): **Claude Code (dev)** for Plan, Idea and Spec (IR) of the 11 counted hand-specced
  tasks (DISCLOSURE.md: 11 of 18) and the 3 reference examples (14 cards) (DISCLOSURE.md: spec authored by Claude Code in a session).
- Set B (13, from each task's `provenance.json` decisions: gap = Plan, rules = Idea, specification = Spec): **model (gemma4:31b)**
  or **code (heuristic)** for Plan and Idea; Spec (IR) is **code** for all 13.
- Nothing reads "human". Tests: `test_process_flow_who_comes_from_each_tasks_provenance_never_human`, `test_process_flow_page_is_data_driven`.

### Where the labels depart from "set A = Claude Code (dev)"
The records say a model made some set-A steps, so those tasks show it: the 3 specgen tasks (Plan: code, enumerated; Idea and Spec:
model gemma4:26b, ids from code lists, DISCLOSURE.md "Generated (specgen round 2)") and the 4 Step 3 tasks (whole contract drafted
by a model: Gemini for 2, claude-cli for 1, Ollama local flow for 1; DISCLOSURE.md "Generated (LLM-first flow, Step 3)").
Showing "Claude Code (dev)" for those 7 would contradict DISCLOSURE.md.

## 3. Checks
- UI tests: 70 passed. Full suite: **1,152 passed, 2 skipped, 1 xfailed (KL-1), 1 deselected**.
- Deselected: `tests/research/test_capture_pipelines.py::test_spec_compiled_pipeline` (stepper capture, KeyError `contracts_root`). It fails
  the same way on the untouched v1.8.3 tree on this machine, so it is not caused by this change; not investigated further.
- Page opened (exported site, Playwright): set A `click-max-uses` Plan/Idea/Spec = Claude Code (dev); set A `click-trim-whitespace` = code
  (enumerated) / model (gemma4:26b) / model (gemma4:26b); set B `colorname` = model (gemma4:31b) / model (gemma4:31b) / code; set B
  `lowercasedletterstext` = code (heuristic) / code (heuristic) / code. No draft badge; no page errors.
- Diff against v1.8.3: 12 files, all under `src/repoforge/ui/`, `docs/site/` or `tests/unit/`. No pipeline code, `tasks/`, packages or evidence.
- ZIP `dist/repoforge-submission.zip`: 78,416,303 bytes, 18,550 files,
  SHA-256 `a3a9957f81522dc2ed19a8d4c32096e4738070dbe3dd01a95389b27f814e1365`. `verify_zip.py` against the public tree `f918ab6ce19ebd3268eede80541d8c7fb004e793` (the tag tree without the 123
  withheld archives): 0 problems. Identity scan of the ZIP: 0 hits. The v1.8.3 ZIP is kept as `dist/repoforge-submission-v1.8.3.zip`.
- No public snapshot commit was made for v1.8.4 (not asked for).
