# Local-model smoke test of v1.7.2-submission (4 Dec 2026)

**Result.** Every model-calling path tried runs with `gemma4:31b` up to the point where Docker would be needed. Two documented commands do not behave as described: specgen on click never asks the model (and crashes first on a fresh clone), and `factory generate --replay-from` as in the README calls the model. 26 real model calls, about 6 minutes in calls, one at a time.

**Premise and shared GPU.** `gemma4:31b` was listed but not shown as loaded on either server, so the owner was asked and chose to load it. All live calls used the second server (the agent-evaluation one), `num_ctx` 32768 (release default 65536). `/api/ps` did not show it loaded even after a successful call, so that list may not be reliable for this endpoint. **The live local flow unloaded `gemma4:31b` from that server when it finished** (the release does this on purpose, `unload.json`); if another session was using it, its next call reloaded it (about 6 s load here).

## Setup
- Temporary clone of tag `v1.7.2-submission` (6d6133d5) outside all worktrees; `python -m venv` + `pip install -e ".[dev]"` as in the README (76 s, Python 3.12.7). No Docker: `DOCKER_HOST` points at a closed port.
- The release does not read `REPOFORGE_ENV_FILE`. It takes `--env-file`, `REPOFORGE_WORLD_ENV_FILE`, or (specgen, ladder script) `../repo-forge/.env`, ignoring `--env-file`.
- A small harness counts model calls, refuses any model but `gemma4:31b`, and turns off specgen's 30-minute wait for Docker.
- Code default `gemma4:26b` (not used): `world/llm.py:103`, `synth/model.py:143`, `stepper/session.py:654,684,686`. README prerequisites also name it.

## Endpoint unreachable
"empty" = empty env file; "dead" = a URL on a closed local port.

| command | empty env file | dead URL |
|---|---|---|
| `config check` | clear: `configured : no (missing: ...)`, exit 1 | clear: `reachable : NO - unreachable`, exit 1 |
| `config smoke` | clear: `ollama is not configured` | clear: `unreachable ... actively refused`, 9 s |
| `factory generate` (direct) | clear: `ollama is not configured` | report says unreachable, verdict REJECTED, 12 s |
| `factory generate --flow local` | clear: `ollama is not configured` | **misleading**: 405 s of retries, then `REJECTED: no idea passed the filters` |
| `factory generate --repo click --ranker model` | not run to the end (killed at 420 s, still filtering) | same |
| ladder reference, model ranker | traceback ending `ModelUnavailable: ollama is not configured` | **silent**: exit 0, `accepted`, 6 of 6 answers invalid, no message, 54 s |
| `world gaps --mode live` (cached answer removed) | traceback ending `ModelUnavailable` | **silent and harmful**: exit 0, `scenarios: 0`, and the failures are stored as answers |

## Paths that need no model (empty env file)

| path | result | time |
|---|---|---|
| `world inventory --mode replay` | works; tracked files unchanged | 1 s |
| `world fit --mode replay` (click) | works; byte-identical | 8 s |
| `world gaps --mode replay` (zod) | works; byte-identical | 1 s |
| `world gaps --mode replay` (click, `--adapter click --full-clone ... --src src/click`) | works; one count differs from the committed file (`other` 9 → 2); likely the contract set changed since | 3 s |
| ladder reference, heuristic ranker (`count-cap`) | works; **byte-identical to the committed patch** | 23 s |
| ladder reference, replay of the committed Phase 5 model log | fails with `LogMiss`; already documented in `docs/release/DRIFT.md` | 18 s |
| `specgen replay` (`specs/click/specgen/strip-value.ir.yaml`) | works; identical | 3 s |
| specgen choose step, heuristic (own driver) | works; replay from its log byte-identical | 23 s |
| `factory generate --repo click --ranker heuristic` | exit 0 but **0 attempts**: all 259 filtered shapes rejected (95 duplicate, 120 interaction, 44 reachability), only after the fix-around below | 487 s |
| same with `--from-world world/gaps/click.json` | exit 0, 0 attempts (0 mapped shapes) | 1 s |
| `promote status`, `lean summary`, `instance new --spec-only`, `sessions list` | work | 1–7 s |

## Live runs with gemma4:31b

| command (smallest input) | works? | calls | time | result | replay with the model off |
|---|---|---|---|---|---|
| `config smoke --backend ollama` | yes | 1 | 9 s | valid, correct JSON | no replay for this command |
| specgen choose step, model ranker, one spec (own driver, see 8) | yes | 11 | 76 s (25 s filtering) | 11 questions, 0 invalid | **byte-identical** spec from the decision log |
| ladder **advisor**, `count-cap` (hybrid) | yes | 3 | 92 s | bundle rung; patch **byte-identical to the committed reference** | `--advisor log:` **byte-identical** |
| ladder **writer**, `count-cap` | yes | 1 | 31 s | accepted by its tests; 1,628 bytes, differs from the committed 1,155 (committed came from the bundle rung) | no replay entry point in the ladder script |
| `factory generate` (direct), 1 attempt | yes, to the Docker step | 2 | 68 s | spec passed; tests drafted; `FactoryInfrastructureError: docker command failed` (expected, no Docker) | with `--drafter replay`: 9 of 9 artefacts identical; `attempt.json` differs in timings and call records |
| `factory generate --flow local`, 1 idea, `--tuning all` | yes | 6 | 228 s | REJECTED at C3: `R1 pattern: the pattern uses undeclared slots ['i']` (the flow's own check) | with `--drafter replay`: same verdict and reason; 17 of 20 files identical; `attempt.json`, `steps.jsonl` differ in run metadata, `unload.json` differs |
| `world gaps --mode live`, 1 scenario | yes | 2 | 29 s | 1 scenario (first answer rejected, second accepted) | `--mode replay`: **gaps file byte-identical**, log unchanged |

**Not run:** `gemma4:26b` (excluded by the task); the UI step debugger's live calls (interactive); research scripts that call a model (`promote_draft_op.py`, `sg_*`, `p3_*` to `p5_*` batches, `step3c_d_side_test.py`); the other world stages (`inventory`, `extract`, `fit` live: same client as `gaps`); ladder mutants and `task build` (Docker).

## Broken or surprising, with minimal fixes (not applied)

1. **Specgen crashes on a fresh clone** (any ranker): `git apply patch.diff` fails because `specgen/filters.py` `existing_sites` measures the four `contracts/zod/*` against the click checkout. Fix: keep only contracts whose adapter is the pinned one. (To continue, the site cache was written in the temp clone from the 41 click contracts.)
2. **Failed world calls are cached as answers** (`world/llm.py`, `ask`): on `text is None` an empty string goes into the decision log, and the next run makes no call. Fix: do not `decisions.put` a failed call; raise.
3. **Ladder is silent when the model is unreachable** (`advisor/rankers.py`): errors count as invalid answers. Fix: stop, or at least print the error and mark the record, on an infrastructure error.
4. **Local flow hides the cause**: report the infrastructure error as the reason and stop after the first call whose retries all fail.
5. **Stale model lock** (`synth/model.py` `_Lock`): after a killed run, the next one waits up to 3600 s with no output. Fix: print what it waits for, and take over a lock whose PID is gone.
6. **README on Windows** (the `click-pin` step): `git -c core.autocrlf=false clone` does not keep the setting. With a system `autocrlf=true`, the ladder's worktree is CRLF and the rebuilt reference is 2.9 MB over 171 files instead of 1,155 bytes. Fix: `git clone -c core.autocrlf=false ...`.
7. **The ladder script with a model ranker appends to a committed file** (`docs/research/phase4/evidence/04/model-calls.jsonl`); `world --mode live` likewise. Set `ADVISOR_CALLS_LOG` or default to a git-ignored path.
8. **Specgen on click finds nothing at this release**, so the documented `--ranker model` command never asks the model. Fix: say so in the README, or exit with that message.
9. **`factory generate --replay-from` calls the model** unless `--drafter replay` is also given (README "Full commands" omits it). With a dead URL it made 2 calls; with an empty env file it fails `ollama is not configured`. The local flow behaves the same way. Fix: `--replay-from` selects the replay backend itself.
10. **The local flow unloads its model from a shared server** at the end. Not a fault, but say so in the README or add `--keep-loaded`.
11. **`REPOFORGE_ENV_FILE` is not read by the release**, and specgen and the ladder script read `../repo-forge/.env` whatever `--env-file` says. Fix: pass `--env-file` through, or honour one variable everywhere.

Suggested order: 9, 2, 1, 3, 6, then the rest.
