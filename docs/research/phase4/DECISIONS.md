# Phase 4 decisions

Each decision names what was decided, why, and the evidence. Dev fixes are marked **dev fix**; nothing was changed after held-out results were opened.

**P4-D1 (sets).** E1-E4 are fixed in `SETS.md` before any model call (`scripts/research/p4_sets.py`), split 2/3 dev, 1/3 held-out with seed 20261201 (ids sorted, then shuffled). E2's rule: a commit whose replay was ever faithful with `binding_missing` and that no later non-model replay made encodable, plus Phase 3's binding-gap set. Commits whose spec is not faithful (c53d3732, 81930b58, af24c8de) are excluded by the rule.

**P4-D2 (ground truth).** A true site is `(path, enclosing function or class)` of a diff's changed lines, located in the old tree (`advisor/truth.py`). Docstring, comment and blank-line changes are not sites; module-level edits that are only imports are not sites (templates add imports); a nested def is located by its enclosing indexed function. E1's truth is the hand binding's patch (compiled at the parent, no model); E2's is the upstream diff (source files only). Phase 3's accepted model patches are recorded beside them (they can name other correct sites: 25a88794).

**P4-D3 (recall measure).** Site recall is per true site (micro) and per item (every true site listed). The list is the top 50 sites by (call-graph distance, then the spec's terms in names and code); the adapter's "always" anchors for the op family are kept regardless of rank.

**P4-D4 (dev fix: the index and the click adapter).**
- Classes are keyed `path::Name`. Click's `parser.py` defines `Option` and `Argument` too; keying by name hid `core.Option` (d314f45b: 0/8 -> 6/7).
- Entries per parameter: its type's `convert`, the parser's `_match_long_opt` / `_match_short_opt` for flags, `Argument.process` and `full_process_value` for arguments and nargs, `get_help_option` for help options; `get_default` for help fragments; `_build_prompt` for prompts.
E2 dev site recall 55% -> 85%, E1 dev 96%. Sites were then locked (tag `p4-sites-locked`, fe67b57) and held-out site recall measured: E2 89%, E1 100%.

**P4-D5 (spec tests).** The advisor's check is the spec's full generated test module (all derived cases and 20 differential rows: what the replay runs), not the public cases alone. Each worker has a slot (one package copy made once; a check overlays and restores the candidate's files): 0.4 s per check with 10 workers, against about 8 s with a fresh copy per check. Per-check timeout 30 s (a candidate that makes a test wait was costing 180 s).

**P4-D6 (candidates are descriptions).** A candidate is (position, template, fills) with a stable id; its source is made only when it is taken (`materialize`). Enumerating whole-module copies cost gigabytes.

**P4-D7 (dev fix: candidate order and fills).**
- Predicates over names the edited statement already uses come first, then by word overlap with that statement, then with the spec's terms. Bare atoms first, comparison forms next (`is None`, `== ""`), pairs last.
- Two-slot fills are ordered by the sum of ranks (diagonal), so neither slot is exhausted first.
- Every simple statement is a position (a swap of a name needs no literal in the statement).
- The help-rendered form of a string default is a literal fill (`""` -> `'""'`).
- The heuristic order is `2.0 x template prior + 0.15 x site rank + 0.5 x fill rank - 1.5 x terms in the statement`.
The known fixes of 8967b81b, 6c4a77ba and bf1e8be9 moved from absent or rank 2,673 into or near the first few hundred.

**P4-D8 (controller).** Budgets per spec: 25 compiles, 12 questions. Per site at most 4 templates, 3 edits per template, then the next site; unused compiles go to the remaining candidates in the generator's order with no more questions. `diagnose` moves the search past the decision it blames.

**P4-D9 (what the model sees).** The spec's own text (title, summary, parameters, operations), the public cases the unchanged library fails (the delta; Phase 3 advice 2), candidate code at the pinned commit and the decision log. After a failed check, `diagnose` gets the failing case's inputs and expected result only when it is public; otherwise "a hidden check failed (details are not shown)". Every prompt is checked against the commit's forbidden lines before it is sent.

**P4-D10 (the answer channel).** Structured output (the question's JSON schema with id enums as Ollama's `format`), thinking off, 400 output tokens, temperature 0, seed 20261201, one try per backend in the drafter (the ranker retries an invalid answer once itself, so invalid answers are counted, then falls back to the heuristic order). Phase 3's advice 1: fix the answer channel before the model.

**P4-D11 (acceptance on E1/E2).** The advisor runs alone (bindings off), as Phase 3's model-only calibration, inside the unchanged replay: a patch counts only if the replay finds it **encodable** (spec tests on the patched parent, upstream fail-to-pass, the parent suite without regressions; Docker). The in-rung spec-test acceptance is reported beside it.

**P4-D12 (ladder).** `compile_feature`'s ladder is binding -> search -> advisor -> Phase 3 model writer; `pipeline.py --advisor <model|heuristic|random>` turns the advisor rung on; the reference record names the rung (`advisor`) and keeps the advisor's record. Without `--advisor` nothing changes.

**P4-D13 (dev fix: the controller follows the generator, the rankers re-weight it).** First version: one site at a time (4 templates x 3 edits) discarded the generator's global order. The heuristic then missed 8967b81b although its fix was 16th in that order. Now the heuristic ranker asks nothing and checks the generator's order; the model and random answer the same questions at the same points and order the search hierarchically (locate's top 5 sites, then the rest; template order per site; the picked fill first), round by round. Locate shows each site's first line **plus the two lines sharing the most words with the spec's terms** (00393594: the model could not tell that `Option.__init__` builds the deprecation label from `def __init__(...)` alone).

**P4-D14 (dev fix: the delta for specs with no failing public case).** Help specs have no public case that fails on the unchanged code (help records are not public: the instruction states help rules as text only), so the model got no delta (00393594, 2cc7244b). The op description now names the **spec operation ids** whose tests fail on the unchanged code, read from each test's `@rule` tag (ids only; no inputs, no expected values); a failing help test names every help op of the spec.

**P4-D15 (dev fix: fills).** Grouped from the first 12 E1 dev items (model 2/12, heuristic 0/12; combination recall misses): 2cc7244b, 3d029e03 and 61f8101f need conditions the predicate grammar could not write. Atoms now include attribute chains the function reads (`self.type.min`); forms add `not x` and `== 0`; conjunctions of two and three atoms; up to 60 predicates per slot; the fill question shows 24 options (was 12).

**P4-D16 (dev fix: standard-library helpers).** 28082793 (`callable` -> `inspect.isfunction`) and 2c70a0c1 (`inspect.cleandoc(help)`) need a helper the module does not import. New template `swap-call` (a call's function replaced by one of the same shape); helper fills no longer require the module to import it: the edit adds `import <module>` after the last top-level import (standard library only: inspect, os, re, typing).

**P4-D17 (dev fix: depth at the top site).** In 2cc7244b the model's first site was right, but the search left it after 6 checks. The first site of locate's order now gets 5 templates and 4 edits per template in the first round (others 3 and 2).

**P4-D18 (dev fix: where the questions go).** The first fixed E1 dev runs gave model 1/10 (stopped at 10 items to save calls), heuristic 2/18 and random 1/18, against 7/18 for Phase 3's model writer on the same items. In the model's decision logs, diagnose was asked after every failed check and answered `fill` 8 times out of 8, which changed nothing. The 12 questions were spent before the search left the first site, and the first site used 20 of 25 compiles.
- 2c70a0c1: the model chose the right edit kind (`transform-var` with `inspect.cleandoc`) at the wrong site. The right site (`Option.__init__`, its second) got no template question and was searched in the generator's order.
- 2cc7244b: 7 of its 12 questions were `fill` diagnoses.

The fix:
- diagnose at most once per site, when that site's block ends without an accepted edit;
- a `fill` answer now gives more edits of the same kind (it used to be a no-op);
- the fill question is asked only for a site's first two kinds;
- the first site gets 4 kinds x 3 edits (was 5 x 4).

Budgets are unchanged (25 compiles, 12 questions). The heuristic path is unchanged, so its E1 dev run stands. The pre-D18 model and random runs are kept in `evidence/03-preD18/`, with 290 model calls; the Stage 3 total stays within 1,000.

**P4-D19 (dev fix: the generator did not list 2c70a0c1's fix).** The fix is `if help: help = inspect.cleandoc(help)` at the start of `Option.__init__`. The `transform-var` fills went variable by variable with every helper, and the per-slot cap of 15 reached only the first two or three parameters; `help` is the 13th. `scripts/research/p4_exact.py` (does any candidate equal the known patch, up to formatting?) confirmed the fix was absent. (variable, helper) pairs are now ordered by fit: a string helper (`inspect.cleandoc`, `os.fspath`) with a variable annotated `str` first, then by shared words with the spec's terms, then declaration order. The fix is now generated (3rd of its site's `transform-var` edits). This changes the generator, so the heuristic was re-run; the pre-D19 heuristic records are in `evidence/03-preD19/`.

**P4-D20 (dev fix: the model's fill choice ordered one edit, then near-duplicates).** After the single fill pick, a block followed the generator's order, which repeats one value: `ctx` with five helpers, `default_value` at three positions in a row (2c70a0c1, 2cc7244b, 00393594, D18 logs).
- The fill question now asks for a ranking of up to 3 edits (schema: `ranking` of ids from the list).
- Its 24 options are the block's most diverse untried edits: greedily, the edit whose fill values have been tried least, ties in the generator's order.
- After the picks, the block checks the least-tried values first.
- A `fill` diagnosis asks the fill question again over the untried edits.
- Random answers the same question shape (3 seeded picks).

Probe (2 items, 17 calls): 2c70a0c1 is encodable in 4 compiles and 5 questions (D18: not accepted in 25); 2cc7244b is still not accepted. Its fix is an `elif` with a three-atom condition at one of the site's many positions (ranked too low).

Model calls in Stage 3 before the final dev runs: 290 (pre-D18) + 103 (D18, including a stray E2 run a stopped queue started) + 17 (probe) = 410. The final dev runs are capped at 590, so Stage 3 stays within 1,000.

**P4-D21 (infrastructure fix: E4 patch files).** The E4 reference trees (`workspace/p4-mco/<owner>`, made by `git init`) inherited the global `core.autocrlf=true`. A patch's scratch checkout was CRLF, so `git diff` rewrote every file of the package; one wrong patch was 606 KB.
- Acceptance was unaffected: the spec-test check reads the candidate's files in memory.
- The trees now set `core.autocrlf=false` and `core.eol=lf`. The old trees were moved to `workspace/p4-mco-crlf`, not deleted.
- `p4_mutants.py --replay <stage> <ranker>` rebuilds each accepted wrong patch from its decision log, with no model, twice, and checks that the candidate is the one the run accepted.
- All 4 accepted E4 dev patches replayed identically: 429–491 bytes, the same candidates.

This is a reproducibility fix, not a ranking change.

**P4-D22 (ladder: wrong patches from the advisor).** `pipeline.py --advisor` also gives spec mutants that no binding compiles an advisor rung, before the Phase 3 writer. It runs on the mutated spec from the reference applied at the pin, as E4 does, and accepts only if the mutated spec's tests pass and an original test fails. The wrong patch is the reference plus the advisor's edit, diffed from the pin. A mutant's record names its rung (`advisor`) and keeps the advisor's record.

**P4-D23 (after the lock: capture of the ladder, no change to the advisor).** `sessions verify` on the first ladder sessions found two capture gaps; both fixes are capture plumbing:
- P4-D22 had put the advisor options (a live ranker) into the pipeline's step state ("state not stored: advisor", 7 of 8 steps). The mutant step now rebuilds them from `argv`.
- The `reference` and `mutants` steps read the spec path without declaring it, so they could not re-run. `stepper/flows/spec_compiled.py` now declares it.

The ladder was re-run after the fixes (`evidence/04-ladder.md`): its contracts are byte-identical, and a model-free ladder session passes the full verify (8/8). `scripts/research/p4_table.py` (reporting only) skips the E4 replay files. No advisor, controller, question or generator code changed after `p4-locked`.

Before P4-D13..17 (12 E1 dev items each, recorded in `evidence/03-prefix/`): model 2/12 encodable (00393594, 6c4a77ba), heuristic 0/12; 135 questions, 0 invalid answers, 0 output-cap hits. The fixed runs replace them (`evidence/03/`).
