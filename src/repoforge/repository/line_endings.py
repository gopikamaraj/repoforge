"""A target checkout must have the line endings the repository stores.

With ``core.autocrlf=true`` (the Git for Windows default) a clone's files are rewritten to CRLF; patches then fail to
apply and rebuilt references differ in every line. ``git -c core.autocrlf=false clone`` does not keep the setting, so
the clone command is ``git clone -c core.autocrlf=false``, which writes it into the clone's own config.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from repoforge.core.exceptions import EXIT_ENVIRONMENT, RepoForgeError


class CrlfCheckoutError(RepoForgeError):
    code = "CHECKOUT_HAS_CRLF"
    exit_code = EXIT_ENVIRONMENT


def crlf_files(checkout: Path) -> list[str]:
    """Tracked files stored with LF but checked out with CRLF (files a repository itself keeps as CRLF are fine)."""
    proc = subprocess.run(["git", "-C", str(checkout), "ls-files", "--eol", "-z"], capture_output=True, check=False)
    if proc.returncode != 0:
        return []  # not a git checkout: the caller's own checks report that
    out = []
    for record in proc.stdout.decode("utf-8", "replace").split("\0"):
        info, _, path = record.partition("\t")
        fields = info.split()
        if len(fields) >= 2 and fields[0] == "i/lf" and fields[1] in ("w/crlf", "w/mixed") and "eol=crlf" not in info:
            out.append(path)
    return out


def require_lf_checkout(checkout: Path) -> None:
    bad = crlf_files(Path(checkout))
    if bad:
        raise CrlfCheckoutError(
            f"{checkout} has CRLF line endings in {len(bad)} tracked file(s), e.g. {', '.join(bad[:3])}. Delete it and "
            "clone again with: git clone -c core.autocrlf=false <url> <dir>", checkout=str(checkout), total=len(bad))
