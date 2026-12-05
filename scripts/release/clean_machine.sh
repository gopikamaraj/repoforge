#!/usr/bin/env bash
# Release Stage 5.1: the clean-machine test. Clone the release branch from the local repository into an empty
# temporary folder, make a fresh virtual environment, install exactly as README.md says, and run the README's
# quickstart word for word, with no Ollama and Lean disabled (REPOFORGE_LEAN=off). Every step is timed.
#
#   bash scripts/release/clean_machine.sh <repository path> <branch> <log file>
set -u
REPO="$1"; BRANCH="$2"; LOG="$3"
HERE=$(cd "$(dirname "$0")" && pwd)
T0=$(date +%s)
WORK=$(mktemp -d -t repoforge-clean-XXXXXX)
step() { local name="$1"; shift; local s=$(date +%s); echo "== $name: $*" | tee -a "$LOG"; "$@" >>"$LOG" 2>&1; local rc=$?;
         echo "-- $name exit $rc in $(( $(date +%s) - s ))s" | tee -a "$LOG"; return $rc; }
: > "$LOG"
redact_log() { python "$HERE/redact_log.py" "$LOG" "$WORK" "$HOME" "${TEMP:-}" "${USERPROFILE:-}"; }
trap redact_log EXIT
echo "clean-machine test: branch $BRANCH, folder $WORK, started $(date -u +%FT%TZ)" | tee -a "$LOG"
export REPOFORGE_LEAN=off
unset REPOFORGE_DRAFTER OLLAMA_BASE_URL OLLAMA_BASE_URL2
cd "$WORK" || exit 1
# README "Install"
step clone git -c core.longpaths=true -c core.autocrlf=false clone --branch "$BRANCH" "$REPO" repoforge || exit 1
cd repoforge || exit 1
step venv python -m venv .venv || exit 1
if [ -f .venv/Scripts/activate ]; then source .venv/Scripts/activate; else source .venv/bin/activate; fi
step install pip install --require-hashes -r requirements.lock || exit 1
step install-repoforge pip install --no-deps --no-build-isolation -e . || exit 1
step help repoforge --help || exit 1
step harbor harbor --version || exit 1
step docker docker info --format '{{.ServerVersion}}' || exit 1
step click-clone git clone -c core.autocrlf=false https://github.com/pallets/click workspace/click || exit 1
step click-pin git -C workspace/click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 || exit 1
# README "5-minute check"
step quick-oracle harbor run -p tasks/research-ir/click-max-uses -a oracle -o out/quick-jobs
step quick-nop harbor run -p tasks/research-ir/click-max-uses -a nop -o out/quick-jobs
for r in out/quick-jobs/*/result.json; do python -c "import json,sys; d=json.load(open(sys.argv[1])); [print('5-minute check:', k, json.dumps(v.get('metrics'))) for k, v in d['stats']['evals'].items()]" "$r" | tee -a "$LOG"; done
# README "Quickstart"
QS=$(date +%s)
step build repoforge task build contracts/research-ir/max-uses --out out --clone workspace/click || exit 1
step validate repoforge task validate out/click-max-uses --evidence-dir out/validation
RC=$?
echo "quickstart (build + validate): $(( $(date +%s) - QS ))s; whole test: $(( $(date +%s) - T0 ))s; validate exit $RC" | tee -a "$LOG"
grep -h "ACCEPTED\|REJECTED\|UNVERIFIED" out/validation/click-max-uses/*/summary.md | head -1 | tee -a "$LOG"
deactivate 2>/dev/null
echo "folder kept for inspection: $WORK" | tee -a "$LOG"
exit $RC
