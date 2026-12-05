# Stage 2: controller and typed questions

Code: `src/repoforge/advisor/` (repo-agnostic) and `src/repoforge/adapters/click_bindings/advisor.py` (the click adapter). The model never edits code: it answers questions about lists that code made, code checks every answer against the list and the source, makes every edit (an exact text span located with `ast`, the module then round-tripped through libcst), and accepts only what the oracle passes.

## Modules
| module | what it does |
|---|---|
| `candidates.py` | AST index of the package at the target SHA (functions, classes keyed `path::Name`, call graph with `self.` / `super()` / override / unknown-receiver edges); `list_sites` (breadth-first from the adapter's entry symbols, ranked by distance then the spec's terms); `positions` (body start/end, before returns, around loops, after `super().__init__`, if-conditions, statements); stable ids `s-`/`p-` + sha1 |
| `templates.py` | 15 edit templates (guard and condition edits, `elif` branch, guard-raise, guard-return, transform, swap a name, join with a separator, memoize, drop a raise guard, attribute init, append) and their fills (scope names and `self.` attributes ranked by the statement at the position, then the spec's terms; the spec's literals); candidates are descriptions with a stable id `c-` + sha1(position, template, fills), applied on demand (`materialize`) |
| `oracle.py` | the spec's interpreter-derived tests (all derived cases and 20 differential rows: the module the replay runs) against a copy of the package with the candidate overlaid; one slot per worker, parallel |
| `questions.py` | the five typed questions, their JSON schemas (ids are enums of the listed ids) and the answer check |
| `rankers.py` | `ModelRanker` (asks; an invalid answer is retried once, then the heuristic order is used), `HeuristicRanker`, `RandomRanker` (seeded); `AdvisorClient` (structured output, thinking off, output budget 400 tokens, one try per backend, a cross-process call budget and call log) |
| `controller.py` | the search and its budgets; the decision log (`Log`); `replay` |
| `run.py` | one advisor run: delta (public cases failing on the unchanged code), op description, controller, patch |
| `logreplay.py` | `repoforge advisor replay <session>` |
| `truth.py` | ground-truth sites of a diff (Stage 1) |

## Questions (each answer is JSON constrained by a schema; only listed ids are valid)
| question | input | answer | when |
|---|---|---|---|
| `locate(op, sites[])` | the op description, up to 20 sites (file, function, first line) | ranked site ids, one-line reason each (at most 5) | once per spec |
| `template(op, site, templates[])` | the site's source (numbered, first 60 lines), the edit kinds available there | ranked template ids (at most 4) | per site tried, when more than one kind applies |
| `fill(slot, options[])` | the site's source, up to 12 concrete edits of that kind | one option id | per (site, template), when more than one edit |
| `assign(ops[], sites[])` | ops and sites | op -> site pairs | multi-site specs (implemented; see Stage 4) |
| `diagnose(failure, decisions[])` | the decisions of the failed patch (site, kind, edit), the failure: a **public** case's inputs and expected result, or "a hidden check failed (details are not shown)" | the id of the decision most likely wrong | after each failed check |

The op description holds the spec's own text (title, summary, parameters, operations) and the public cases the unchanged library fails (the delta; P3 advice 2). It never holds test source, hidden cases or the upstream diff: every prompt is checked against the commit's forbidden lines (`leak_lines`: the commit message, lines the commit adds to code and tests) before it is sent, and a hit refuses the prompt (falls back to the heuristic order).

**Grounding.** An answer that is not JSON, does not match the schema or uses an id that is not in the list is **invalid**; the question is retried once; if it is still invalid, the heuristic order is used for that question. Invalid answers are counted per question.

## Controller
1. `locate` orders the sites (top 20 that have candidates).
2. For each site in that order: `template` orders the edit kinds there (at most 4 tried per site); for each kind, `fill` picks the first edit among its first 12; up to 3 edits per kind.
3. Each edit: materialize (apply + parse), libcst round-trip, oracle. Accept on a full pass.
4. After a failed check: `diagnose`. Blaming the site moves to the next site; blaming the kind moves to the next kind; blaming the edit tries the next edit.
5. Unused compile budget then goes to the remaining candidates in the generator's order (no more questions).

Budgets per spec: **25 compiles** (oracle checks) and **12 questions**. The three rankers use the same controller and budgets: (a) the model; (b) the heuristic (call-graph distance to the API symbol, then the spec's terms); (c) seeded random (seed = 20261201 XOR the item's hash).

## Decision log and replay
Every question (kind, ranker, options count and hash, answer, valid, invalid count, fallback, calls, tokens, cap hits, prompt SHA-256), decision (site order, site, template, fill, diagnose), check (candidate, applied, ok, first failure) and verdict is written through complete capture (`advisor.question`, `advisor.decision`, `advisor.verdict`), with `advisor.setup` (spec, checkout, adapter, list sizes) and `advisor.patch` (the patch's SHA-256). `repoforge advisor replay <session>` regenerates the candidate list at the same checkout with code only, checks every decided candidate exists in it, re-applies the accepted one and compares the patch's SHA-256 with the recorded one (no model).

## Model check (one call, counted in Stage 3's budget)
`gemma4:26b` (the drafting client's local backend), a two-site `locate` question: schema-valid answer, 189 tokens in / 63 out, 15.1 s, no output-cap hit.

## Unit tests (no model, no Docker): `tests/unit/test_advisor.py`, 9 passed
- candidate, site and position ids are stable across rebuilds and unique;
- the call graph reaches callees (`self.m()`) and base classes (`super()`);
- answer checks: valid JSON with listed ids accepted; unknown ids, bad JSON, wrong shapes rejected; fenced JSON tolerated; `assign` checks both op and site ids;
- the controller finds the one accepted edit with the heuristic ranker, logs questions, checks and the verdict, and asks no question without a model;
- the compile budget is enforced (7 of 7);
- a model ranker whose answers are invalid is retried once, counted (2 invalid) and falls back;
- a prompt holding a forbidden line is refused without a call;
- the decision log replays to the same candidate and the same source with no model, and a log naming a candidate that is not in the list fails.
