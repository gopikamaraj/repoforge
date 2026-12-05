# Phase 0: decisions taken without the owner

Each entry: what was decided, why, and the conservative alternative that was rejected (if any).

## D1. Separate virtualenv in the research worktree
`uv venv .venv` in `repoforge-research/` with `pip install -e .[dev]` plus `hypothesis`, `libcst`, `pyyaml`, `pytest-cov`, `coverage`.
**Why:** the main worktree's environment must not be touched, and an editable install from the main worktree would make this worktree's tests import the main worktree's `src/`. `.venv/` is already git-ignored. New dev dependencies are **not** added to `pyproject.toml` (shared file); they are listed here and in `PHASE0_RESULTS.md`.

## D2. Commands run through `uv run --no-sync`
The sandbox in this session prompts for direct `.venv/Scripts/python.exe` calls, so every Python command uses `uv run --no-sync python ...`, which resolves to the same `.venv`.

## D3. Full click clone for research lives in `workspace/click-full` (git-ignored)
A fresh `git clone https://github.com/pallets/click` (full history, 3416 commits on main at clone time). It is separate from the hackathon clone in the main worktree, which is never read or written.

## D4. Rule tags use a local `rule(op_id, kind, case_id)` decorator, not `@pytest.mark.rule`
click's `pyproject.toml` at the pin sets `filterwarnings = ["error"]` and registers only the `stress` marker. An unregistered `@pytest.mark.rule` raises `PytestUnknownMarkWarning`, which `error` turns into a collection failure, and the verifier must use click's pristine config (ADR-022). The generated tests therefore carry the tag with the same plain decorator RepoForge's Step 3 harness already uses (`generation/roles.py: HARNESS`), extended to three arguments. The tag is still machine-readable (AST) and attached to the function object.

## D5. The differential test is a seeded, pre-computed table, not live Hypothesis
click's locked `tests` dependency group is just `pytest`: Hypothesis is not installed in the verifier image, and the verifier must not gain dependencies. The "Hypothesis differential test" is therefore rendered as follows: at generation time a `random.Random(seed)` draws a capped number of invocations (argv, env, defaults) from the feature's alphabet, the **interpreter** computes the expected outcome for each, and the test file contains the table and one parametrised test that runs click on each row and compares outcomes. Live Hypothesis (with a fixed seed and a capped number of examples) is used for the interpreter's own property tests (Stage 2), which run in this repository's venv.

## D6. One shared-module change: optional `extensions` table in the contract schema
`src/repoforge/contracts/models.py`: `FeatureContract.extensions: dict[str, Any] = {}`.
**Why:** Stage 6 asks for "a contract in the existing schema, with the IR attached as an extension field". The schema forbids unknown keys, so there is no way to attach the IR without a schema change. This is the smallest possible one: an optional, namespaced, uninterpreted table. Default empty, so every existing contract loads and hashes exactly as before. It is hashed as part of `contract.toml`, so `task validate`'s contract-hash check covers it. Research contracts use `[extensions.repoforge_ir]`, holding `path`, `sha256` and `provenance` for `spec.ir.yaml`. The spec file sits next to `contract.toml`.
**Rejected alternative:** a comment in `contract.toml`. It is not machine-readable, so it does not satisfy "extension field".

## D7. No "anchor-overlap rule" exists in docs/variation.md; the closest measure is used
`docs/variation.md` defines **functions touched** and their pairwise Jaccard overlap, but no threshold. Phase 0 uses this rule: a new task duplicates an existing one if it adds a public name the other adds, **or** if its functions-touched Jaccard with any existing contract is ≥ 0.5. Both are measured with `repoforge variation report` over `contracts/click` plus the research contracts. The conservative threshold (0.5) is stated here because the doc gives none.

## D8. Research contracts live in `contracts/research-ir/`, packages in `tasks/research-ir/`
These are kept apart from `contracts/click/` and `tasks/factory/`, so the hackathon factory runs (`factory run --contracts contracts/click`) never pick them up.

## D9. Package images keep the factory's tag prefix
`repoforge task build` and `task validate` are used unchanged, as Stage 6 requires. Their images are therefore tagged `repoforge-build/click-<id>-…`, and their Harbor containers are named by Harbor (`click-<id>…`), not with a `research-` prefix. Changing the builder to rename them would touch shared code for no functional gain. Every container this session started directly is named `research-<uuid>`, and the research image is `research-click-env:8.5.1`. The package names (`click-together-with`, `click-max-uses`, `click-key-value`, `click-all-or-none`) do not collide with any hackathon package.

## D10. A second small shared-module change: `repoforge repo inventory` in cli.py
Stage 8 asks for a `repoforge repo inventory` command. The logic lives in the new `src/repoforge/synth/inventory.py`. `cli.py` gains only a thin command (about 20 lines) that calls it. No existing command changes.

## D11. Shape 1 replaced: together-with → all-or-none (anchor-overlap rule D7)
`together-with`'s functions-touched Jaccard with Step 2's `conflicts-with` is **0.50**. Both bind to `Command.parse_args`, `Option.__init__` and `Option.to_info_dict`, which meets the duplicate threshold fixed in D7 *before* the measurement. The threshold was not moved after the result was seen. As the run prompt directs, shape 1 got a replacement (1 of the 2 allowed): `all-or-none`, which declares groups on the command (`click.Command(all_or_none=...)`). That needed a command-level API binding (`command_api_unit`, `GROUPS_METHOD`) and an optional `command.api_args` field in the IR. `together-with` was already being validated when the overlap was measured. Its result is still reported, but it does not count toward the 3-task target.
