# Extras: progress
- Stage 0 done (`evidence/00-setup.txt`; base offline suite 1,020 passed).
- Part A code done and committed (`src/repoforge/instance/`). All four refills keep the parent's op graph and compile by search.
- Part A runs NOT done. Thu 3 Dec ~22:00 IST: Claude Code stopped the background job for low system memory. Only `max-uses-i101` got as far as: Lean 65/65 certified, two builds byte-identical; its Harbor matrix is incomplete (no saved result). `examples/instances/` is uncommitted and will be regenerated.
- Part B done and committed (`dist/pairs/`, `evidence/B-pairs-and-scores.md`). Not yet done in Part B: one timed `repoforge score --patch` demo (needs Docker).
- Next, when asked ("Resume Extras"): with at least 3 GB RAM free, run for each of max-uses 101, 202 and envvar-first 101, 202: `.venv/Scripts/python.exe -c "from repoforge.cli import main; main()" instance new --task <t> --seed <n>` (env PYTHONUTF8=1 REPOFORGE_CAPTURE=0), one at a time; then `evidence/A-instances.md`, the `score --patch` demo, then Stage 4.
- Containers started by this run carry the prefix `research-extras-`; none left at 22:13.
- Hard stop: Sat 5 Dec 18:00 IST.
- Correction, 3 Dec 22:30: the job reported as stopped at ~22:00 was NOT stopped; its processes kept running. Its seed-101 run crashed at 22:14 (`docker ps` failed, exit 0xC0000142, low memory) and it went on to `max-uses` 202, while a newer seed-101 run was started at 22:23, so two runs overlapped for a few minutes. The newer run and the old loop shells were stopped; only the seed-202 run (started 22:14) continues. After any "stopped" notice, check processes (`instance new` in the command line) before starting anything.
- Queue: max-uses 202 (running), then 101, then envvar-first 101, 202, each through `repoforge-data/run-one.sh` (Docker restart first), one background job each.

- 3 Dec 23:25: all four instances accepted; Part A and B evidence, results, offline suite twice (1,029 passed, 0 failed, 5 skipped, 29 deselected) and secret scan done. Remaining: DONE.
