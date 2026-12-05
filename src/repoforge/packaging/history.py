"""Proof that a bugfix task's agent image cannot reveal its bug from history (checked at build time, in the image).

The image is built with the injected bug as the only commit of ``/app``. This check runs a shell script inside that
image and fails the build unless every line holds:

* exactly one commit is reachable from any ref or reflog, and there is no stash;
* ``git diff`` and ``git status`` show nothing;
* the pinned commit's object is not in the repository, and no unreachable object is;
* no file anywhere in the image is identical to the fixed version of a file the bug changed;
* no copy of the injected patch exists.
"""

from __future__ import annotations

import hashlib
from typing import Any

from repoforge.core.exceptions import PackageBuildError
from repoforge.packaging import docker_ops

_SCRIPT = r"""set -u
cd /app
g() { git -c safe.directory=/app "$@"; }
echo "commits=$(g rev-list --all --reflog | sort -u | wc -l | tr -d ' ')"
echo "log=$(g log --all --oneline | wc -l | tr -d ' ')"
echo "reflog=$(g reflog | wc -l | tr -d ' ')"
echo "stash=$(g stash list | wc -l | tr -d ' ')"
echo "diff_bytes=$(g diff HEAD | wc -c | tr -d ' ')"
echo "status_lines=$(g status --porcelain | wc -l | tr -d ' ')"
if g cat-file -e "$PIN^{commit}" 2>/dev/null; then echo "pin_object=present"; else echo "pin_object=absent"; fi
echo "unreachable=$(g fsck --unreachable --no-reflogs 2>/dev/null | grep -c '^unreachable')"
echo "patch_copies=$(find / -xdev -name 'setup.patch' 2>/dev/null | wc -l | tr -d ' ')"
copies=0
for pair in $FIXED; do
  name=${pair%%:*}; want=${pair#*:}
  for f in $(find / -xdev -type f -name "$name" 2>/dev/null); do
    if [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$want" ]; then copies=$((copies+1)); echo "fixed_copy=$f"; fi
  done
done
echo "fixed_copies=$copies"
echo "searched=$(echo $FIXED | wc -w | tr -d ' ')"
"""

EXPECTED = {"commits": "1", "log": "1", "reflog": "1", "stash": "0", "diff_bytes": "0", "status_lines": "0",
            "pin_object": "absent", "unreachable": "0", "patch_copies": "0", "fixed_copies": "0"}


def check_history(env_image: str, pin: str, fixed: dict[str, bytes]) -> dict[str, Any]:
    """``fixed``: repository path -> the file's content with the bug fixed. Raises unless the image is clean."""
    pairs = " ".join(f"{path.rsplit('/', 1)[-1]}:{hashlib.sha256(data).hexdigest()}"
                     for path, data in sorted(fixed.items()))
    proc = docker_ops.run("run", "--rm", "--network", "none", "--user", "root", "-e", f"PIN={pin}", "-e",
                          f"FIXED={pairs}", env_image, "sh", "-c", _SCRIPT, timeout=600, check=False)
    lines = proc.stdout.decode("utf-8", "replace").splitlines()
    got = dict(line.split("=", 1) for line in lines if "=" in line)
    wrong = {k: got.get(k) for k, v in EXPECTED.items() if got.get(k) != v}
    if proc.returncode != 0 or wrong or got.get("searched") != str(len(fixed)):
        raise PackageBuildError("the agent image could reveal the bug", wrong=wrong, output=lines[-30:])
    return {"checked": sorted(fixed), "results": {k: got[k] for k in (*EXPECTED, "searched")}}
