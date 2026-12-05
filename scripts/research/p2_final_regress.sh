#!/bin/sh
# Phase 2 Stage 10: final regression on the committed tree.
#   1. p2_regress.sh (calibration, golden synthesis, Phase 0 mutant tables);
#   2. the four Phase 1 task pipelines (mutant tables, --no-contract);
#   3. every dev spec replayed in Stage 5 (05/replay-all), plus the Stage 7 dev specs (3d029e03, 28082793).
# Usage: sh scripts/research/p2_final_regress.sh <out-dir> <file listing the dev specs>
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
OUT="$1"; LIST="$2"
cd "$ROOT"
sh scripts/research/p2_regress.sh "$OUT/phase0" || exit 2
for s in option-example env-presence envvar-first envvar-default; do
  echo "== pipeline new-p1/$s" >> "$OUT/phase1.log"
  RESEARCH_EVIDENCE_ROOT="$OUT/phase1" RESEARCH_PIPELINE_SUBDIR=. "$PY" scripts/research/pipeline.py "specs/click/new-p1/$s.ir.yaml" --no-contract >> "$OUT/phase1.log" 2>&1
done
"$PY" scripts/research/replay.py $(cat "$LIST") --out "$OUT/replay-all" > "$OUT/replay-all.log" 2>&1
echo DONE >> "$OUT/replay-all.log"
