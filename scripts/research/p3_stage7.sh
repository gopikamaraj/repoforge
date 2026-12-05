#!/bin/sh
# Phase 3 Stage 7: the factory case. One spec at a time: pipeline (--model) -> contract; then both D7 measures over
# every contract; then task build + task validate (Harbor) for each new contract under the changed-line threshold;
# then re-validation of the 8 earlier ACCEPTED tasks. Docker etiquette before every Docker/Harbor step.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
RF="$ROOT/.venv/Scripts/repoforge.exe"
EV="$ROOT/docs/research/phase3/evidence/07"
CAP="$ROOT/scripts/research/capture.py"
WAIT="$PY -c 'import sys; sys.path.insert(0, \"scripts/research\"); import p3_common as c; c.wait_docker(c.EV / \"docker-waits.log\")'"
mkdir -p "$EV"
cd "$ROOT"
NEW="variadic-min max-value option-hint count-cap argument-hint argument-envvar-help"
for id in $NEW; do
  echo "== pipeline $id $(date -u +%FT%TZ)" >> "$EV/run.log"
  sh -c "$WAIT"
  RESEARCH_EVIDENCE_ROOT="$EV" RESEARCH_PIPELINE_SUBDIR=. \
    "$PY" scripts/research/pipeline.py "specs/click/new-p3/$id.ir.yaml" --model >> "$EV/run.log" 2>&1 || echo "pipeline failed $id" >> "$EV/run.log"
done
"$PY" scripts/research/p2_d7.py "$EV/d7" >> "$EV/run.log" 2>&1
BUILD=$("$PY" - <<'PYEOF'
import json, pathlib
d = json.loads(pathlib.Path("docs/research/phase3/evidence/07/d7/d7.json").read_text())
new = ["variadic-min", "max-value", "option-hint", "count-cap", "argument-hint", "argument-envvar-help"]
ok = []
for n in new:
    name = f"click-{n}"
    if name not in d["tasks"]:
        continue
    worst = max([p["line"] for p in d["pairs"] if name in (p["a"], p["b"])] or [0.0])
    if worst < 0.5:
        ok.append(n)
print(" ".join(ok))
PYEOF
)
echo "under the changed-line threshold: $BUILD" >> "$EV/run.log"
for id in $BUILD; do
  sh -c "$WAIT"
  "$PY" "$CAP" "$EV/$id/task-build.txt" -- "$RF" task build "contracts/research-ir/$id" --out tasks/research-ir --clone workspace/click-full >> "$EV/run.log" 2>&1 || { echo "build failed $id" >> "$EV/run.log"; continue; }
  sh -c "$WAIT"
  "$PY" "$CAP" "$EV/$id/task-validate.txt" -- "$RF" task validate "tasks/research-ir/click-$id" --evidence-dir repoforge-data/research-validations >> "$EV/run.log" 2>&1 || echo "validate exit nonzero $id" >> "$EV/run.log"
done
for id in all-or-none max-uses key-value option-example env-presence envvar-first count-range default-context; do
  sh -c "$WAIT"
  "$PY" "$CAP" "$EV/revalidate/$id/task-validate.txt" -- "$RF" task validate "tasks/research-ir/click-$id" --evidence-dir repoforge-data/research-validations >> "$EV/run.log" 2>&1 || echo "revalidate exit nonzero $id" >> "$EV/run.log"
done
echo "DONE $(date -u +%FT%TZ)" >> "$EV/run.log"
