#!/bin/sh
# The offline suite in four parts, so that each fits a 10-minute foreground call.  usage: scripts/intent/suite.sh <run> <part 1-4>
# 1: unit a-l   2: unit m-z   3: research   4: security, verification, integration
case $2 in
  1) set -- $1 $2 tests/unit/test_[a-l]*.py ;;
  2) set -- $1 $2 tests/unit/test_[m-z]*.py ;;
  3) set -- $1 $2 tests/research ;;
  4) set -- $1 $2 tests/security tests/verification tests/integration ;;
esac
run=$1; part=$2; shift 2
PYTHONUTF8=1 timeout 590 .venv/Scripts/python.exe -m pytest -q -m "not docker and not network" -p no:cacheprovider "$@" \
  > docs/research/intent/evidence/offline-run$run-part$part.txt 2>&1
echo "run $run part $part: exit $?"; tail -12 docs/research/intent/evidence/offline-run$run-part$part.txt
