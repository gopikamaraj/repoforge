# Release merge notes (`release/submission`)

The branch was created from `research/specgen2` at `a10c1a7` (`git worktree add ..\repoforge-release -b release/submission research/specgen2`).

## Ancestry (Stage 0.1)

`git merge-base --is-ancestor <branch> release/submission`:

| Branch | Ancestor |
|---|---|
| research/phase4 | yes |
| research/phase5 | yes |
| research/lean | yes |
| research/specgen | yes |
| integrate/debugger | yes |

The LLM-first flow branches are already in the base: `step1-harbor-click`, `step2-factory`, `step3-drafting`, `step3b-local-flow` and `step3c-localflow-tuning` each have 0 commits outside it. The same holds for `research/phase0`–`phase3` and `tools/trace-ui`.

## Merges (Stage 0.2)

| # | Branch | Condition | Result |
|---|---|---|---|
| 1 | `main` | has commits not in the base | **skipped:** 0 commits outside the base (`main` and `origin/main` are ancestors) |
| 2 | `ui/revamp` | `docs/ui/UI_REVAMP_RESULTS.md` committed; worktree clean | **merged** `--no-ff` (6 commits). Both conditions held: the file is committed at `d8d28d9`, and `repoforge-ui` had 0 uncommitted changes. |
| 3 | `research/wave1` | `docs/research/wave1/WAVE1_RESULTS.md` committed; worktree clean; no Wave 1 process or container | **skipped:** the results file does not exist on the branch, and `repoforge-research-w1` has 28 uncommitted changes (evidence files). No containers were running (`docker ps` was empty). |

Not on the Stage 0 list, and so not merged: `overnight-extras` (6 commits outside the base).

## Conflicts in the `ui/revamp` merge

| File | Conflict | Resolution |
|---|---|---|
| `.gitignore` | both sides appended a block at the end: `lean/.lake/` (base), `tools/stitch/node_modules/` (ui/revamp) | kept both, base first |
| `ARCHITECTURE_DECISIONS.md` | both appended ADRs: R6, R5, R7, R8 (base) and ADR-UI-1 (ui/revamp) | kept both, base first; no numbering clash |
| `KNOWN_LIMITATIONS.md` | both appended sections: the Lean, Phase 5 and specgen sections (base) and "UI revamp" (ui/revamp) | kept both, base first |

`src/repoforge/cli.py` merged automatically: ui/revamp turns `repoforge ui` into a command group, adding `ui export`. No other code under `src/` overlapped. ui/revamp changes only `src/repoforge/ui/`, `cli.py` (the `ui` group), the UI tests and `pyproject.toml` package data. **No resolution changes how any flow behaves.**

## Offline suite after each step

`pytest -q -m "not docker and not network"`:

| State | Passed | Failed | Skipped | Evidence |
|---|---|---|---|---|
| base (`a10c1a7`; collected before the log-replay ranker tests were added) | 765 | 1 (`test_stepper.py::test_posts_need_the_page_token_and_the_page_origin`, the Windows socket race) | 1 (no local `.env`) | `evidence/suite-0-base.txt` |
| after the `ui/revamp` merge (`8f7ea62`) | 837 | 0 | 1 (no local `.env`) | `evidence/suite-1-after-ui-merge.txt` |
| after Stage 1 (`e6397de`: line endings, dependencies, socket-race fix), run 1 | 838 | 0 | 1 | `evidence/suite-2-stage1-run1.txt` |
| after Stage 1, run 2 | 838 | 0 | 1 | `evidence/suite-2-stage1-run2.txt` |
| after Stage 1, run 3 | 838 | 0 | 1 | `evidence/suite-2-stage1-run3.txt` |
| after Stages 2–3 code changes (`f281ee3`: portable paths, log-replay ranker, release scripts; docs-only edits uncommitted), 24 min 57 s while Docker validation ran | 841 | 0 | 1 | `evidence/suite-3-stage3.txt` |
| final code (`a7d83fe`: portable Lean manifest path, UI release metrics, release scripts), 16 min 43 s | 841 | 0 | 1 | `evidence/suite-4-final.txt` |

## Final merge: `research/promote` (with `research/world`) into `release/submission`

Prompt: `final-merge-prompt.txt`, Stage 1. Merge commit `8e30ead` (`git merge --no-ff research/promote`, from `312350a`). `research/promote` (`9a34a53`) contains all of `research/world` (`ce5f119`); both branch from the release base `a10c1a7`. `research/wave1` and `overnight-extras` stay out, as the prompt requires.

**Size:** 195 files, all additions on the incoming side except the four files below (no file deleted, no existing line removed).

| File | Conflict | Resolution |
|---|---|---|
| `.gitignore` | both sides appended a block after `lean/.lake/`: the release's hygiene block (Stitch `node_modules`, caches, `/out/`) and the world engine's `world/cache/` | kept both, release first |
| `ARCHITECTURE_DECISIONS.md` | both appended ADRs: ADR-UI-1 (release, via `ui/revamp`) and ADR-R9, ADR-R10 (world, promote) | kept both, release first; no numbering clash |
| `PITCH_NUMBERS.md` | both appended sections after the Lean section: the release's Repeatability, Cost and research-relation sections, and the world and promotion sections | the release version stays the source of truth for every submission number; the world and promotion sections were kept verbatim under a new `## Research results (not counted tasks)` heading (their `##` headings became `###`), with one sentence saying they add no shipped task |
| `src/repoforge/cli.py` | none (merged automatically) | adds the `world` and `promote` command groups and `factory generate --from-world` (default off: without the flag the specgen path is the release's) |

**No resolution changes how an existing flow behaves.** The only code file both sides touched is `cli.py`, where the incoming side only adds commands and one opt-in option. `repoforge --help` lists every command of both sides (`repo`, `verify`, `task`, `factory`, `variation`, `config`, `trace`, `sessions`, `advisor`, `lean`, `specgen`, `world`, `promote`, `ui`); `world --help` (`inventory`, `extract`, `fit`, `gaps`), each world subcommand's `--help`, `promote --help` (`status`, `calibrate`) and both promote subcommands' `--help` exit 0 (`docs/release/evidence/final/01-cli-help.txt`). Only `--help` was run for `world`: its stages can call a model.

**Offline suite after the merge** (`pytest -q -p no:cacheprovider -m "not docker and not network"`, at `8e30ead`): **875 passed, 0 failed, 1 skipped** (`tests/security/test_no_secrets.py`: no local `.env`), 10 min 37 s (`docs/release/evidence/final/01-suite-after-merge.txt`). Against the release's 841: the 34 tests the two branches add all pass, including `test_specgen.py::test_novelty_removes_names_the_library_has`, which failed on `research/promote` only because that worktree had no `workspace/click-pin` (PR-D7); this worktree has it.

## v1.5 merge (2 Dec 2026): `release/v1.5-candidate` into `release/submission` (v1.4)

- Merge base: `90bb414` (`v1.3-submission`). One textual conflict, in `docs/release/FINAL_REPORT.md` (end of section 9): kept v1.4's section 9 text and the candidate's new section 10; dropped the candidate's stale line "the 4 home-path lines in `drafts/dev/` are part of the v1.2 tree" (v1.3 redacted them). Section 9 is rewritten as the single current instruction in Stage 4.
- Auto-merged without conflict: `DISCLOSURE.md`, and the generated documents the candidate had regenerated. `tasks/SUBMISSION_SET.md` is regenerated from `scripts/release/submission_set.py` after the merge, not merged by hand.
- No code, task package, spec or test changed by the resolution; no flow behaves differently.
- Hygiene on what the merge brought in: 70 Harbor run archives under `evidence/var/` (11 variety tasks) were removed with `git rm`. Before removal their plain-text evidence (rewards, exit codes, test stdout, pytest/vitest text, agent logs, and for oracle and nop runs the feature and regression JUnit XML; 596 files) was copied unchanged to a `plain/` folder next to each task's `runs/` folder; none held a home path or the account name (`docs/release/evidence/v15/archive-extract.json`). 0 archives remain tracked. Relative-link check on the merged tree: 580 files, 172 links, 0 into archives; the same 10 template links in `src/repoforge/ui/static/index.html` as before (served from `static/`).
