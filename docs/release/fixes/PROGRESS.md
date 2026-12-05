# Fresh-clone fixes: progress

Started Fri 4 Dec 2026 about 21:00 IST. Hard stop Sat 5 Dec 12:00 IST.
"Before" and "after" are the new test file run on the code without and with the fix.

| Fix | State | Test | Before | After |
|---|---|---|---|---|
| 1 specgen on a fresh clone | done | `tests/unit/test_fx01_specgen_sites.py` | 1 failed | 1 passed (with test_specgen: 16 passed, 1 skipped); real repo: the 41 click contracts measured (38 distinct task names), no crash |
| 2 replay without a model | done | `tests/unit/test_fx02_replay_without_model.py` (4) | 2 failed on the old `cli.py`, 4 with the old `pipeline.py` too; the "other drafter refused" case is a guard that already passed | 4 passed |
| 3 one endpoint source | done | `tests/unit/test_fx03_one_endpoint_source.py` (7) | 7 failed | 7 passed; all of tests/unit 681 passed |
| 4 Windows line endings | done | `tests/unit/test_fx04_crlf_checkout.py` (5) | 5 failed | 5 passed; unit + integration 705 passed, 1 deselected |
| 5 endpoint failures are loud | done | `tests/unit/test_fx05_endpoint_failures_are_loud.py` (11) | 9 failed, and the 2 added after the fresh-clone run failed before their change | 11 passed; unit + integration 714 (713 + the one test whose input was then corrected), 1 deselected; real commands on a closed port: direct, local, ladder exit 6 in 2-10 s with the one message |
| 6 stale locks | done | `tests/unit/test_fx06_model_locks.py` (4) | 3 failed (the fourth, release hands over, is a guard) | 4 passed |
| 7 world engine outages | done | `tests/unit/test_fx07_world_outage_not_logged.py` (2) | before this fix 1 failed (refused call logged as ""), 1 passed (outage, already raising since fix 5; before fix 5 it was logged too, MODEL_SMOKE row `world gaps`) | 2 passed (19 with the world tests) |
| 8 specgen finds nothing | done | `tests/unit/test_fx08_specgen_nothing.py` (6) | 3 failed (the three "other outcomes keep exit 0" cases are guards) | 6 passed |
| 9 no writes to committed files | done | `tests/unit/test_fx09_no_writes_to_committed_files.py` (8) | 8 failed | 8 passed; unit + integration 734 passed, 1 deselected, no tracked file changed by the run |
