# Design choices (UI revamp)

## Stitch did not run: the screens are hand-designed

Stage 1 was set up but did not run:
- `tools/stitch/generate.mjs` is a dev-only tool, never shipped.
- `node generate.mjs --env-file <main repo>/.env` stopped at once with **"key missing"**: the main repository's `.env` (`repo-forge/.env`) has no `STITCH_API_KEY` line.
- As the prompt's rule says, Stage 1 stopped there and the screens were designed by hand following Stage 2's rules.
- No Stitch project was created, no prompt was sent, and nothing is in `design/stitch/`.

**To generate the Stitch references later:**
1. Add `STITCH_API_KEY=...` to `repo-forge/.env`.
2. Run:
   ```
   cd tools/stitch && npm install && node generate.mjs --env-file ../../../repo-forge/.env
   ```
   The script reads only that one line, keeps the key in memory, and prints "key missing" or "key rejected", never the value.
3. It writes `design/stitch/<screen>/{prompt.txt, screen.html, screen.png}`, plus three `variant-<n>/` folders for Overview, Start here and How it works.
4. Compare those with the screenshots below and record any change of direction here.

Stitch's HTML is a reference only; the shipped UI stays plain HTML/CSS/JS.

## The brief, and how the hand design follows it

| Brief | Implementation |
|---|---|
| An engineering and evidence product, calm and precise, not a marketing page | Neutral surfaces, no imagery or gradients, sentence case, every number with a "source" chip |
| One accent plus neutrals; green and red only for pass and fail | `--accent` deep teal (`#0f6e6e` light, `#4fc1b9` dark); `--pass`/`--fail` used only in verdicts, the kill matrix and target bars, always with a glyph (✓ ✗) |
| Dense but readable, light and dark | 14 px base, 12.5 px tables, tabular numbers; `auto`, `light` and `dark` themes (`tokens.css`) |
| Left navigation with the two functions, tabs inside each function | A rail with Code Factory and Research, plus a Developer menu that keeps the old views unchanged; a sticky tab strip with arrow-key navigation |
| Diagrams as flat boxes and arrows | `svg.js`: flow, layered DAG, bars against a target marker, matrix; a coloured edge on each box shows who does that step (code, search, model, human, Harbor) |

### Why each screen looks the way it does

1. **App shell** (`screens/factory-overview-light-1440.jpg`):
   - The rail keeps the two functions one click away. The Developer menu is collapsed, so a judge does not land in the trace tools.
   - The top bar holds Tour, the theme toggle and Presentation, the three controls the owner needs while recording.
2. **Factory · Overview** (`factory-overview-*`): it follows the organisers' deck template in order, so the page and the deck tell the same story.
   - Six key-number tiles come early: a judge with five minutes sees the evidence before the prose.
3. **Tasks** (`factory-tasks-*`):
   - Each card holds the provenance bar, verdict, grid cell, rule kinds, pin tag and nearest-duplicate scores.
   - Excluded duplicates are shown below the counted tasks, not hidden.
4. **Task detail** (`factory-task-max-uses-*`):
   - Instruction and provenance sit side by side, then the spec graph, cases, diff and wrong solutions.
   - The kill matrix uses vertical column labels so every run fits on one screen. Red outlines mark the cells that catch a wrong patch, and a card per wrong patch names the rule it breaks.
5. **Validation** (`factory-validation-*`): one row per task. Every cell is a reward pill with a glyph and opens its source report.
6. **Run it** (`factory-run-*`): a picker, Start, the equivalent CLI, a step list with expandable input and output, then the kill matrix and a log tail. It is labelled "recorded" when Docker is busy or the page is a static snapshot.
7. **Submission** (`factory-submission-*`): one block per form field, with a live counter and a copy button; then the deliverables checklist and the no-secrets check.
8. **Research · Start here** (`research-start-*`): the objective first, then a six-step clickable flow with Back and Next and a one-line caption, then the findings with "how we know" links.
9. **How it works** (`research-how-*`):
   - The pipeline flow with a sticky side panel in five parts.
   - Then the code ladder bars and a real decision log, replayed byte-identically.
10. **Journey** (`research-journey-*`): one card per phase. Targets are bars with a target marker and a met or missed label, so misses are as visible as passes.
11. **Results** (`research-results-*`): six chart cards, each with a caption, a data table and source chips.

### Contrast

`tests/unit/test_ui_tokens.py` checks 16 text and background pairs in both themes against WCAG AA (4.5:1). Light grey "pending" text first failed at 4.14:1 and was darkened to `#58616c`. The lowest pairs are now 4.66:1 in light and 5.68:1 in dark.

### What the owner may want to change

- **Accent colour:** change `--accent` and `--accent-strong` in `tokens.css`, then run `pytest tests/unit/test_ui_tokens.py`.
- **Tile set on the Overview:** edit the tiles list in `factory.js` (`viewFactoryOverview`). The metric ids are listed in `docs/ui/INVENTORY.md`.
- **Text:** every narrative block is in `src/repoforge/ui/content/` and marked `status: draft`.
