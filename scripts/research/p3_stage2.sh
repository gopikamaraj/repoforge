#!/bin/sh
# Phase 3 Stage 2.2: model-only replays of the 27 encodable dev specs (one at a time), then the golden tasks.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
EV="$ROOT/docs/research/phase3/evidence/02"
mkdir -p "$EV/replay"
cd "$ROOT"
f=$(docker ps --format '{{.Names}}' | grep -v '^research-' || true)
echo "$(date -u +%FT%TZ) foreign containers: ${f:-none}" >> "$EV/run.log"
"$PY" scripts/research/replay.py $(cat docs/research/phase3/evidence/02-specs.txt) --model-only --stage 2 --wait-docker --out "$EV/replay" >> "$EV/run.log" 2>&1
"$PY" scripts/research/p3_golden.py "$EV/golden" >> "$EV/run.log" 2>&1
echo "DONE $(date -u +%FT%TZ)" >> "$EV/run.log"
