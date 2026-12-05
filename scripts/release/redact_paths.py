"""Final merge Stage 4.4: replace absolute home-directory prefixes with ``<HOME>`` in tracked text files under
``docs/`` and ``evidence/`` (disclosed in ``DISCLOSURE.md``).

The prefixes are the release secret scan's ``personal_path`` shapes (``scripts/release/secret_scan.py``), with
Windows short names (``NAME~1``) included: ``C:\\Users\\<name>``, ``C:/Users/<name>``, ``C:\\\\Users\\\\<name>``
(JSON-escaped), ``/c/Users/<name>``, ``/home/<name>``, ``/Users/<name>``. Only the prefix is replaced; the rest of
the path stays, so a reader still sees which file a log line meant. The account name inside pytest's temporary
folder name (``pytest-of-<name>``) becomes ``pytest-of-<USER>`` (FM-D8). Placeholder names the scan already ignores
(``Public``, ``Default``, ``runner``, ``<...>``, ``$...``) are left alone.

Binary files (anything with a NUL byte, and every ``.tar.gz``, ``.zip``, image, video or font) are not
touched. A text file that is not UTF-8 is read and written as Latin-1, so every byte other than the replaced prefix
round-trips. Files are rewritten with their bytes otherwise unchanged (line endings kept).

    python scripts/release/redact_paths.py <out.json> [--dry-run]
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_EXT = {".gz", ".tgz", ".zip", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".mov", ".pdf",
            ".woff", ".woff2", ".ttf", ".ico", ".pyc", ".olean", ".ilean", ".exe", ".bin"}
NAME = r"[A-Za-z0-9._~-]+"
PATTERNS = [
    re.compile(r"(?:[A-Za-z]:(?:\\\\|\\|/)|/[a-z]/)Users(?:\\\\|\\|/)(?!Public\b|Default\b|runner\b|<|\{|\$|USER\b|"
               r"you\b|name\b|me\b)" + NAME, re.I),
    re.compile(r"(?<![\w.])/home/(?!runner\b|user\b|<|\{|\$)[a-z0-9._-]+\b"),
    re.compile(r"(?<![\w.:])/Users/(?!Shared\b|<|\{|\$|runner\b)[A-Za-z0-9._-]+\b"),
]
MARK = "<HOME>"
# FM-D8: the OS account name also appears inside pytest's temporary folder name, after the home prefix
USER_SEGMENT = (re.compile(r"pytest-of-(?!<|root\b|runner\b)[A-Za-z0-9._~-]+"), "pytest-of-<USER>")


def tracked(prefixes: tuple[str, ...]) -> list[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", *prefixes], capture_output=True,
                         check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def redact_text(text: str) -> tuple[str, int]:
    n = 0
    for pat in PATTERNS:
        text, k = pat.subn(MARK, text)
        n += k
    text, k = USER_SEGMENT[0].subn(USER_SEGMENT[1], text)
    return text, n + k


def main() -> None:
    out = Path(sys.argv[1])
    dry = "--dry-run" in sys.argv[2:]
    per_folder: Counter[str] = Counter()
    files: Counter[str] = Counter()
    skipped_binary = 0
    for rel in tracked(("docs", "evidence")):
        p = ROOT / rel
        if not p.is_file() or p.suffix.lower() in SKIP_EXT or rel.endswith(".tar.gz"):
            skipped_binary += 1
            continue
        raw = p.read_bytes()
        enc = "utf-8"
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            if b"\x00" in raw:  # binary
                skipped_binary += 1
                continue
            enc, text = "latin-1", raw.decode("latin-1")  # a text file in a legacy encoding: every byte round-trips
        new, n = redact_text(text)
        if n:
            parts = rel.split("/")
            folder = "/".join(parts[:2]) if parts[0] == "docs" and len(parts) > 2 else parts[0]
            per_folder[folder] += n
            files[folder] += 1
            if not dry:
                p.write_bytes(new.encode(enc))
    rec = {"marker": MARK, "dry_run": dry, "replacements": sum(per_folder.values()), "files": sum(files.values()),
           "by_folder": {k: {"replacements": per_folder[k], "files": files[k]} for k in sorted(per_folder)},
           "binary_or_skipped_files": skipped_binary}
    out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
