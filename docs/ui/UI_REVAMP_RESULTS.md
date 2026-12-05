# UI revamp: results

Branch `ui/revamp`, worktree `repoforge-ui`. Nothing was pushed or merged.

## How to open it

```bash
repoforge ui --port 8765                  # http://127.0.0.1:8765/  (opens on Code Factory · Overview)
repoforge ui export --out docs/site       # static snapshot; open docs/site/index.html or serve it with GitHub Pages
```

- **Guided tour:** `http://127.0.0.1:8765/#/factory/overview?tour=1`, or the **Tour** button. It has 12 stops and runs on Enter, the arrow keys and Escape.
- **Presentation mode:** the **Presentation** button, or `?present=1` (larger type and spacing, for recording and screen sharing).
- **Theme:** the **Theme** button, or `?theme=light|dark`.
- **The old views:** the trace views and the step debugger are under **Developer** in the rail, at the same URLs (`#/runs`, `#/debug`, …).

## What changed

| Function | Tabs |
|---|---|
| **Code Factory** | Overview · Tasks · Task detail (kill matrix) · Validation · Variation · Run it · Judging criteria · Submission · Limitations and disclosure |
| **Research** | Start here · How it works · Journey · Results · AI's role · Limits and next · Glossary |
| **Developer** | the earlier views, unchanged |

- **Numbers:** every number on a page comes from `src/repoforge/ui/metrics.py` (35 metrics) or from the task data, computed from committed evidence when the page renders. Each one carries a **source** chip that opens the file.
- **Narrative text:** in `src/repoforge/ui/content/`, all marked `status: draft`, with sources listed per section.
- **No factory changes:** the factory behaves as before. The UI reads data and uses the existing session and stepper endpoints. The runtime is standard-library Python plus plain HTML, CSS and JS, with no CDN, no external fonts or images, and no build step.
- **Decision:** ADR-UI-1 in `ARCHITECTURE_DECISIONS.md`.
- **Limitations:** the "UI revamp" section of `KNOWN_LIMITATIONS.md`.

## Design: hand-made, because Stitch did not run

Stage 1 stopped with **"key missing"**: the main repository's `.env` has no `STITCH_API_KEY` line. As the prompt requires:
- the screens were designed by hand following Stage 2's rules;
- no Stitch project was created and no prompt was sent;
- a Stitch connector became available in this session later; it was not used, under the same rule.

The tool to generate the Stitch references later is `tools/stitch/generate.mjs` (dev only). The reasoning per screen and the re-run steps are in [design/DESIGN_CHOICES.md](../../design/DESIGN_CHOICES.md).

## Screens

All screens are in [docs/ui/screens/](screens/): 147 files, 16 MB.
- **Main set:** 18 routes at 1440, 1280 and 1024 px in light and dark (108 shots).
- **Presentation mode:** the same 18 routes at 1440 px in both themes (36 shots).
- **Live run:** 3 screenshots.

The 18 routes are the 16 tabs plus two more task details (duration, variadic-min). File names follow `<route>-<theme>-<width>[-present].jpg`.

| Screen | Light, 1440 | Dark, 1440 | Design notes |
|---|---|---|---|
| Factory · Overview | [light](screens/factory-overview-light-1440.jpg) | [dark](screens/factory-overview-dark-1440.jpg) | [DESIGN_CHOICES §1–2](../../design/DESIGN_CHOICES.md#why-each-screen-looks-the-way-it-does) |
| Factory · Tasks | [light](screens/factory-tasks-light-1440.jpg) | [dark](screens/factory-tasks-dark-1440.jpg) | §3 |
| Task detail, max-uses (kill matrix) | [light](screens/factory-task-max-uses-light-1440.jpg) | [dark](screens/factory-task-max-uses-dark-1440.jpg) | §4 |
| Factory · Validation | [light](screens/factory-validation-light-1440.jpg) | [dark](screens/factory-validation-dark-1440.jpg) | §5 |
| Factory · Variation | [light](screens/factory-variation-light-1440.jpg) | [dark](screens/factory-variation-dark-1440.jpg) | – |
| Factory · Run it | [light](screens/factory-run-light-1440.jpg) | [dark](screens/factory-run-dark-1440.jpg) | §6 |
| Run it, live max-uses run | [mid-run](screens/factory-run-live-02-light-1440.png) · [later](screens/factory-run-live-05-light-1440.png) · [final](screens/factory-run-live-final-light-1440.jpg) | – | §6 |
| Factory · Judging criteria | [light](screens/factory-judging-light-1440.jpg) | [dark](screens/factory-judging-dark-1440.jpg) | – |
| Factory · Submission | [light](screens/factory-submission-light-1440.jpg) | [dark](screens/factory-submission-dark-1440.jpg) | §7 |
| Factory · Limitations | [light](screens/factory-limits-light-1440.jpg) | [dark](screens/factory-limits-dark-1440.jpg) | – |
| Research · Start here | [light](screens/research-start-light-1440.jpg) | [dark](screens/research-start-dark-1440.jpg) | §8 |
| Research · How it works | [light](screens/research-how-light-1440.jpg) | [dark](screens/research-how-dark-1440.jpg) | §9 |
| Research · Journey | [light](screens/research-journey-light-1440.jpg) | [dark](screens/research-journey-dark-1440.jpg) | §10 |
| Research · Results | [light](screens/research-results-light-1440.jpg) | [dark](screens/research-results-dark-1440.jpg) | §11 |
| Research · AI's role | [light](screens/research-ai-light-1440.jpg) | [dark](screens/research-ai-dark-1440.jpg) | – |
| Research · Limits and next | [light](screens/research-limits-light-1440.jpg) | [dark](screens/research-limits-dark-1440.jpg) | – |
| Research · Glossary | [light](screens/research-glossary-light-1440.jpg) | [dark](screens/research-glossary-dark-1440.jpg) | – |
| Presentation mode | [Overview](screens/factory-overview-light-1440-present.jpg) · [kill matrix](screens/factory-task-max-uses-light-1440-present.jpg) | [Overview](screens/factory-overview-dark-1440-present.jpg) | – |

## Content drafts the owner must review

Every item below was drafted by Claude Code from the repository's documents. Each is marked `status: draft` and lists its sources in an HTML comment. None of them types a number: all numbers are `{{metric:…}}` placeholders, and a test enforces this.

- **`content/factory.md`** (21 sections):
  - problem, idea, opportunity (USP), features, process, architecture, cost, numbers;
  - tasks-intro, validation-intro, variation-intro, variation-note, run-intro;
  - five judging sections (`judging-*`);
  - limits, ai-use, manual-edits.
- **`content/research.md`** (12 sections): objective, why, stepthrough, findings, how-intro, ladder, modulo, journey-intro, results-intro, ai-role, limits-intro, glossary-intro.
- **`content/glossary.yaml`:** 31 terms (short and long definitions).
- **`content/tour.yaml`:** the 12 tour stops (title and text).
- **`content/submission.yaml`:** the **Prototype brief** and **Technology stack** fields. Both are within the 1,024-character limit, counted after their metrics resolve.

## Links and fields the owner must fill in

All of these are in `src/repoforge/ui/content/submission.yaml` and are empty now. The Submission tab shows each as missing until it is set.
- `team.name` and `team.leader`;
- `links.repository`: the public GitHub repository;
- `links.video`: the demo video;
- `links.deck`: the deck PDF, 5 MB or less;
- `links.release`: the release ZIP.

## Gaps that still show "not measured yet"

All 35 registered metrics resolve from committed data. The gaps below are labelled on the page; no number is invented for them.
- **Phase 5 tasks (variadic-min, count-cap, value-pattern):**
  - the existing-suite baseline, because their packages are not committed;
  - public/hidden and the expected outcome per case, because their specs live on `research/phase5` and the deriver here is Phase 4's.
- **Build twice:** byte-identical rebuild hashes exist only for the three Phase 5 tasks.
- **Per-test Harbor results for the research-IR tasks:** never committed. Their kill matrices use the pipeline's Docker runs and are labelled that way. The live run below produced Harbor per-test results for max-uses; they are kept in `docs/ui/evidence/`, not in the task data.
- **Team, leader and links:** see above.
- **Wave 1:** its stages show what `research/wave1` records. Wave 1 is unfinished, so its results are not measured yet.
- **Agent difficulty (frontier agents on the tasks):** not measured.

## Verification

| Check | Result |
|---|---|
| Offline suite (`pytest -q -m "not docker and not network"`) | **763 passed, 1 skipped, 29 deselected** in 11 min 43 s ([evidence/pytest-offline.txt](evidence/pytest-offline.txt)). The skip is `test_no_secrets.py`'s local `.env` check: the worktree has no `.env`, by design. |
| New tests | `tests/unit/test_ui_product.py` and `tests/unit/test_ui_tokens.py`, included above. The parametrised rule-tag test was added during that run; it passed separately (3 passed). |
| Browser check on the local server: 18 routes, 3 widths × 2 themes, plus presentation mode | 144 page loads: 0 console errors, 0 page errors, 0 external requests ([screens-check.json](evidence/screens-check.json), [screens-present-check.json](evidence/screens-present-check.json)) |
| Static export opened from `file://`: 18 routes in both themes | 0 console errors, 0 page errors, 0 failed or external requests ([static-export-check.json](evidence/static-export-check.json)) |
| Keyboard (`evidence/keyboard-check.json`) | tabs move with the arrow keys and keep focus; metric tooltips open on focus with `aria-describedby`; Escape hides them; Enter opens and Escape closes the source drawer; all 12 tour stops highlight their target and keep focus on Next |
| Contrast (`tests/unit/test_ui_tokens.py`) | WCAG AA on 16 text/background pairs in both themes; lowest 4.66:1 (light), 5.68:1 (dark) |
| Export (`repoforge ui export --out docs/site`) | **4,049,632 bytes (3.9 MB)**, under the 25 MB cap: 358 baked responses and 302 source files. Secret scan: **clean**. It includes the demo decision log `E1-1b0e19f5`; a search for the user's home folder name found nothing. |
| Live check, Docker free | see below |

### Live check: max-uses, run from the Run it tab

- **Started from the page.** The **Start live run** button created session `20261129T050125Z-spec_compiled-6f3d70` through the existing session endpoints. No model was used.
- **Steps:** all ten steps passed: spec, reference, cases, tests, Docker sanity, spec mutants, instruction, contract, task build, and Harbor task validate (848 s).
- **Verdict:** Harbor gave **ACCEPTED**:
  - oracle reward 1, behaviour 55/55;
  - nop reward 0, behaviour 0/55;
  - the four wrong patches reward 0, with 50, 42, 33 and 53 of 55 behaviour tests passing;
  - the oracle repeat reward 1;
  - guards 3/3 and regression 2434/0 on every run.
- **The kill matrix filled in live:** it went from seven pending columns to all filled, one column per finished Harbor run. Each wrong patch has at least one failing behaviour test (red outline), so all four are caught.
- **Two fixes during the check:** after the run, the live matrix's Rule column and "Breaks" lines were empty. They now come from the package's test tags and the session's contract.
- **Page health:** no page errors during the 17-minute run, and no console errors or external requests on the re-check.
- **Evidence:**
  - [live-max-uses-summary.json](evidence/live-max-uses-summary.json);
  - the per-poll log [live-max-uses-log.json](evidence/live-max-uses-log.json), with home paths replaced by `~`;
  - Harbor's [summary](evidence/live-max-uses-validation-summary.md);
  - the screenshots in the table above.

## Safety

- **`.env`:**
  - `git check-ignore` confirms `.env` is ignored in the main repo;
  - Claude Code never opened it;
  - `tools/stitch/generate.mjs` reads only its `STITCH_API_KEY` line, in memory.
- **The source routes** refuse `.env*` (except `.env.example`), `..`, absolute paths, `.git`, `.repoforge`, `repoforge-data` and `workspace/`. Tests cover this.
- **The export:**
  - leaves out model prompts, model-call records and drafts;
  - includes one demo decision log;
  - replaces home paths with `~`;
  - runs a secret scan over every baked response and source file, and refuses to write anything on a hit. A planted-secret test covers this.
