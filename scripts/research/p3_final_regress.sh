#!/bin/sh
# Phase 3 Stage 9: final regression on the committed tree, with no model (deterministic rungs only).
#   1. p2_regress.sh: calibration (172), golden synthesis, the six Phase 0 pipelines (mutant tables);
#   2. the Phase 1 and Phase 2 task pipelines (mutant tables, --no-contract);
#   3. every dev spec of the Stage 0 baseline replay (35) plus the 5 Stage 6 family specs, replayed without the model.
# Usage: sh scripts/research/p3_final_regress.sh <out-dir> <file listing the specs>
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
OUT="$1"; LIST="$2"
cd "$ROOT"
sh scripts/research/p2_regress.sh "$OUT/phase0" || exit 2
for s in new-p1/option-example new-p1/env-presence new-p1/envvar-first new-p1/envvar-default new-p2/count-range new-p2/default-context; do
  echo "== pipeline $s" >> "$OUT/phase12.log"
  RESEARCH_EVIDENCE_ROOT="$OUT/phase12" RESEARCH_PIPELINE_SUBDIR=. "$PY" scripts/research/pipeline.py "specs/click/$s.ir.yaml" --no-contract >> "$OUT/phase12.log" 2>&1
done
"$PY" scripts/research/replay.py $(cat "$LIST") --out "$OUT/replay-all" > "$OUT/replay-all.log" 2>&1
echo DONE >> "$OUT/replay-all.log"
