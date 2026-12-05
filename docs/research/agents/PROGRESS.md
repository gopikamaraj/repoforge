# Progress
- Stage 0-2 done. Calibration: oracle 1.0, nop 0.0 on max-uses (wrong-solution calibration not yet run).
- Round 1 (queue.py) was killed at 09:42 IST by Claude Code (low system memory) before any run finished. No round 1 results yet. Leftover Harbor container click-max-uses__hndsdjh__env-main-1 (started by me) may need removal.
- Resume: say "Resume Agent Eval". Then: remove the leftover container, check RAM >= 3 GB, run
  python scripts/agents/queue.py <raw_runs_dir> qwen2.5-coder:32b,qwen3.8:27b,gpt-oss:20b 1
  (finished runs are skipped; raw_runs_dir is any folder outside the repo; raw runs are not needed for resume.)
- Deadline 3 Dec 18:00 IST; Stage 5 needs 45 min.
- Resumed 3 Dec 10:40 IST: started Docker Desktop (it was not running), removed the leftover container, endpoint re-checked (answers; model digests unchanged).
- Round 1 restarted (queue.py, models qwen2.5-coder:32b,qwen3.8:27b,gpt-oss:20b, attempt 1). Raw runs: %LOCALAPPDATA%\Temp\rfag. Each finished run is committed as "agents: run <id>".
- 11:36 IST (AG-D11): old queue stopped; round 1 restarted with: python scripts/agents/queue.py <raw_runs_dir> qwen3-coder:30b,devstral-small-2:24b 1 (12 runs; supersedes the model list above).
- 13:25 IST (AG-D15): round 1 restarted in native mode, all 12 runs; same queue.py command, models qwen3-coder:30b,devstral-small-2:24b.
- 14:42 IST: Round 1 native complete (12/12, evidence/runs/*__a1). Wrong-solution calibration done: max-uses m4-drop-validate-tag-min = 0.6 (33/55), equal to v1.6 (evidence/runs/calib-wrong-m4-max-uses).
- Next: round 2, same command with attempt 2: python scripts/agents/queue.py <raw_runs_dir> qwen3-coder:30b,devstral-small-2:24b 2. Then Stage 4-5.
- 14:56 IST: queued round 2 (remaining 10), then qwen3.6:35b attempt 1 (6 runs): queue.py <raw>/r2n qwen3-coder:30b,devstral-small-2:24b 2 ; queue.py <raw>/m3 qwen3.6:35b 1. Do not start new runs after 17:15.
- AG-D17: model C is now gemma4:31b (not qwen3.6:35b): queue.py <raw>/m3 gemma4:31b 1
- AG-D18: after the gemma4 runs finish, run: python scripts/agents/followup.py <raw_runs_dir>/fu120 (then Stage 4-5). Finish time moved past 18:00 by the user.
- 19:49 IST: all runs and follow-ups done; Stage 4 and the two Stage 5 documents written. Remaining: offline suite counts, DONE.
- 19:58 IST: offline suite recorded; evaluation complete (DONE).
