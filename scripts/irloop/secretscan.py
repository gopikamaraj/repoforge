"""Scan everything this branch adds for secret values and endpoint details. Prints counts and file names only."""

from __future__ import annotations

import os
import re
import subprocess

from repoforge.irloop import common as K
from repoforge.irloop import llm

PATTERNS = {"access-header": r"CF-Access-Client-(Id|Secret)\W{0,4}[A-Za-z0-9._-]{16,}",
            "bearer": r"Bearer\s+[A-Za-z0-9._-]{20,}", "api-key": r"\b(sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,})",
            "private-key": r"-----BEGIN [A-Z ]*PRIVATE KEY", "access-id": r"\b[0-9a-f]{32}\.access\b"}


def secret_values() -> list[str]:
    """Through the configuration loader only; values stay in memory."""
    from repoforge.drafting.settings import load_settings

    s = load_settings(env_file=llm.env_file()).settings
    out: set[str] = set(s.secret_values().values())  # every secret field that is set, as the redactor sees it
    for v in list(out):
        if "://" in v:
            out.add(v.split("://", 1)[1].split("/")[0])  # the bare host
    names = sorted(s.secret_values())
    print("secret settings set (names only): " + ", ".join(names))
    return sorted(x for x in out if len(x) >= 8 and not re.search(r"localhost|127\.0\.0\.1", x))


def main() -> None:
    git = ["git", "-c", "core.longpaths=true"]
    names = subprocess.run([*git, "diff", "--name-only", "v1.7.2-submission"], cwd=K.ROOT, capture_output=True,
                           text=True, check=True).stdout.split("\n")
    names += subprocess.run([*git, "ls-files", "--others", "--exclude-standard"], cwd=K.ROOT, capture_output=True,
                            text=True, check=True).stdout.split("\n")
    files = sorted({n for n in names if n and (K.ROOT / n).is_file()})
    values = secret_values() if os.environ.get("REPOFORGE_ENV_FILE") else []
    hits: list[str] = []
    for n in files:
        text = (K.ROOT / n).read_text(encoding="utf-8", errors="replace")
        hits += [f"{n}: {label}" for label, p in PATTERNS.items() if re.search(p, text)]
        hits += [f"{n}: configured value" for v in values if v in text]
    envs = [n for n in files if re.search(r"(^|/)\.env($|\.)", n)]
    print(f"files scanned: {len(files)}")
    print(f"configured values compared: {len(values)}")
    print(f".env files among them: {len(envs)}")
    print(f"hits: {len(hits)}")
    for h in hits:
        print("  " + h)


if __name__ == "__main__":
    main()
