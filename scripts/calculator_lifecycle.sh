#!/usr/bin/env bash
# Master section 11: the calculator lifecycle, end to end, through the CLI. Needs Docker and the test image.
set -uo pipefail
IMG="${IMAGE:-repoforge-local/py:host}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
export REPOFORGE_DATA_DIR="$WORK/data"
REPO="$WORK/calculator"
mkdir -p "$REPO/tests" && cd "$REPO" && git init -q -b main
printf 'def add(a, b):\n    return a + b\n' > calculator.py
printf 'from calculator import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\ndef test_add_negative():\n    assert add(-2, 3) == 1\n' > tests/test_calculator.py
git add -A && git -c user.name=t -c user.email=t@e commit -qm initial
B="--build-command 'python3 -m py_compile calculator.py'"
run() { echo; echo "\$ repoforge $*"; eval repoforge "$@"; echo "[exit $?]"; }
run repo snapshot --path "$REPO" --image "$IMG"
SID=$(repoforge repo snapshot --path "$REPO" --image "$IMG" --json | python3 -c 'import json,sys;print(json.load(sys.stdin)["snapshot"]["snapshot_id"])')
run verify baseline --snapshot "$SID" --repo "$REPO" --image "$IMG"
echo; echo "### step 4: feature tests must FAIL on the task-start snapshot"
run verify run --snapshot "$SID" --repo "$REPO" --image "$IMG" --tests "$HERE/examples/calculator/bundle" $B
echo; echo "### steps 5-7: reference patch must PASS"
run verify run --snapshot "$SID" --repo "$REPO" --image "$IMG" --tests "$HERE/examples/calculator/bundle" --patch "$HERE/examples/calculator/patches/reference.diff" $B
echo; echo "### steps 8-9: an intentionally incorrect implementation must be REJECTED"
run verify run --snapshot "$SID" --repo "$REPO" --image "$IMG" --tests "$HERE/examples/calculator/bundle" --patch "$HERE/examples/calculator/patches/incorrect.diff" $B
echo; echo "### steps 10-11: replay and compare verdicts (whole task validation)"
run verify task --snapshot "$SID" --repo "$REPO" --image "$IMG" --tests "$HERE/examples/calculator/bundle" --reference "$HERE/examples/calculator/patches/reference.diff" --incorrect "$HERE/examples/calculator/patches/incorrect.diff" $B
RID=$(ls "$REPOFORGE_DATA_DIR/evidence" | grep '^run_' | sed -n 3p)
run verify show "$RID"
