#!/bin/bash
# Oracle: apply the reference implementation to the pinned checkout.
set -euo pipefail
cd /app && git apply /solution/patch.diff
git -C /app diff --stat
