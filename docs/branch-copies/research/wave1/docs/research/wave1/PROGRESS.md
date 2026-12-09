# Wave 1 progress log

Worktree `../repoforge-research-w1`, branch `research/wave1`, base `4bfae6c` (Phase 3 final). If context is lost: re-read this file and `git log`, and never redo completed work. Agent runs are idempotent: `w1_agent.py` skips a (purpose, package, agent, attempt) that already has a line in `evidence/agent-runs.jsonl`. T1 Docker runs are idempotent too (`evidence/04/<task>/results*.json`).

## Long-running processes this session started
- **Model forwarder:** `.venv/Scripts/python.exe scripts/research/w1_proxy.py` (restarted 05:46Z with the W1-D15 fix), on 127.0.0.1:18431, log `workspace/w1-proxy.log`. Restart it if it is down (`curl http://127.0.0.1:18431/health`). Its only state is `workspace/w1-proxy-run.json`.
- **D1 block A1 (06:00–08:47Z): done.** 6 valid runs, 10 void (Docker outage, then gemma4:26b HTTP 503 at the gateway; W1-D17).
- **Chain started about 08:55Z:** first `w1_validate.py docs/research/wave1/evidence/04-v2-validate tasks/research-ir/click-option-example-v2` (log `workspace/w1-v2-validate.log`), then `bash scripts/research/w1_d1_plan.sh` (log `workspace/w1-d1-plan.log`). The plan is 22 runs: A2 attempt 1 × 8, then A1 attempt 1 × 2, then attempt 2 × 6 tasks for A1 and for A2. A run whose preflight fails (model or Docker down) is skipped, not counted, and picked up by re-running the script.

## Stage status
| stage | status | notes |
|---|---|---|
| 0 setup | done | suite 607/2/1; 8/8 ACCEPTED (`00-setup.txt`, `00-validate/`) |
| 1 runner | done | terminus-2 through the forwarder; 2 smoke runs (`01-runner.md`) |
| 2 coverage | done | 33/33 rules stated; help-marker finding (`02-rule-coverage.md`) |
| 3 D1 | plan running (W1-D17) | A1: 6 valid runs; A2 answered the 08:46Z probe; then `w1_d1.py` and write `03-d1.md` |
| 4 T1 | done except v2's Harbor validation | 24/25; option-example-v2 6/6 (`04-t1.md`) |
| 5 T2 | builder ready (`w1_t2.py`) | mutant choice after D1 |
| 6 O1 | done | 0 violations; 3/24 sensitivity (`06-metamorphic.md`) |
| 7 wrap-up | not started | |

## Next actions, in order
1. When the chain ends: read `w1-v2-validate.log` and update `04-t1.md`. Read `w1-d1-plan.log`. If any run says "not run now", re-run `bash scripts/research/w1_d1_plan.sh`, once the model answers again.
2. `w1_d1.py`, write `03-d1.md`. T2: choose mutants, `w1_t2.py build`, 16 runs (`w1_agent.py <pkg> A1|A2 1 t2`), `w1_t2.py classify`, write `05-t2.md`.
3. Stage 7.
