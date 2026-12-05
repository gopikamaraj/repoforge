#!/bin/sh
# Phase 3: 271effb3 re-run (Stage 2, P3-D15), the Stage 4 binding-gap benchmark and the Stage 6 family specs,
# replayed one at a time with the full ladder (binding, search, model).
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
EV="$ROOT/docs/research/phase3/evidence"
cd "$ROOT"
"$PY" scripts/research/replay.py specs/click/replay/271effb3.ir.yaml --model-only --stage 2 --wait-docker \
  --out "$EV/02/replay-271effb3-rerun" > "$EV/02/replay-271effb3-rerun.log" 2>&1
mkdir -p "$EV/04"
"$PY" scripts/research/replay.py specs/click/p2-b1/985ca165.ir.yaml specs/click/p2-b1/94cc293e.ir.yaml \
  specs/click/p2-b1/d314f45b.ir.yaml specs/click/p2-b2/f1a41de4.ir.yaml specs/click/p2-b3/32eec714.ir.yaml \
  specs/click/p2-dev/9caedb92.ir.yaml specs/click/p2-era/81930b58.ir.yaml \
  --model --stage 4 --wait-docker --out "$EV/04/replay" > "$EV/04/run.log" 2>&1
mkdir -p "$EV/06"
"$PY" scripts/research/replay.py specs/click/p3-dev/3d3ea9c6.ir.yaml specs/click/p3-dev/25a88794.ir.yaml \
  specs/click/p3-dev/83af9bb5.ir.yaml specs/click/p3-dev/e389b5ee.ir.yaml specs/click/p3-dev/7de47088.ir.yaml \
  --model --stage 6 --wait-docker --out "$EV/06/replay" > "$EV/06/run.log" 2>&1
echo "DONE $(date -u +%FT%TZ)" >> "$EV/06/run.log"
