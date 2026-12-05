# Reproduce one run and its score

Run from the repository root in Git Bash. Needs Docker, Harbor 0.25.0, Python 3.12 with the project's dependencies, and `OLLAMA_BASE_URL2` set to an Ollama server holding the model, in a file RepoForge's loader can read. `scripts/agents/queue.py` reads the file named by `REPOFORGE_ENV_FILE` (default `.env`), for example `export REPOFORGE_ENV_FILE=/path/to/other.env`. No URL is printed or committed. (The recorded run below used a `.env` in a sibling worktree, before this variable existed.)

## 1. One agent run (the command that was actually run for this page)
```bash
AG_ROOT=docs/research/agents/evidence/demo AG_ONLY=format-test-result__gemma4-31b__a1 AG_TASKS=format-test-result \
PYTHONUTF8=1 python -u scripts/agents/queue.py "$LOCALAPPDATA/Temp/rfag/demo" gemma4:31b 1
```
Delete `evidence/demo/` first to run it again (finished runs are skipped). The script commits its result.

Real output, 3 Dec 2026, started 19:34, ended 19:38 IST (Harbor job 244 s):
```json
{
 "run": "format-test-result__gemma4-31b__a1",
 "reward": 1.0,
 "feature_passed": 10,
 "feature_total": 10,
 "regression_failed": 0,
 "guards_failed": 0,
 "steps": 13,
 "wall_s": 244,
 "tokens_in": 101825,
 "tokens_out": 4660,
 "exit": "Submitted",
 "patch_bytes": 1112,
 "files": [
  "src/click/testing.py"
 ],
 "edits_outside_repo": "not observable beyond /app diff",
 "http_52x": 0,
 "max_prompt_tokens": 13637
}
```
The counted run of the same cell also scored 1.0 with 13 steps and the same patch size (`evidence/runs/format-test-result__gemma4-31b__a1/`). Other cells have differed between attempts.

Under the hood the queue calls:
```bash
harbor run -p tasks/generated/click-format-test-result -a mini-swe-agent -m ollama_chat/gemma4:31b -k 1 -o <out_dir> --no-delete -y \
  --ak version=2.4.6 --ak config_file=docs/research/agents/config/mswea-native.yaml \
  --ae OLLAMA_API_BASE=<endpoint> --ae MSWEA_API_KEY=ollama --ae UV_PYTHON_DOWNLOADS=automatic --agent-timeout-multiplier 0.6667
```

## 2. Score a known patch without any model
Copy a task to a temporary folder, put a patch at `solution/patch.diff`, run Harbor's oracle agent:
```bash
T="$LOCALAPPDATA/Temp/rfag/calib" && mkdir -p "$T/out" && cp -r tasks/research-ir/click-max-uses "$T/"
cp contracts/research-ir/max-uses/wrong/m4-drop-validate-tag-min.diff "$T/click-max-uses/solution/patch.diff"
PYTHONUTF8=1 harbor run -p "$T/click-max-uses" -a oracle -k 1 -o "$T/out" --no-delete -y
find "$T/out" -name reward.json -exec cat {} \;
```
Real output, 3 Dec 2026, 14:42 IST:
```json
{"reward": 0.6, "feature_passed": 33, "feature_total": 55, "guards_failed": 0, "regression_passed": 2434, "regression_failed": 0}
```

## 3. Rebuild the tables
```bash
python scripts/agents/analyse.py
```
