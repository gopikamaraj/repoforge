# Note on this run's files

This counted run used the first layout, which named spec files and decision logs by keyword. Attempts 1, 2, 4 and 5 all
chose `trim`, and 3 and 6 chose `case_fold`, so each later file overwrote the earlier one. Fixed in the generator
(SG-D15); later runs name both by attempt.

- `specs/NN-<id>.ir.yaml`: each attempt's spec, copied byte for byte from its session's `inputs/` (the session keeps
  the exact file it ran).
- `05-trim.decisions.json` and `06-case-fold.decisions.json`: the two decision logs that survived (renamed with the
  attempt number). Logs for attempts 1–4 were overwritten. Their choices are in `attempts.json`, and each attempt's
  replay identity was checked during the run (`replay_identical: true`) before the next attempt overwrote it.
- Nothing in these files was edited.
