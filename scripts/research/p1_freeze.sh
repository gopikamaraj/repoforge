#!/bin/sh
# Phase 1 Stage 8 freeze: snapshot src at the frozen commit, then (all on the snapshot)
#   1. regression: calibration (stage3), golden synthesis (stage4), the six Phase 0 pipelines (mutant table);
#   2. the dev replays (specs/click/replay) on the frozen code;
#   3. the held-out replays (specs/click/heldout), written BEFORE the freeze from commit message + CHANGES only.
# Usage: sh scripts/research/p1_freeze.sh   (refuses to run with uncommitted changes under src/ or specs/)
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
EV="$ROOT/docs/research/phase1/evidence"
OUT="$EV/10-regression"
cd "$ROOT"
if [ -n "$(git status --porcelain src specs scripts/research)" ]; then
  echo "uncommitted changes under src/specs/scripts: commit before freezing" >&2; exit 2
fi
FROZEN="$(git rev-parse HEAD)"
rm -rf workspace/snap/src && cp -r src workspace/snap/src && echo "$FROZEN" > workspace/snap/COMMIT
export PYTHONPATH="$ROOT/workspace/snap/src"
mkdir -p "$OUT" "$EV/08"
echo "frozen commit $FROZEN" > "$EV/08/FROZEN"
date -u +%FT%TZ >> "$EV/08/FROZEN"
f=$(docker ps --format '{{.Names}}' | grep -v '^research-' || true)
echo "foreign containers at start: ${f:-none}" > "$OUT/run.log"
echo "snapshot commit $FROZEN" >> "$OUT/run.log"
date -u >> "$OUT/run.log"
export RESEARCH_EVIDENCE_ROOT="$OUT"
"$PY" scripts/research/stage3_calibrate.py >> "$OUT/run.log" 2>&1
"$PY" scripts/research/stage4_golden.py >> "$OUT/run.log" 2>&1
for s in golden/conflicts-with golden/duration new/all-or-none new/max-uses new/key-value new/together-with; do
  echo "== pipeline $s" >> "$OUT/run.log"
  RESEARCH_PIPELINE_SUBDIR=06 "$PY" scripts/research/pipeline.py "specs/click/$s.ir.yaml" --no-contract >> "$OUT/run.log" 2>&1
done
unset RESEARCH_EVIDENCE_ROOT
date -u >> "$OUT/run.log"
echo "== dev replays" >> "$OUT/run.log"
"$PY" scripts/research/replay.py specs/click/replay/*.ir.yaml > "$OUT/dev-replays.log" 2>&1
date -u >> "$OUT/run.log"
echo "== held-out replays" >> "$OUT/run.log"
"$PY" scripts/research/replay.py specs/click/heldout/*.ir.yaml > "$EV/08/heldout-replays.log" 2>&1
date -u >> "$OUT/run.log"
echo DONE >> "$OUT/run.log"
