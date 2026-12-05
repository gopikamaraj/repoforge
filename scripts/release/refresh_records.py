"""Release: refresh the build record of packages validated before the portable-path fix (commit cd287ec).

Those packages' ``repoforge-build.json`` holds absolute paths (``contract_dir``, calibration ``logs``), which name
the user's home folder. For each one: ``repoforge task build`` again into a temporary folder, then require every
package file except ``repoforge-build.json`` to be byte-identical to the shipped (validated) package. Only then is the
shipped build record replaced by the new one; the package files Harbor validated are untouched. Anything else is
reported and nothing is replaced.

    python scripts/release/refresh_records.py <out.json> <package dir> [<package dir> ...]
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p5bt", ROOT / "scripts" / "research" / "p5_build_twice.py")
BT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BT)  # type: ignore[union-attr]


def main() -> None:
    out = Path(sys.argv[1])
    rows = {}
    for p in sys.argv[2:]:
        pkg = ROOT / p
        rec = json.loads((pkg / "repoforge-build.json").read_text(encoding="utf-8"))
        contract = Path(rec["contract_dir"])
        if contract.is_absolute():
            contract = contract.relative_to(ROOT)
        tmp = Path(tempfile.mkdtemp(prefix="release-records-"))
        try:
            new = BT.build(contract, tmp)
        except RuntimeError as exc:
            rows[p] = {"replaced": False, "why": f"build failed: {str(exc)[-300:]}"}
            continue
        fa, fb = BT.files_of(pkg), BT.files_of(new)
        differ = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
        sa, sb = BT.stable(pkg / "repoforge-build.json"), BT.stable(new / "repoforge-build.json")
        jd = sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))
        ok = not differ and not jd
        if ok:
            shutil.copyfile(new / "repoforge-build.json", pkg / "repoforge-build.json")
        rows[p] = {"replaced": ok, "files_differ": differ, "build_json_fields_differ": jd,
                   "contract_dir_now": json.loads((pkg / "repoforge-build.json").read_text(encoding="utf-8"))["contract_dir"]}
        shutil.rmtree(tmp, ignore_errors=True)
        print(p, "replaced" if ok else f"KEPT (files {differ}, json {jd})", flush=True)
    out.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
