# Merge notes: `integrate/debugger`

Branch `integrate/debugger` (worktree `../repoforge-debug`) was created from `main`. It holds both pipelines and the trace tool, so the step debugger can wrap both flows. Nothing was pushed. No other branch was changed, merged into, rebased or deleted.

## Starting points (recorded before the first merge)

| Branch | SHA | What it holds |
|---|---|---|
| `main` | `d7de7c2` | Step 1 (merge of PR #1, `step1-harbor-click`) |
| `research/phase3` | `4bfae6c` | Step 2 + Step 3 direct flow (to run 4) + research Phases 0–3 (spec-compiled flow) |
| `step3c-localflow-tuning` | `bd64bf2` | Step 2 + Step 3 + Step 3b local flow + Step 3c tuning (LLM-first local flow) |
| `tools/trace-ui` | `2a67458` | `research/phase3` + the trace library, importers and `repoforge ui` |

Worktrees at the start were `repo-forge` (step3b-local-flow 3edc535), `repoforge-localflow` (step3c bd64bf2), `repoforge-overnight`, `repoforge-research`, `repoforge-research-p1`, `repoforge-research-p2` (research/phase3), `repoforge-research-w1` (research/wave1; Wave 1 running) and `repoforge-trace` (tools/trace-ui). None of them was written to.

## Deviation: a third merge, `step3c-localflow-tuning`

The prompt asked for two merges: `research/phase3`, then `tools/trace-ui`. But `main` is still Step 1. The LLM-first local flow (Step 3b/3c) is on `step3c-localflow-tuning` only, and that branch is in neither of the two named branches. The two "known shared-module edits" the prompt lists (`extensions` in `contracts/models.py`, `repo inventory` in `cli.py`) are exactly where `research/phase3` and `step3c-localflow-tuning` meet.

So `step3c-localflow-tuning` (which contains `step3b-local-flow`) was merged as well, between the two. All three merges used `--no-ff` into the approved branch only.

| # | Merge | Commit | Conflicts | Suite after the merge (`-m "not docker and not network"`) |
|---|---|---|---|---|
| 1 | `research/phase3` | `0d725a9` | none | 582 passed, 1 skipped, 27 deselected (167.7 s) |
| 2 | `step3c-localflow-tuning` | `2e8bbf7` | `contracts/models.py`, `ARCHITECTURE_DECISIONS.md` | 632 passed, 1 skipped, 27 deselected (125.5 s) |
| 3 | `tools/trace-ui` | `0de5124` | `pyproject.toml` | 652 passed, 1 skipped, 27 deselected (403.1 s; Wave 1 was loading the machine) |

The one skip is `tests/security/test_no_secrets.py:69` ("no local .env"). The new worktree has no `.env`, and none was copied.

## Conflicts and resolutions

### 1. `src/repoforge/contracts/models.py`: the `extensions` field (merge 2)

| Side | Definition | Who writes it |
|---|---|---|
| `research/phase3` | `extensions: dict[str, Any] = {}`: an open table the factory does not interpret | `scripts/research/pipeline.py` writes `[extensions.repoforge_ir]` (path, sha256, provenances, determinism ratio, llm fields) into all 13 `contracts/research-ir/*/contract.toml` |
| `step3c-localflow-tuning` | `extensions: Extensions \| None = None`, where `Extensions(_Strict)` has one typed key `local_flow` (format + data file). Its data file is added to `referenced_paths()` (and so is hashed) | `drafting/local_flow/spec.py` writes `[extensions.local_flow]` |

Neither side alone keeps the other flow working:

- **Taking 3c's side** breaks every research contract. `_Strict` forbids extra keys, so `repoforge_ir` fails to load.
- **Taking phase3's side** drops the local-flow typing and the `referenced_paths()` entry, so `local_flow.json` would no longer be checked or hashed.

**Resolution.** `Extensions` keeps the typed `local_flow` key and allows extra keys:

```python
class Extensions(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)
    local_flow: LocalFlowExtension | None = None
...
    extensions: Extensions | None = None
```

- `local_flow` is still validated, and its file is still a referenced path.
- Any other namespace (`repoforge_ir`) is kept as given and not interpreted. Nothing in either branch reads it from the model (checked with `git grep`); only `contract.toml`'s bytes are hashed.
- A contract without the table has `extensions is None`, as 3c's test expects.

**Behaviour check.** All 18 contracts in the tree load with the merged model:

- the 5 in `contracts/click/*` have `extensions=None`;
- the 13 in `contracts/research-ir/*` have `local_flow=None`, with `repoforge_ir` kept as an extra;
- the 4 in `contracts/click/generated/*` were checked by the suite (`test_contract_with_the_local_flow_extension_loads_and_hashes_its_data`) and by the Stage 0 build below.

Contracts are never serialised from the model (`git grep model_dump` shows no contract dumps), so `None` versus `{}` cannot reach any output. Neither flow's behaviour changes. `docs/contract-format.md` gained one line saying other namespaces pass through.

### 2. `ARCHITECTURE_DECISIONS.md` (merge 2)

Both sides appended sections at the same place: phase3 added ADR-R1 with its Phase 1–3 addenda, and 3c added ADR-028 and ADR-029. **Resolution:** keep all three, in the order ADR-028, ADR-029, ADR-R1. The hackathon numbering stays in order, and ADR-R1 says it is numbered apart on purpose. No text was changed.

### 3. `pyproject.toml` package data (merge 3)

3c added `"repoforge" = ["prompts/local/*.md"]` (the local flow's prompts) and trace-ui added `"repoforge.ui" = ["static/*"]` on the same line. **Resolution:** keep both lines.

## Shared modules that merged without a conflict (reviewed by hand)

| File | Both sides changed it | Review |
|---|---|---|
| `src/repoforge/cli.py` (merge 2) | phase3 added `repo inventory`; 3c added `config unload`, the `--flow local / --tuning / --reference-best-of / --idea-candidates / --progress` options and the local-flow branch of `factory generate`, and per-step tables in `factory roles` | Separate commands and separate option blocks; the merged file has every one. `repo inventory` is unchanged, and the direct flow is unchanged when `--flow` is left at `direct`. |
| `src/repoforge/drafting/chain.py` (merge 3) | 3c added `tries_per_backend`, `load_s`/`server`/`model`/`think_capped` in call summaries and the schema error text; trace-ui added the `REPOFORGE_TRACE` hook in `_write` | Disjoint hunks. The hook runs after the record is written and only when `REPOFORGE_TRACE=1`. |
| `IMPLEMENTATION_STATUS.md` (merge 2) | phase3 added the research-track table; 3c added Step 3/3b/3c rows | Both kept; disjoint hunks. |
| `src/repoforge/cli.py` (merge 3) | trace-ui added `trace import/index/findings` and `ui` | Disjoint additions. |

## Stage 0 build check (both flows, after merge 3)

See the "Stage 0 builds" section at the end of this file. It is filled in from the run, not from memory.

## Stage 0 builds

Run at merge 3 (`0de5124`). `repoforge task build <contract> --out <scratch> --clone workspace/click-full`, one per flow, each from its committed contract. The built package was then compared file by file with the package committed in the tree (hashes taken with CRLF normalised to LF, since the checkout uses autocrlf).

| Flow | Contract | Build | Package vs committed |
|---|---|---|---|
| spec-compiled (Phase 0) | `contracts/research-ir/max-uses` | exit 0, 87 s | 15/15 files; 14 identical, `repoforge-build.json` differs |
| local flow (Step 3b, has `[extensions.local_flow]`) | `contracts/click/generated/format-help-list` | exit 0, 69 s | 15/15 files; 14 identical, `repoforge-build.json` differs |

Inside `repoforge-build.json`, only these fields differ, and every one is per-build by nature:

- `build_id`, `built_at` and `contract_dir`;
- `calibration.env_image_id`, `calibration.verifier_image_id` and `calibration.image_build_seconds`;
- `calibration.runs.{baseline,reference}.seconds` and `calibration.runs.{baseline,reference}.logs`.

The calibration outcomes (pass/fail per run) are identical.

**Not done after merges 1 and 2 separately.** The local flow only exists in the tree from merge 2, so the per-flow builds were run once, after merge 3. The suite was run after every merge (table above).

The full spec → contract pipeline (`scripts/research/pipeline.py`) was not run at Stage 0. It runs for all 11 accepted tasks in Stage 5, on the pre-refactor code at `0de5124` and on the refactored code.
