#!/bin/sh
# Phase 1 Stage 7: the four new tasks, one at a time: pipeline -> task build -> task validate.
# Docker etiquette: before each Harbor-heavy step, wait (poll 2 min, up to 60 min) while foreign containers run.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
RF="$ROOT/.venv/Scripts/repoforge.exe"
EV="$ROOT/docs/research/phase1/evidence/07"
CAP="$ROOT/scripts/research/capture.py"
mkdir -p "$EV"
cd "$ROOT"
wait_docker() {
  n=0
  while [ $n -lt 30 ]; do
    f=$(docker ps --format '{{.Names}}' | grep -v '^research-' || true)
    [ -z "$f" ] && { echo "$(date -u +%FT%TZ) docker free" >> "$EV/docker-waits.log"; return 0; }
    echo "$(date -u +%FT%TZ) waiting for foreign containers: $f" >> "$EV/docker-waits.log"
    sleep 120; n=$((n+1))
  done
  echo "$(date -u +%FT%TZ) waited 60 min; proceeding anyway" >> "$EV/docker-waits.log"
}
for id in "$@"; do
  echo "== $id $(date -u +%FT%TZ)" >> "$EV/run.log"
  wait_docker
  RESEARCH_EVIDENCE_ROOT="$ROOT/docs/research/phase1/evidence" RESEARCH_PIPELINE_SUBDIR=07 \
    "$PY" "$ROOT/scripts/research/pipeline.py" "$ROOT/specs/click/new-p1/$id.ir.yaml" >> "$EV/run.log" 2>&1 || { echo "pipeline failed $id" >> "$EV/run.log"; continue; }
  "$PY" "$CAP" "$EV/$id/task-build.txt" -- "$RF" task build "contracts/research-ir/$id" --out tasks/research-ir --clone workspace/click-full >> "$EV/run.log" 2>&1 || { echo "build failed $id" >> "$EV/run.log"; continue; }
  wait_docker
  "$PY" "$CAP" "$EV/$id/task-validate.txt" -- "$RF" task validate "tasks/research-ir/click-$id" --evidence-dir repoforge-data/research-validations >> "$EV/run.log" 2>&1 || echo "validate exit nonzero $id" >> "$EV/run.log"
done
echo "DONE $(date -u +%FT%TZ)" >> "$EV/run.log"
