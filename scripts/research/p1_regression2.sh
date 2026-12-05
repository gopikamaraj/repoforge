#!/bin/sh
# Phase 1 Stage 2.7 regression, second pass: the two specs whose first pass hit the probe bug (new types).
set -u
OUT="$1"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
export PYTHONPATH="$ROOT/workspace/snap/src"
export RESEARCH_EVIDENCE_ROOT="$OUT"
echo "snapshot commit $(cat "$ROOT/workspace/snap/COMMIT")" > "$OUT/run2.log"
date -u >> "$OUT/run2.log"
"$PY" "$ROOT/scripts/research/stage4_golden.py" duration >> "$OUT/run2.log" 2>&1
for s in golden/duration new/key-value; do
  echo "== pipeline $s" >> "$OUT/run2.log"
  RESEARCH_PIPELINE_SUBDIR=06 "$PY" "$ROOT/scripts/research/pipeline.py" "$ROOT/specs/click/$s.ir.yaml" --no-contract >> "$OUT/run2.log" 2>&1
done
date -u >> "$OUT/run2.log"
echo DONE >> "$OUT/run2.log"
