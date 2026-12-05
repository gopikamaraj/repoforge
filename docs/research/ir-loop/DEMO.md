# IR loop demo (no model, no network, no Docker)

There is no accepted task, so there is no "validate one accepted task" step. The three commands below were run on 4 Dec 2026; full output is in `evidence/10-demo.txt`.

From the worktree root:

```sh
export PYTHONUTF8=1 REPOFORGE_CAPTURE=0 PYTHONHASHSEED=0
repoforge() { .venv/Scripts/python.exe -c "from repoforge.cli import main; main()" "$@"; }
```

## 1. Rebuild the click brief (2.2 s)
```sh
repoforge brief --repo click --force
```
Output includes `"sha256": "48a422726d4d113a1511f89805e5ab0b0b4db980391dc6142a2dec6762ec816a"`, `"gaps": 13`, `"catalogue_ops": 17`.

## 2. Replay the primary proposals without a model (1.1 s)
```sh
repoforge propose --repo click --n 30 --mode replay --schema-version 1 --out /some/empty/folder
sha256sum docs/research/ir-loop/propose/click/proposals.json /some/empty/folder/proposals.json
```
Output includes `"live_calls": 0, "replayed_calls": 3`; both hashes are `41a11100ffb3a597a300adda44c9c30215378148eaa2a58cb4d863341b08b6b6`. The "75s" printed per round is the recorded time of the original call.

## 3. Replay the repair round (1.8 s)
```sh
repoforge irrepair --repo click --mode replay
git status --short docs/research/ir-loop/propose   # empty: byte-identical
```

## What was not demonstrated
Validating an accepted task. `repoforge irfunnel --repo click --stage build` exists but no candidate ever reached it.
