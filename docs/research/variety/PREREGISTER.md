# Variety night: pre-registration

Written 1 Dec 2026, before any measurement of Stages 1-5. Nothing below is changed after results are seen; a new
measure is added with a new label and the date instead.

## M1. Variation card (one per task, computed by code)

`repoforge variation cards` computes each field from the contract, the reference patch and (where there is one) the
IR spec. Counted tasks are the entries of the set files with `counted = true`.

| Field | Rule |
|---|---|
| repo | the contract's adapter name |
| task type | the contract's `task.type`: feature / change / bugfix |
| API surface | first rule that applies: (1) the IR spec's `api` items: the owner class (a new type or a class derived from a parameter type = "type class"; "Option", "Argument", "Parameter", "Context", "Command"; a new module export = "function"; a method added to a schema class of a schema library = "schema method"); (2) public definitions the reference diff adds; (3) the classes of the functions the reference diff touches (most functions wins, ties by name) |
| behaviour family | IR tasks: the first family in the priority list below whose op is in the spec. **Bugfix tasks: the same list applied only to the op(s) the bug changes.** Tasks without an IR spec: from the contract's declared area (marked "declared") |
| rules | number of ops other than `read_source` and `format_error` (no IR: n/a) |
| interacting rules | number of those ops that share a parameter with another of them (no IR: n/a) |
| sources | union of the `read_source` sources (no IR: n/a) |
| phases | declaration (`declare_check`), invocation (any value op), help (`help_fragment`, `help_option`), prompt (`prompt`) (no IR: n/a) |
| code sites | the functions the reference diff touches |

Family priority (first match wins):
1. `declare_check` → declaration check
2. `help_fragment`, `help_option` → help
3. `prompt` → prompt
4. `activate` → flag activation
5. `merge` → shared-destination merge
6. `conflict`, `require_together` → cross-parameter
7. `accumulate` → accumulation
8. `validate` → validation
9. `transform` → transform
10. `parse` → parsing
11. `extension` → the extension's family: `wrap_bulleted_list` text layout; `callable_default` computed default;
    `count_value` accumulation
12. `record_state` → source reporting
13. `resolve_precedence` → source precedence

A `format_error` op belongs to the family of the op that routes its failure to it.
Declared-area families (no IR): help-formatting → text layout; testing → diagnostic output; error-reporting → error
reporting; decorators → context state; core-context → context state; types → parsing; core-parsing → source
precedence.

## M2. IR-structure distance (descriptive, not a gate)

For two tasks with an IR spec: `D = 1 - |A ∩ B| / |A ∪ B|`, where a task's set holds one element per distinct
(op kind, key parameters) and one per contract rule kind. Key parameters: `read_source` source; `resolve_precedence`
order; `validate` predicate kind and which bounds are set; `transform` function; `parse` grammar kind; `accumulate`
policy and whether a maximum is set; `conflict` symmetry; `help_fragment` slot and key; `declare_check` tested
attributes; `activate` set fields; `merge` policy; `format_error` error class; `extension` name; others none.
A bugfix task's set also holds one element `bug:<mutation kind>:<op kind>`.

Reported: minimum and median pairwise D over counted tasks with an IR spec, (a) all such pairs and (b) without
cross-repository pairs that share one spec; plus the number of tasks left out for having no spec.

**This measure is descriptive.** The two-part duplicate measure of specgen round 2 failed its calibration, so
nothing here decides what is counted.

## M3. Strict code-site gate (binding, unchanged)

`S_site = max(function-level Jaccard, changed-line Jaccard)` of the two reference patches, as in
`scripts/release/nearest.py`. A new task counts only if `S_site < 0.5` against every task already counted
(the 18 at the base, then each new task in the order it is accepted).
- A bugfix task's sites are those of its reference (fix) patch, applied to its buggy tree.
- Different repositories share no files, so their `S_site` is 0 by construction; this is stated beside every
  cross-repository figure and is not evidence of behavioural difference.
- Non-Python sources: functions are found with the language's own compiler API; if that is unavailable, whole files
  are the sites (stricter).

## T1. Bugfix tasks (Stage 2)

Candidate spec: an IR spec of behaviour that exists at click 8.5.1, checked mechanically: every test generated from
the spec passes at the pin. A spec with a failing test is skipped.

A bug is **accepted** only if all hold:
1. it comes from one mutation of one rule of the spec, and the interpreter can tell the mutant from the original;
2. on the buggy tree every test generated from the mutant spec passes;
3. on the buggy tree at least one test generated from the original spec fails.

A bugfix **task is ACCEPTED** only if all hold: the history-scrub check passes; the instruction's leak check passes;
Harbor gives nop reward 0, oracle 1, every wrong solution 0, and an identical oracle repeat; and M3 holds.
Wrong solutions per task: other mutants of the same spec (partial fixes), a lookup cheat that special-cases the public
case, and a patch that deletes the check. Each must score 0. At least the lookup cheat and one other kind are required.

**Target T1:** at least **4** bugfix tasks ACCEPTED and counted, across at least **3** behaviour families (M1).

Tier: **deterministic** if bindings or code search made the bug, **hybrid** if a model wrote it.
Lean: the original spec and the mutant are certified; a certificate result (certified / partial / not covered) is
reported per task and is not a condition of ACCEPTED.

## T2. zod (Stage 3)

**Target T2a:** at least **2** zod tasks ACCEPTED through the full Harbor matrix (nop 0, oracle 1, every wrong
solution 0, oracle repeat identical).
**Target T2b:** at least **1** of them shares one IR spec file (same SHA-256) and one Lean certificate (identical
certificate file hashes) with a click task.

A zod task that shares its spec with a counted click task has the same rules. It is flagged, and counted totals are
reported both with and without it.

## T3. Stretch (Stage 4)

No targets. Results only.

## T4. Integrity

- The 23 existing packages stay byte-identical (tree hash of every file except `repoforge-build.json`).
- The full offline suite passes (twice in Stage 5).
- At most **1,500** model calls, local Ollama only, each logged to `evidence/model-calls.jsonl`.
- The model never decides correctness.

## Variation reporting (G1)

Before picture: the 18 counted tasks at the base. After picture: the base set plus tasks this run ACCEPTED.
Reported: counted tasks by task type × family × repository, and M2's minimum and median.
