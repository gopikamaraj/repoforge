"""Release: extract the oracle and nop plain logs again from each task's build-1 run archives, with home folders
redacted (``validate_set.redact``). The archives themselves are not changed.

Prints, per task, which plain files changed. Only the ``*-harbor-console.txt`` copies are expected to change: they
are the host-side Harbor output, which names the host's folders. The verifier files come from inside the container.

    python scripts/release/reextract_plain_logs.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("vs", ROOT / "scripts" / "release" / "validate_set.py")
VS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(VS)  # type: ignore[union-attr]


def main() -> None:
    res: dict = {}
    for f in sorted((ROOT / "evidence" / "validation").glob("results-*.json")):
        res.update(json.loads(f.read_text(encoding="utf-8")))
    unexpected = []
    for vid, r in res.items():
        out = ROOT / "evidence" / "validation" / vid
        before = {p.name: p.read_bytes() for p in out.glob("*.txt")} | {p.name: p.read_bytes() for p in out.glob("*.json")}
        made = VS.plain_logs(ROOT / r["harbor"]["build1"]["evidence"], out)
        if sorted(made) != sorted(r.get("plain_logs") or []):
            unexpected.append(f"{vid}: file list differs")
        changed = sorted(n for n, b in before.items() if (out / n).read_bytes() != b)
        bad = [n for n in changed if not n.endswith("harbor-console.txt")]
        unexpected += [f"{vid}: {n}" for n in bad]
        print(vid, "changed:", ", ".join(changed) or "none", flush=True)
    print("unexpected:", unexpected or "none")


if __name__ == "__main__":
    main()
