# Demo: the factory from a repository pin

Run from the `repoforge-irloop` worktree. Times are from this machine (16 GB RAM, Docker on WSL, a shared model
server) and include waits for free memory.

```bash
export PYTHONUTF8=1 REPOFORGE_CAPTURE=0 PYTHONHASHSEED=0
rf() { .venv/Scripts/python.exe -c "from repoforge.cli import main; main()" "$@"; }
```

**Not suitable for a live run on video:** one build takes about 19 minutes. Show the recorded run folder, or run the
proposal stage only.

## Proposal and verification only (needs the model, no Docker)
```bash
export REPOFORGE_ENV_FILE=<the .env with the local model endpoint>
rf factory run --repo zod --ideas 10 --through portfolio --run-id <new-id>
```
Recorded: 29 s. Output (shortened):
```
intent-r1-01 $ZodCheckStringFormatParams -> no_code_placement valid no_spec_builder_surface_for_this_adapter (0 trials)
...
 "grounded_in_peer_evidence": [10, 10],
 "note": "this adapter has no spec-to-test rendering or code placement: the run ends after Stage 5"
```

## The whole factory (needs the model and Docker)
```bash
rf factory run --repo click --ideas 4 --run-id dev2 --build 2
```
Recorded: about 43 minutes of stage time (proposal 5 min, code 6 s, two builds 38 min). Output (shortened):
```
intent-r1-01 type-opt -> compiled certified  (1 trials)
intent-r1-02 type-arg -> failed valid needs_new_op (3 trials)
intent-r1-03 type-multi -> compiled certified  (1 trials)
intent-r1-04 type-opt -> failed valid needs_new_op (2 trials)
code intent-r1-01: search distinct=True
code intent-r1-03: search distinct=True
build intent-r1-01: ACCEPTED
build intent-r1-03: ACCEPTED
```
`dev2` is a development run, not part of the evaluation. The evaluation command was
`rf factory run --repo click --ideas 30 --run-id eval-intent` (94 minutes of stage time, 5 ACCEPTED).

Add `--minutes N` to stop between steps; the same command continues the run.

## Replay without the model (Docker only)
```bash
unset REPOFORGE_ENV_FILE
rf factory run --replay dev2
```
Recorded: 64 minutes. Output:
```
 "replay": {
  "records_compared": 16,
  "records_differ": [],
  "package_files_compared": 50,
  "package_files_differ": [],
  "identical": true
 }
```
Exit code 0 when identical, 1 otherwise. The evaluation run replays the same way (`--replay eval-intent`: 68 records,
126 package files, identical; `evidence/replay-eval-intent.json`). The replay writes to `.repoforge/factory-replay/<run-id>/`.

## Where to look
- `docs/research/intent/runs/<run-id>/`: `intents/` (each idea, with every trial and finding), `portfolio.json`,
  `code/<id>/` (rung, patch, build record), `summary.json`, `log/calls.jsonl` (every model request and answer).
- `examples/factory-run/click/<run-id>/<task>/`: package, contract, provenance (`counted: false`).
