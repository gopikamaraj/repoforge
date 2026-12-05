# Lean verification: decisions (LN-D1 …)

Branch `research/lean`, worktree `repoforge-lean`. Each entry says what was decided and why. **(Python)** marks the entries where the IR documents (`docs/research/phase0/ir.md`, `docs/research/phase1/catalogue-changes.md`) left the point open and `src/repoforge/ir/interpreter.py` (or `help.py`, `eras.py`) was read to decide it.

## Toolchain and proof rules

- **LN-D0. Lean 4.36.0, core only.**
  - Installed with elan (`elan-init.ps1`, stable resolved to `leanprover/lean4:v4.36.0`, commit 611c117) after the owner approved. The version is pinned in `lean/lean-toolchain`.
  - No Mathlib and no Batteries: every proof uses core tactics (`decide`, `simp`, `omega`, `split`, `cases`, `induction`).
  - On Windows, elan's last step (renaming the unpacked toolchain folder) failed with "Access is denied", most likely antivirus scanning the new files. The rename was retried by hand and succeeded.
- **LN-D19. Certificates use `decide +kernel`.** The kernel alone evaluates `eval spec input` and decides the equality: the elaborator does not pre-reduce, and nothing compiled is trusted, unlike `native_decide`. Each task module sets `maxRecDepth 100000` and `maxHeartbeats 0`. Heartbeats bound elaboration, not kernel checking, and the slowest module checks in 16 s.
- **LN-D20. Proof hygiene is enforced, not assumed.**
  - `repoforge lean check` prints `#print axioms` for every certificate. A certificate counts as checked only if it compiled and its axioms are within {`propext`, `Quot.sound`, `Classical.choice`}.
  - `scan_banned` searches every Lean source for `sorry`, `admit`, `native_decide`, `axiom` and `partial def`.
  - A unit test runs both checks.

## The semantics

- **LN-D1. Text is a list of code points (`List Nat`), not `String`.**
  - Every kernel comparison is then a comparison of numerals, which the kernel decides with its built-in arithmetic.
  - No proof depends on how Lean 4.36 represents `String` internally.
  - `t!"abc"` writes such a list.
- **LN-D2. Errors are template id plus structured arguments.**
  - An error is the index of its `format_error` op plus, per placeholder, a structured argument: a parameter index for option strings, a number, a raw value for `repr`, a list of choices.
  - The generator turns the Python interpreter's rendered field texts back into this form. It then checks that rendering them reproduces the Python message exactly, so the inversion is itself checked.
- **LN-D3. The pin era is built in (Python: `eras.PIN`).**
  - All 16 specs describe click 8.5.1, so the era rules a spec does not state take the pin's baseline:
    - `unset_flag_value` is true;
    - the default-true sentinel applies to non-boolean flags;
    - a flag's envvar is read as a boolean word;
    - `none_is_unset` is false;
    - a non-boolean flag converts its values by its `flag_value`'s type.
  - `activate` may override only the env rule. A spec that sets any other era field is rejected as unmodelled.
- **LN-D4. Totality.** Every definition uses structural recursion or fuel equal to a list's length, where each step consumes an element: the tokenizer, the topological order and `split`. There is no `partial def`. The fuel is enough by construction, since one round per token or op suffices; no separate fuel proof was written.
- **LN-D5. Topological order: ties go to the earliest op (Python: `validation.topo_order`).** ir.md says only "topological order". Lean picks, at each round, the first op (by position) whose inputs are all ordered. That gives the same order as Python's Kahn algorithm with a position-sorted ready list.
- **LN-D6. Key patterns of `key_value` are character classes.** A pattern is `[first][rest]*`, each class a list of code-point ranges. That covers the default `[A-Za-z_][A-Za-z0-9_]*` and its mutant `[A-Za-z0-9_]+`; any other regex is unmodelled.
- **LN-D7. Case and character classes are ASCII.** `lower`, `upper` and `isalnum` are ASCII-only, whereas Python's are Unicode; whitespace follows Python's `str.isspace` code points. Every committed input is ASCII.
- **LN-D8. `repr` and `str` are exact for printable ASCII (Python).** `repr` picks the quote the way CPython does. `str` of a key=value pair is not modelled, and no template renders one.
- **LN-D9. Option strings resolve to the first parameter declaring them (Python).** A valid spec's option strings are unique, so this is the same as Python's dictionary lookup.
- **LN-D10. `--help` and eager exits are outside the model.** Lean returns `unsupported` for them. No committed invocation test uses them.
- **LN-D11. Without a precedence op, only the sources the parameter reads count (Python).** The order is cli > env > config > default, restricted to those sources; ir.md states only the full order.
- **LN-D12. An integer test in a `declare_check` also holds for the bool of the same value (Python).** This is because Python compares with `==`. A bool test requires a bool.
- **LN-D13. Help text of one line: `inspect.cleandoc` strips leading whitespace.** Multi-line help texts would need the full `cleandoc`. No task has one.
- **LN-D14. List-valued new-API arguments are left out of the Lean spec.** An example is `conflicts_with: ["yaml"]`. Only help items read new-API arguments, so a help certificate that needed one would fail rather than pass.
- **LN-D15. `merge` is defined but `eval` does not use it.** No accepted task uses `merge`. It is defined from catalogue-changes.md row 4 so that law 5 is proved on a definition, not stated about nothing.
- **LN-D16. Regex checks of the shapes `[A]+`, `[A]` and `[A][B]*` only.** These cover value-pattern's `[a-z]+`; any other regex is unmodelled.
- Further points the Python interpreter was read for, beyond the entries above:
  - which sources a flag's envvar activates and how a non-boolean flag reads it;
  - the builtin int/bool conversion and the flag-type conversion (`str(False)` is `"False"`);
  - how `accumulate` counts uses (a count option's value, otherwise the number of items, `len(str)` for text);
  - the order of the `length` checks (min before max);
  - the fields each failing op offers;
  - variadic arguments (the pin's `variadic_env` rule "when-empty");
  - a missing required argument being outside the model.

## What is certified, and from what

- **LN-D17. Partial certification of tasks with extension ops.** `count_value` and `callable_default` are out of scope. Such a task is certified on its spec without them, and only for the tests where the Python interpreter gives the same outcome with and without them; every other test is listed uncertified with that reason. Their wrong patches are not certified. Their cross-check compares both interpreters on the spec without extensions.
- **LN-D18. Cases come from the committed test modules, not from the deriver.**
  - The certificates must cover the tests a package ships.
  - The deriver changed after option-example was built: none of the 25 invocation cases in its committed test module appears among the 31 the current deriver produces.
  - The generator therefore reads each committed test module with `ast`: every invocation test, guard, differential row, declaration test and help-record test.
  - It recomputes each expected outcome with the Python interpreter and checks that it renders to exactly what the test asserts: 0 disagreements on the 15 modelled tasks.
- **LN-D22. Evidence for which tests a wrong patch failed.**
  - Harbor's per-test results exist only for max-uses: the UI live run of 29 Nov, `ui/revamp:docs/ui/evidence/live-max-uses-log.json`. Its test module differs from the committed one only in harness helpers, not in cases.
  - For every other task the evidence is the pipeline's Docker run of the patched repository: the `pipeline.json` that wrote the contract, matched by contract directory, wrong-patch list and an identical test module. The report labels each source.
- **LN-D23. How independent the second interpreter is.**
  - The Lean semantics were written from the IR documents. Many details were then decided by reading the Python interpreter (the (Python) entries and the list above), so the two are not fully independent.
  - The cross-check found 0 disagreements, which is consistent with that: shared reading can hide a shared mistake.
  - What it does show is that a separately written, total, kernel-checked program computes the same answers for every committed test and for more than 1,000 random inputs per task.
- **LN-D24. Phase 5 tasks were copied, not linked.**
  - variadic-min, count-cap and value-pattern were read with `git show research/phase5@6944c5d`: contract, spec, tests and the ladder `pipeline.json`.
  - They were copied into `lean/phase5/<task>/` with a `source.json` recording the commit. The `repoforge-debug` worktree was not touched.
- **LN-D26. A wider random generator for the cross-check.**
  - The deriver's seeded generator draws from small sample pools, and for five tasks it finds fewer than 1,000 distinct inputs (16 to 662).
  - A second seeded generator (seed 20261202) draws arbitrary short texts, boolean words, `--x=v` forms and default-map values of every kind. It gives 1,000 more per task.

## Pipeline integration

- **LN-D21. The `certify` step sits between `instruction` and `contract`.**
  - That is after tests and mutants and before build. It certifies the test module and every killed spec mutant, using this run's Docker results as the kill evidence.
  - Its record goes into `pipeline.json` (`lean`): that is the task's provenance pointer. Nothing is written to `contract.toml`, whose hash the build records.
  - A failing certificate fails the step and names it, and the flow goes on: the certificates are evidence, not part of the package.
  - The step is skipped when Lean is missing or `REPOFORGE_LEAN=off`, or when the spec is outside the model.
- **LN-D25. Trace capture decodes git output as UTF-8.** `stepper.capture._git` decoded with the Windows code page and crashed once git output contained the Lean files' non-ASCII characters. This changes trace capture only, not factory behaviour.
