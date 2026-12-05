#!/usr/bin/env bash
# Final merge Stage 6.1 (FM-D7): the clean-machine test with no network. scripts/release/clean_machine.sh clones click
# from GitHub and installs from PyPI; the final-merge rules forbid web access, so this variant:
#   - clones the release branch from the local repository into an empty temporary folder (as clean_machine.sh);
#   - clones click from the local full clone (workspace/click-full, same upstream history) instead of GitHub, then
#     checks out the pin exactly as the README says;
#   - skips "pip install": it runs the *clone's* code (PYTHONPATH=<clone>/src, checked below) with the dependencies
#     already installed in this worktree's .venv. So the install step and the dependency list are NOT tested here;
#   - runs the README's 5-minute check and quickstart commands word for word, with Lean off and no model settings.
# Every step is timed. The temporary folder is deleted at the end (the prompt's Stage 6.1).
#
#   bash scripts/release/clean_machine_offline.sh <repository path> <branch> <log file>
set -u
REPO=$(cd "$1" && pwd); BRANCH="$2"; LOG="$3"
HERE=$(cd "$(dirname "$0")" && pwd)
VENV="$REPO/.venv/Scripts"; [ -d "$VENV" ] || VENV="$REPO/.venv/bin"
T0=$(date +%s)
WORK=$(mktemp -d -t release-final-clean-XXXXXX)
step() { local name="$1"; shift; local s=$(date +%s); echo "== $name: $*" | tee -a "$LOG"; "$@" >>"$LOG" 2>&1; local rc=$?;
         echo "-- $name exit $rc in $(( $(date +%s) - s ))s" | tee -a "$LOG"; return $rc; }
: > "$LOG"
cleanup() { python "$HERE/redact_log.py" "$LOG" "$WORK" "$HOME" "${TEMP:-}" "${USERPROFILE:-}" "$REPO" >/dev/null 2>&1;
            rm -rf "$WORK"; echo "temporary folder deleted: $([ -d "$WORK" ] && echo no || echo yes)" >> "$LOG"; }
trap cleanup EXIT
echo "clean-machine test (offline variant, FM-D7): branch $BRANCH at $(git -C "$REPO" rev-parse --short "$BRANCH"), started $(date -u +%FT%TZ)" | tee -a "$LOG"
export REPOFORGE_LEAN=off
unset REPOFORGE_DRAFTER OLLAMA_BASE_URL OLLAMA_BASE_URL2 REPOFORGE_OLLAMA_MODEL
cd "$WORK" || exit 1
step clone git -c core.longpaths=true -c core.autocrlf=false clone --branch "$BRANCH" "$REPO" repoforge || exit 1
cd repoforge || exit 1
export PYTHONPATH="$WORK/repoforge/src"
export PATH="$VENV:$PATH"
step which-code python -c "import repoforge, sys; p = repoforge.__file__; print(p); sys.exit(0 if p.replace(chr(92), '/').startswith('$WORK'.replace(chr(92), '/')) or 'release-final-clean' in p else 1)" || exit 1
step help repoforge --help || exit 1
step harbor harbor --version || exit 1
step docker docker info --format '{{.ServerVersion}}' || exit 1
step click-clone git clone -c core.autocrlf=false "$REPO/workspace/click-full" workspace/click || exit 1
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
cd "$WORK" || true
exit $RC
