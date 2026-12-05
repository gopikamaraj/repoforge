# Round 2 decisions

- AG2-D1: `qwen3-coder:30b` is dropped (0 of 12 counted runs in round 1). Models: `gemma4:31b` and `devstral-small-2:24b`, no fallback.
- AG2-D2: `scripts/agents/queue.py` hardcodes round 1's six tasks. `scripts/agents/round2.py` executes its definitions unchanged (run, harvest, redaction, commit) with the round-2 task list, and copies each package to a temporary folder first. `queue.py`, `run_one_lib.py` and the config are not modified.
- AG2-D3: the endpoint is loaded as round 1 did: `queue.py` passes the `.env` path to RepoForge's configuration loader and uses the second Ollama URL. Round 1's decisions record no `REPOFORGE_ENV_FILE` variable, so none is set. No `.env` was opened by hand.
- AG2-D4: instance packages come from `repoforge-release/examples/instances/` (v1.7.2 is tagged), read only.
- AG2-D5: Docker Desktop was not running at the start (02:02 IST). It was started with `docker desktop start`. No container was running.
- AG2-D6: stage 1 order is instance and parent runs mixed, interleaved by model, so parents and instances share the same hours.
- AG2-D7 (4 Dec 10:04 IST): the owner said "continue" after the 09:00 hard stop and gave no later time, so no further run was started; Stage 4 only.
- AG2-D8 (4 Dec ~10:50 IST, owner instruction): round 2 reopened (DONE deleted), hard stop Sat 5 Dec 08:00 IST, the finished instance run is kept, stage 1 then stage 2, stage 3 skipped.
- AG2-D9: the owner asked for foreground jobs, one at a time. A foreground tool call ends after 10 minutes and a run can last longer, so each single run (`round2.py next`) is its own hidden process, not a Claude Code background job; the session blocks in the foreground until it exits before starting another. PROGRESS.md is written and committed by the driver after every run.
