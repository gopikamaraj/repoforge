"""Release Stage 5.3: verify the submission ZIP against the git ref it was archived from.

Checks: the archive opens and every member's CRC is right (``testzip``); its file list equals ``git ls-tree -r <ref>``
(under the ``repoforge/`` prefix); every file's bytes equal the blob ``git archive`` would write; no file is over
50 MB; no cache or environment folder is present (``__pycache__``, ``.venv``, ``node_modules``, ``.lake``,
``.pytest_cache``, ``.mypy_cache``, ``.ruff_cache``, ``.hypothesis``) and no ``.env`` file. Prints the size and
SHA-256, and writes a JSON record.

    python scripts/release/verify_zip.py <zip> <ref> <out.json>
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

PREFIX = "repoforge/"
CACHES = {"__pycache__", ".venv", "node_modules", ".lake", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".hypothesis"}
LIMIT = 50 * 1024 * 1024


def main() -> None:
    zpath, ref, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    tree = subprocess.run(["git", "ls-tree", "-r", "-z", "--format=%(objectmode) %(objectname) %(path)", ref],
                          capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    blobs = {}
    for line in filter(None, tree):
        mode, oid, path = line.split(" ", 2)
        if mode != "160000":
            blobs[path] = oid
    problems: list[str] = []
    with zipfile.ZipFile(zpath) as zf:
        bad = zf.testzip()
        if bad:
            problems.append(f"CRC error in {bad}")
        members = {i.filename[len(PREFIX):]: i for i in zf.infolist() if not i.is_dir()}
        if any(not i.filename.startswith(PREFIX) for i in zf.infolist()):
            problems.append("a member outside the repoforge/ prefix")
        missing = sorted(set(blobs) - set(members))
        extra = sorted(set(members) - set(blobs))
        problems += [f"missing from zip: {p}" for p in missing[:20]] + [f"not in {ref}: {p}" for p in extra[:20]]
        # bytes: compare with what `git archive` writes (attributes applied) via a streamed archive of the same ref
        arch = subprocess.run(["git", "archive", "--format=zip", f"--prefix={PREFIX}", ref], capture_output=True,
                              check=True).stdout
        ref_zip = zipfile.ZipFile(__import__("io").BytesIO(arch))
        ref_crc = {i.filename[len(PREFIX):]: (i.CRC, i.file_size) for i in ref_zip.infolist() if not i.is_dir()}
        differ = [p for p, i in members.items() if ref_crc.get(p) != (i.CRC, i.file_size)]
        problems += [f"content differs from git archive: {p}" for p in differ[:20]]
        big = [p for p, i in members.items() if i.file_size > LIMIT]
        problems += [f"over 50 MB: {p}" for p in big]
        cache = [p for p in members if CACHES & set(p.split("/"))]
        problems += [f"cache or environment folder: {p}" for p in cache[:20]]
        envf = [p for p in members if p.split("/")[-1] == ".env"]
        problems += [f".env file: {p}" for p in envf]
        total = sum(i.file_size for i in members.values())
    rec = {"zip": zpath.as_posix(), "ref": ref, "commit": subprocess.run(["git", "rev-parse", ref + "^{commit}"],
           capture_output=True, text=True).stdout.strip(), "sha256": sha, "zip_bytes": zpath.stat().st_size,
           "files": len(members), "uncompressed_bytes": total, "largest": max((i.file_size, p) for p, i in members.items()),
           "problems": problems}
    out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rec, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
