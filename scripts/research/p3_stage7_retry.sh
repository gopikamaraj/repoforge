#!/bin/sh
# Phase 3 Stage 7 retry (at most 2 per spec; the pipeline is fixed between tries, never the spec's expected answer).
#   sh scripts/research/p3_stage7_retry.sh <n> <spec-id> [spec-id ...]
# Each spec: pipeline (--model) into 07/retry<n>/<id>; then both D7 measures over every contract into
# 07/retry<n>/d7; then task build + task validate for each spec that produced a contract and is under the
# changed-line threshold (0.5) against every other task. Docker etiquette before every Docker/Harbor step.
set -u
N="$1"; shift
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
RF="$ROOT/.venv/Scripts/repoforge.exe"
EV="$ROOT/docs/research/phase3/evidence/07"
OUT="$EV/retry$N"
CAP="$ROOT/scripts/research/capture.py"
WAIT="$PY -c 'import sys; sys.path.insert(0, \"scripts/research\"); import p3_common as c; c.wait_docker(c.EV / \"docker-waits.log\")'"
mkdir -p "$OUT"
cd "$ROOT"
LOG="$OUT/run.log"
echo "== retry $N: $* $(date -u +%FT%TZ) code $(git rev-parse --short HEAD)" >> "$LOG"
MADE=""
for id in "$@"; do
  echo "== pipeline $id $(date -u +%FT%TZ)" >> "$LOG"
  sh -c "$WAIT"
  if RESEARCH_EVIDENCE_ROOT="$OUT" RESEARCH_PIPELINE_SUBDIR=. \
      "$PY" scripts/research/pipeline.py "specs/click/new-p3/$id.ir.yaml" --model >> "$LOG" 2>&1; then
    MADE="$MADE $id"
  else
    echo "pipeline failed $id" >> "$LOG"
  fi
done
"$PY" scripts/research/p2_d7.py "$OUT/d7" >> "$LOG" 2>&1
BUILD=$(MADE="$MADE" OUT="$OUT" "$PY" - <<'PYEOF'
import json, os, pathlib
d = json.loads((pathlib.Path(os.environ["OUT"]) / "d7" / "d7.json").read_text())
ok = []
for n in os.environ["MADE"].split():
    name = f"click-{n}"
    if name not in d["tasks"]:
        continue
    worst = max([p["line"] for p in d["pairs"] if name in (p["a"], p["b"])] or [0.0])
    if worst < 0.5:
        ok.append(n)
print(" ".join(ok))
PYEOF
)
echo "contracts made:$MADE; under the changed-line threshold: $BUILD" >> "$LOG"
for id in $BUILD; do
  mkdir -p "$OUT/$id"
  sh -c "$WAIT"
  "$PY" "$CAP" "$OUT/$id/task-build.txt" -- "$RF" task build "contracts/research-ir/$id" --out tasks/research-ir --clone workspace/click-full >> "$LOG" 2>&1 || { echo "build failed $id" >> "$LOG"; continue; }
  sh -c "$WAIT"
  "$PY" "$CAP" "$OUT/$id/task-validate.txt" -- "$RF" task validate "tasks/research-ir/click-$id" --evidence-dir repoforge-data/research-validations >> "$LOG" 2>&1 || echo "validate exit nonzero $id" >> "$LOG"
done
echo "DONE $(date -u +%FT%TZ)" >> "$LOG"
