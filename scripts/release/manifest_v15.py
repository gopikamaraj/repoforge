"""v1.5: ``tasks/MANIFEST.json`` for all 34 shipped packages (23 from v1.3 + 11 variety), with the fields the submission states.

The 23 rows keep the fields and hashes that ``manifest.py`` wrote (``package_sha256`` is recomputed and must equal the
recorded value); each row gains: ``counted``, ``repo_name``, ``task_type``, ``family`` (from ``docs/variation/VARIATION_CARDS.md``,
which ``repoforge variation cards`` generates), ``provenance`` (spec / bindings / tests / instruction / reference / wrong
patches, from the contract), ``lean`` (``certified`` / ``partial`` / ``uncertified`` / ``none``) with a note, and the nearest
strict-gate score (``set-selection.json`` for the 23, ``tasks/variety/set.json`` for the 11).

    python scripts/release/manifest_v15.py
"""

from __future__ import annotations

import importlib.util
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_s = importlib.util.spec_from_file_location("manifest", ROOT / "scripts" / "release" / "manifest.py")
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)  # type: ignore[union-attr]

# Lean status of the variety tasks: docs/research/variety/VARIETY_RESULTS.md (the table "Wrong solutions ... Lean").
VARIETY_LEAN = {
    "bug-01-era-prom": ("uncertified", "`prompt` attribute outside the model"),
    "bug-02-1b0e19f5": ("uncertified", "target era other than the pin"),
    "bug-03-1c20dc6e": ("uncertified", "shared destination outside the model"),
    "bug-04-era-flag": ("partial", "original cases 22/22, rows 40/40; mutant uncertified"),
    "bug-05-607316f9": ("uncertified", "target era other than the pin"),
    "bug-06-0f71fe77": ("uncertified", "target era other than the pin"),
    "bug-07-06847da9": ("partial", "original cases 13/13, rows 40/40; mutant uncertified"),
    "zod-trim-value-min-size-value-regex": ("certified", "click task's certificate reused unchanged (67 of 67 checked)"),
    "zod-key-value": ("certified", "click task's certificate reused unchanged (71 of 71 checked)"),
    "zod-together-with": ("certified", "original spec certified here (cases 20/20, guards 3/3, mutants 3/3)"),
    "zod-duration": ("uncertified", "none: the click task is uncertified"),
}


def cards() -> dict[str, dict]:
    out = {}
    for line in (ROOT / "docs" / "variation" / "VARIATION_CARDS.md").read_text(encoding="utf-8").splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) >= 6 and c[0].startswith("`") and c[1] in ("yes", "no"):
            out[c[0].strip("`")] = {"repo_name": c[2], "task_type": c[3], "family": re.sub(r" \(declared\)$", "", c[5])}
    return out


def prov(contract: Path) -> dict:
    ct = tomllib.loads((contract / "contract.toml").read_text(encoding="utf-8"))
    ext = (ct.get("extensions") or {}).get("repoforge_ir") or {}
    keys = ("spec_provenance", "binding_provenance", "tests_provenance", "instruction_provenance", "reference_provenance",
            "wrong_patches_provenance")
    return {k: ext[k] for k in keys if k in ext}


def main() -> None:
    old = {t["id"]: t for t in json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))["tasks"]}
    walk = {w["contract"]: w for w in json.loads((ROOT / "docs" / "release" / "set-selection.json")
                                                 .read_text(encoding="utf-8"))["walk"]}
    lean = {t["task"]: t for t in json.loads((ROOT / "lean" / "certificates" / "summary.json")
                                             .read_text(encoding="utf-8"))["tasks"]}
    card = cards()
    items = [dict(x, set="v1.3") for x in json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))]
    # v1.6: the variety packages are gone from tasks/ (bugfix removed; zod moved to examples/portability/zod).
    rows, problems = [], []
    for it in items:
        r = M_row(it)
        base = old.get(it["id"])
        if base and base["package_sha256"] != r["package_sha256"]:
            problems.append(f"{it['id']}: package hash changed since the v1.3 manifest")
        cdir = ROOT / it["contract"]
        r["counted"] = bool(it["counted"])
        r["set"] = it["set"]
        cd = card.get(it["id"]) or card.get(it["task"]) or {}
        r.update(repo_name=cd.get("repo_name") or ("zod" if it["id"].startswith("zod-") else "click"),
                 task_type=cd.get("task_type"), family=cd.get("family"), provenance=prov(cdir))
        if it["set"] == "variety":
            st, note = VARIETY_LEAN[it["id"]]
            g = it.get("strict_gate") or {}
            r["nearest_strict_gate"] = {"task": g.get("nearest"), "s_site": g.get("s_site")}
        else:
            lt = lean.get(it["task"]) if (cdir / "spec.ir.yaml").is_file() else None
            st, note = ("none", "no IR spec") if lt is None else (
                lt["status"], f"cases {lt['cases']['certified']}/{lt['cases']['total']}, "
                              f"mutants {lt['mutants']['certified']}/{lt['mutants']['total']}")
            n = (walk[it["contract"].removeprefix("contracts/")] or {}).get("nearest_in_set") or {}
            r["nearest_strict_gate"] = {"task": n.get("task"), "s_site": n.get("s_site")}
        r["lean"] = {"status": st, "note": note}
        if not r["task_type"]:
            problems.append(f"{it['id']}: no card (type/family)")
        rows.append(r)
    out = {"tasks": rows, "count": len(rows), "counted": sum(r["counted"] for r in rows),
           "package_sha256": "sha256 of sorted '<path> <sha256>' lines of every package file except repoforge-build.json"}
    Path(ROOT / "tasks" / "MANIFEST.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(rows), "rows,", out["counted"], "counted; problems:", problems or "none")
    if problems:
        raise SystemExit(1)


def M_row(it: dict) -> dict:
    pkg = ROOT / it["package"]
    tt = tomllib.loads((pkg / "task.toml").read_text(encoding="utf-8"))
    md = tt.get("metadata", {})
    ct = tomllib.loads((ROOT / it["contract"] / "contract.toml").read_text(encoding="utf-8"))
    sha = md.get("repo_commit", "")
    assert re.fullmatch(r"[0-9a-f]{40}", sha), (it["id"], sha)
    assert sha == ct["repo"]["commit"] and md.get("repo_tag") == ct["repo"]["tag"], it["id"]
    spec = ROOT / it["contract"] / "spec.ir.yaml"
    import hashlib
    return {"id": it["id"], "tier": it["tier"], "origin": it.get("origin", it["tier"]), "path": it["package"],
            "contract": it["contract"], "repo": md.get("repo_url"), "tag": md.get("repo_tag"), "commit": sha,
            "spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest() if spec.is_file() else None,
            "contract_sha256": md.get("contract_sha256"), "package_sha256": M.tree(pkg),
            "task_name": tt.get("task", {}).get("name")}


if __name__ == "__main__":
    main()
