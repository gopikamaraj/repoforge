#!/bin/sh
# Phase 1 Stage 2.7 regression check, run against a frozen copy of src (workspace/snap/src, commit in COMMIT).
# Usage: sh scripts/research/p1_regression.sh <out-dir>
set -u
OUT="$1"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
export PYTHONPATH="$ROOT/workspace/snap/src"
export RESEARCH_EVIDENCE_ROOT="$OUT"
mkdir -p "$OUT"
echo "snapshot commit $(cat "$ROOT/workspace/snap/COMMIT")" > "$OUT/run.log"
date -u >> "$OUT/run.log"
"$PY" "$ROOT/scripts/research/stage3_calibrate.py" >> "$OUT/run.log" 2>&1
"$PY" "$ROOT/scripts/research/stage4_golden.py" >> "$OUT/run.log" 2>&1
for s in golden/conflicts-with golden/duration new/all-or-none new/max-uses new/key-value new/together-with; do
  echo "== pipeline $s" >> "$OUT/run.log"
  RESEARCH_PIPELINE_SUBDIR=06 "$PY" "$ROOT/scripts/research/pipeline.py" "$ROOT/specs/click/$s.ir.yaml" --no-contract >> "$OUT/run.log" 2>&1
done
date -u >> "$OUT/run.log"
echo DONE >> "$OUT/run.log"
