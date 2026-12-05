# Stage 1: candidate recall (no model)

Code lists the candidates; this stage measures whether the right ones are on the list before any question is asked.

- **Generator:** `src/repoforge/advisor/candidates.py` (index, call graph, sites) and `templates.py` (positions, templates, fills).
- **Adapter:** `src/repoforge/adapters/click_bindings/advisor.py` (entries per spec operation, terms, raise fills).
- **Scripts:** `scripts/research/p4_truth.py` (ground truth), `p4_recall.py` (site recall), `p4_combo.py` (combination recall).
- **Raw data:** `evidence/01/truth/`, `evidence/01/recall-<set>-<split>.json`, `evidence/01/combo-<set>-<split>*.json`.

## Definitions

- **True site:** `(file, enclosing function or class)` of a changed code line, located in the old tree. P4-D2 defines this.
  - Docstring and comment changes are not sites.
  - Import-only module edits are not sites, because templates add imports.
- **Truth by set:**
  - E1: the hand binding's patch.
  - E2: the upstream diff, source files only.
- **Site list:** the top 50 functions reachable from the adapter's entries within call-graph depth 3, ordered by distance and then by the spec's terms (P4-D3). The adapter's "always" anchors are kept regardless of rank.
- **Site recall** is reported two ways:
  - **micro:** true sites listed / true sites;
  - **per item:** items with every true site listed.
- **Combination recall:** for each item, the oracle alone (no ranker, no questions) checks the generator's first N candidates in its own order. An item counts if some candidate passes the spec's full generated test module.

## Site recall

| Set | Split | Site recall (micro) | Items fully covered | List median / p90 |
|---|---|---|---|---|
| E1 | dev | **96.0%** (24/25) | 17/18 | 50 / 50 |
| E2 | dev | **84.6%** (44/52) | 7/9 | 50 / 50 |
| E1 | held-out | **100%** (11/11) | 9/9 | 50 / 50 |
| E2 | held-out | **88.9%** (8/9) | 3/4 | 50 / 50 |

- Both held-out sets were measured once, after the sites were locked (tag `p4-sites-locked`, commit fe67b57).
- Targets:
  - site recall ≥80%: met (E2 held-out 88.9%);
  - median list ≤50: met;
  - stop rule (held-out <50%): not triggered.

**Before the dev fix (P4-D4), E2 dev site recall was 55%.** Two causes:
1. Classes were keyed by bare name. Click's `parser.py` defines its own `Option` and `Argument`, which hid `core.Option`.
2. The entries missed the type `convert` methods, the parser's `_match_*` and the argument `process` paths.

### Misses and their causes

| Item | Set | Missed site | Cause |
|---|---|---|---|
| 4271fe28 | E1 dev | `types.py <module>` | A module-level constant. The generator lists functions only. |
| b64ea071 | E2 dev | `core.py <module>` | Module level (a constant, not only imports). |
| b64ea071 | E2 dev | `Command.parse_args` | Not reachable from the entries within depth 3. |
| b64ea071 | E2 dev | `Option.get_help_extra` | Not reachable (the spec has no help operation). |
| b64ea071 | E2 dev | `Option.to_info_dict`, `Parameter.to_info_dict` | Not reachable: info-dict serialization, which no spec operation exercises. |
| b64ea071 | E2 dev | `Parameter.value_is_missing` | Reachable but ranked out (52nd of 128). |
| b64ea071 | E2 dev | `parser._unpack_args` | Not reachable. |
| d314f45b | E2 dev | `parser.py <module>` | Module level. |
| 684b3f5b | E2 held-out | `Command.format_help` | Not reachable from the help entries within depth 3. |

- **b64ea071** is a 29-site refactor (the `UNSET` sentinel). Its other 22 sites are listed. No single-site edit can reproduce it, so it would be out of reach even with every site listed.
- **The only systematic gap is module-level edits:** 3 of 9 misses. A module-level position, such as new constants or sentinels, is the next candidate kind to add.

## Combination recall

Combination recall (oracle-only, 300 checks per item) was first measured on E1 dev before the fill and template fixes (P4-D15/16). Those runs are partial and kept in `evidence/01/combo-E1-dev-v1.json`.

| Item | Checks | Accepted | Why not |
|---|---|---|---|
| 00393594 | 272 | yes | |
| 047adef2 | 224 | yes (another correct site: `Option._infer_flag_kind`) | |
| 2cc7244b | 96 | yes | |
| 0b7a9acc | 300 | no | multi-site (3 sites) |
| 271effb3 | 300 | no | needs a new method |
| 28082793 | 300 | no | needs `inspect.isfunction` (fixed by P4-D16) |
| 2c70a0c1 | 300 | no | needs `inspect.cleandoc` (fixed by P4-D16) |
| 3d029e03 | 300 | no | predicate grammar too small (P4-D15) |
| 4271fe28 | 300 | no | module-level constant |
| 607316f9 | 300 | no | multi-site |

**Missing candidate kinds, grouped from E1 dev.** These are the next phase's inputs:
1. **Multi-site edits:** 0b7a9acc, 607316f9, 985ca165, 047adef2 (upstream), 70c673d3. The controller applies one candidate at a time. Stacking two accepted-partial candidates would need a partial-credit oracle signal.
2. **New method or new module constant:** 271effb3, 4271fe28. No template creates a definition.
3. **Fills beyond the grammar:** 61f8101f's predicate and 3d029e03's. P4-D15 widened the grammar to chains, `not`, and triples.
4. **Standard-library helpers:** 28082793, 2c70a0c1. P4-D16 fixed these with `swap-call` and automatic imports. After the fix, both are found in Stage 3: 28082793 by the model (1 compile) and by random.

### Is the known fix itself a candidate? (exact match, no oracle)

`scripts/research/p4_exact.py` applies the known patch (E1: the binding's; E2: upstream) and looks for a candidate whose module equals it up to formatting (`ast.dump`). This is a lower bound: an equivalent edit may pass the oracle without matching. For example, 28082793's `swap-call` passes the oracle and the replay, but it is not the binding's text. Generator after P4-D19 (`evidence/01/exact-<set>-dev.json`):

| Item | Set | Result | Rank (overall / within its site) |
|---|---|---|---|
| 00393594 | E1 | generated: `join-sep` at `Option.__init__` | 344 / 18 |
| 2c70a0c1 | E1 | generated: `transform-var help, inspect.cleandoc` (after P4-D19) | 3,945 / 517 |
| 6c4a77ba | E1 | generated: `cond-and-not` at `Option.get_default` | 621 / 31 |
| 8967b81b | E1 | generated: `guard-wrap` at `Option.get_help_record` | 16 / 7 |
| bf1e8be9 | E1 | generated: `swap-name` at `Option.get_help_record` | 5,198 / 1,652 |
| 0b7a9acc, 607316f9 | E1 | multi-file fix | |
| 11 other E1 items | E1 | not generated as written | |
| 94cc293e, 9caedb92, b64ea071, d314f45b | E2 | multi-file fix | |
| 25a88794, 32eec714, 7de47088, 83af9bb5, 985ca165 | E2 | not generated as written | |

E1 dev's 11 "not generated" items, by what is missing:
- class-level edits (047adef2, 70c673d3, 271effb3);
- a module constant (4271fe28);
- conditions outside the grammar (2cc7244b, 3d029e03, 61f8101f: three-atom conjunctions at specific positions);
- two-site fixes in one file (985ca165);
- other (28082793, aa6f3601, b36e3ede).

Several of these have an equivalent edit that does pass: the model accepted 28082793 and 70c673d3, and the heuristic 70c673d3.

## Combination recall on the locked generator

`scripts/research/p4_combo.py <set> <split> --budget 300 --workers 8`: the generator's candidates in its own order (no model, no questions), each checked by the oracle until one passes or 300 have been checked. The generator is the one at `p4-locked`. Records: `evidence/01/combo-<set>-<split>.json`.

| Set | Dev | Held-out |
|---|---|---|
| E1 | 7/18 | 3/9 |
| E2 | 1/9 | 1/4 |

Passing candidates and their order (1 = first checked):

| Item | Set / split | Site | Template | Order |
|---|---|---|---|---|
| 32eec714 | E2 dev | `Option.get_help_record` | cond-or | 5 |
| 70c673d3 | E1 dev | `Command.get_help_option` | memoize | 7 |
| 8967b81b | E1 dev | `Option.get_help_record` | guard-wrap | 10 |
| 047adef2 | E1 dev | `Context.__init__` | swap-name | 62 |
| bb7be1f6 | E1 held-out | `Option.get_default` | cond-or | 77 |
| 2cc7244b | E1 dev | `Option.get_help_record` | cond-replace | 83 |
| 28082793 | E1 dev | `Option.get_help_record` | swap-call | 133 |
| c653ec82 | E1 held-out | `Option.get_default` | cond-and | 144 |
| 1b0e19f5 | E1 held-out | `Option.get_error_hint` | guard-wrap | 175 |
| 3d3ea9c6 | E2 held-out | `Parameter.consume_value` | cond-replace | 224 |
| 6c4a77ba | E1 dev | `Option.get_default` | cond-and | 236 |
| 00393594 | E1 dev | `Option.__init__` | join-sep | 272 |

**Readings:**
- 3 of 12 have a passing candidate within the advisor's 25 compiles. Generator order alone does not reach the rest, so the ranking has to move them forward.
- 2c70a0c1's fix is generated (P4-D19) but at order 3,945, beyond 300. The model reached it in 4 compiles and 5 questions, in the P4-D20 probe and again in the final dev run, which is the clearest case of the ranking doing work.
- E2 is mostly out of reach: 1 of 9 dev and 1 of 4 held-out items have a passing single candidate. E2's fixes are multi-site (4 of 9 dev are multi-file) or need new code (e389b5ee: new message text; f1a41de4: a new `elif` branch).
- Several passing candidates are not the upstream or binding text (2cc7244b, 3d3ea9c6, 28082793): an equivalent edit passes the oracle.

`combo-E1-dev-v1.json` (first generator) and `combo-E1-dev-preD19.json` (before P4-D19, partial) are earlier E1 dev measurements, kept for comparison.
