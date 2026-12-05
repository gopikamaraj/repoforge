# Blockers
- B1: required models absent; RESOLVED by user override AG-D6.
- B2 (earlier): free RAM was 1.77 GB, below the 3 GB floor; re-check before any run.
- B3 (open, before any push): commits e7ac39c5, 19e887f4 and ece1036a on research/agents contain the first endpoint's URL (partly redacted by the harness) in superseded run logs. Current files are scrubbed; history was not rewritten. Do not push this branch's history as it is.
- B4: offline suite has 6 failures and 6 files not run (missing libcst / hypothesis on this machine); not fixed here.
