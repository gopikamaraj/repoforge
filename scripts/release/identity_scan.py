"""Does a tree name the machine it was made on? Account name (and its 8.3 short form), home path, machine name and
domain, read from this machine at run time and never written here. Looks at raw bytes, UTF-16, base64, and inside
gzip, zip and tar members. Prints counts and file names only; exit 1 on any hit.

    python scripts/release/identity_scan.py <dir or zip> [--json out.json]
"""

from __future__ import annotations

import base64
import getpass
import gzip
import io
import json
import os
import socket
import sys
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path

SKIP = {".git"}


def needles() -> dict[str, set[bytes]]:
    user = getpass.getuser()
    stem = "".join(ch for ch in user if ch.isalnum()).upper()
    found = {"account name": {user, os.environ.get("USERNAME", "")},
             "account short form": {stem[:4] + "~1"} if len(stem) > 8 else set(),
             "machine name": {socket.gethostname(), os.environ.get("COMPUTERNAME", "")},
             "domain": {os.environ.get("USERDOMAIN", ""), os.environ.get("USERDNSDOMAIN", "")}}
    out: dict[str, set[bytes]] = {}
    for kind, values in found.items():
        forms: set[bytes] = set()
        for v in {x.lower() for x in values if len(x) >= 5}:
            raw = v.encode()
            forms |= {raw, v.encode("utf-16-le")}
        out[kind] = forms
    home = str(Path.home()).lower()
    parts = home.replace("\\", "/")
    out["home path"] = {home.encode(), parts.encode(), home.replace("\\", "\\\\").encode(),
                        ("/" + parts.replace(":", "")).encode(), home.encode("utf-16-le")}
    return out


def encoded(values: set[bytes]) -> set[bytes]:
    """The stable middle of each value's base64 form, at the three alignments (case matters in base64)."""
    out: set[bytes] = set()
    for v in values:
        for shift in range(3):
            text = base64.b64encode(b"\0" * shift + v)
            core = text[4 if shift else 0:len(text) - 4]
            if len(core) >= 10:
                out.add(core)
    return out


def members(name: str, data: bytes, depth: int = 0) -> Iterator[tuple[str, bytes]]:
    yield name, data
    if depth > 3:
        return
    try:
        if data[:2] == b"\x1f\x8b":
            yield from members(name + "!gz", gzip.decompress(data), depth + 1)
        elif data[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for info in zf.infolist():
                    yield from members(f"{name}!{info.filename}", zf.read(info), depth + 1)
        elif len(data) > 262 and data[257:262] == b"ustar":
            with tarfile.open(fileobj=io.BytesIO(data)) as tf:
                for m in tf.getmembers():
                    if m.isfile():
                        yield from members(f"{name}!{m.name}", tf.extractfile(m).read(), depth + 1)  # type: ignore[union-attr]
    except (OSError, EOFError, zipfile.BadZipFile, tarfile.TarError):
        yield name + "!unreadable", b""


def files(root: Path) -> Iterator[tuple[str, bytes]]:
    if root.is_file():
        with zipfile.ZipFile(root) as zf:
            for info in zf.infolist():
                if not info.is_dir():
                    yield info.filename, zf.read(info)
        return
    long = "\\\\?\\" if os.name == "nt" else ""
    for folder, dirs, names in os.walk(long + str(root.resolve())):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for n in names:
            path = os.path.join(folder, n)
            with open(path, "rb") as fh:
                yield os.path.relpath(path, long + str(root.resolve())).replace("\\", "/"), fh.read()


def main() -> None:
    root = Path(sys.argv[1])
    plain = needles()
    coded = {k: encoded(v) for k, v in plain.items()}
    hits: dict[str, list[str]] = {k: [] for k in plain}
    count = unreadable = 0
    for name, data in files(root):
        count += 1
        for label, payload in members(name, data):
            unreadable += label.endswith("!unreadable")
            low = payload.lower() + b"\n" + label.lower().encode()
            for kind in plain:
                if any(n in low for n in plain[kind]) or any(n in payload for n in coded[kind]):
                    hits[kind].append(label)
    report = {"files": count, "unreadable_archives": unreadable,
              "values_checked": {k: len(v) for k, v in plain.items()},
              "hits": {k: sorted(set(v)) for k, v in hits.items()}}
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(report, indent=1) + "\n",
                                                                encoding="utf-8", newline="\n")
    print(f"files: {count}; unreadable archives: {unreadable}; values checked: {report['values_checked']}")
    total = 0
    for kind, found in report["hits"].items():
        total += len(found)
        print(f"{kind}: {len(found)}", *found[:10], sep="\n  ")
    raise SystemExit(1 if total else 0)


if __name__ == "__main__":
    main()
