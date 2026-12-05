#!/bin/sh
# Phase 2 regression (Phase 1's freeze checks), on the committed working tree:
#   1. calibration (stage3_calibrate: conflicts-with + duration IR tests on the hand-written references, 172 total);
#   2. golden synthesis (stage4_golden: Step 2's hand-written tests on the synthesised patches);
#   3. the six Phase 0 pipelines (mutant tables, --no-contract).
# Usage: sh scripts/research/p2_regress.sh <out-dir>   (refuses to run with uncommitted changes under src/ specs/ scripts/)
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
OUT="$1"
cd "$ROOT"
if [ -n "$(git status --porcelain src specs scripts/research)" ]; then
  echo "uncommitted changes under src/specs/scripts: commit first" >&2; exit 2
fi
mkdir -p "$OUT"
f=$(docker ps --format '{{.Names}}' | grep -v '^research-' || true)
echo "foreign containers at start: ${f:-none}" > "$OUT/run.log"
echo "code commit $(git rev-parse HEAD)" >> "$OUT/run.log"
date -u >> "$OUT/run.log"
export RESEARCH_EVIDENCE_ROOT="$OUT"
"$PY" scripts/research/stage3_calibrate.py >> "$OUT/run.log" 2>&1
"$PY" scripts/research/stage4_golden.py >> "$OUT/run.log" 2>&1
for s in golden/conflicts-with golden/duration new/all-or-none new/max-uses new/key-value new/together-with; do
  echo "== pipeline $s" >> "$OUT/run.log"
  RESEARCH_PIPELINE_SUBDIR=06 "$PY" scripts/research/pipeline.py "specs/click/$s.ir.yaml" --no-contract >> "$OUT/run.log" 2>&1
done
date -u >> "$OUT/run.log"
echo DONE >> "$OUT/run.log"
