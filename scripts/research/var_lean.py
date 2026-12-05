"""Lean certificates for this run's tasks (kernel-checked; ``repoforge.lean``).

    python scripts/research/var_lean.py reuse  <out.json>     # tasks that share a spec with an existing task
    python scripts/research/var_lean.py certify <out.json> [<contract dir> ...]

``reuse`` (the one-spec-two-repositories claim): for each new contract whose ``spec.ir.yaml`` is byte-identical to an
existing contract's, the certificate files (manifest and Lean module) are that task's, unchanged: their SHA-256 are
recorded for both, the module is regenerated from the **new** contract's copy of the spec (with the existing task's
case table, from which the certificate was made) and compared byte for byte with the committed module, and the new
task's wrong patches are matched against the certified mutants. Nothing under ``lean/`` is written.

``certify``: certifies a task's specs into ``docs/research/variety/evidence/04-lean/<task>/`` (the committed
certificates are not touched). A bugfix task: the original spec (with the injected mutant, where the mutation
operator is one Lean's generator knows) and the mutant spec. A task whose shared spec has no certificate: the spec.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tomllib
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from repoforge.ir import load_feature  # noqa: E402
from repoforge.lean import certify as C  # noqa: E402
from repoforge.lean import spec_to_lean as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "research" / "variety" / "evidence" / "04-lean"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, data) -> None:  # noqa: ANN001
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def contract(cdir: Path) -> dict:
    return tomllib.loads((cdir / "contract.toml").read_text(encoding="utf-8"))


def wrong_ids(cdir: Path) -> list[str]:
    return [w["id"] for w in contract(cdir).get("wrong_patches", [])]


def existing_with_spec(digest: str) -> Path | None:
    for group in ("research-ir", "click/specgen"):
        for spec in sorted((ROOT / "contracts" / group).glob("*/spec.ir.yaml")):
            if sha(spec) == digest:
                return spec.parent
    return None


def reuse(argv: list[str]) -> int:
    rows = []
    for new in sorted((ROOT / "contracts" / "zod").glob("*")):
        spec = new / "spec.ir.yaml"
        old = existing_with_spec(sha(spec))
        row: dict = {"new_contract": new.relative_to(ROOT).as_posix(), "spec_sha256": sha(spec),
                     "existing_contract": old.relative_to(ROOT).as_posix() if old else None}
        manifest = ROOT / "lean" / "certificates" / f"{new.name}.json"
        if old is None or not manifest.is_file():
            row["status"] = "no existing certificate"
            rows.append(row)
            continue
        man = json.loads(manifest.read_text(encoding="utf-8"))
        if not man.get("module"):
            row["status"] = "existing task is uncertified"
            rows.append(row)
            continue
        module = C.TASKS_DIR / f"{man['module'].rsplit('.', 1)[-1]}.lean"
        ts = C.contract_task(old.relative_to(ROOT).as_posix())
        killing, source = C.killing_evidence(ts)
        g = S.generate(ts.task, spec, (ROOT / ts.tests).read_text(encoding="utf-8"), ts.shipped, killing,
                       killing_source="; ".join(f"{k}: {v}" for k, v in sorted(source.items())))
        certified = {c["id"] for c in man["certificates"] if c["kind"] == "mutant" and c["checked"]}
        covered = {w: f"m_{S.ident_of(w)}_differs" in certified for w in wrong_ids(new)}
        row.update(
            status="reused unchanged",
            certificate_manifest=manifest.relative_to(ROOT).as_posix(), certificate_manifest_sha256=sha(manifest),
            lean_module=module.relative_to(ROOT).as_posix(), lean_module_sha256=sha(module),
            manifest_names_spec=man["spec"], manifest_spec_sha256=sha(ROOT / man["spec"]),
            same_spec_bytes=sha(ROOT / man["spec"]) == sha(spec),
            # the generator's one header comment names the spec file it read; every other byte must be equal
            module_regenerated_from_new_copy_identical=g.lean.encode() == module.read_bytes(),
            module_regenerated_lines_differing=sum(a != b for a, b in zip_longest(
                g.lean.splitlines(), module.read_text(encoding="utf-8").splitlines())),
            module_identical_apart_from_spec_path=g.lean.replace(
                spec.as_posix(), ts.spec.as_posix()).replace(
                spec.relative_to(ROOT).as_posix(), ts.spec.as_posix()) == module.read_text(encoding="utf-8"),
            certificates=len(man["certificates"]),
            certificates_checked=sum(1 for c in man["certificates"] if c["checked"]),
            new_task_wrong_patches_certified=covered)
        rows.append(row)
    save(Path(argv[0]), {"rows": rows})
    for r in rows:
        print(r["new_contract"], r["status"], r.get("module_identical_apart_from_spec_path"),
              r.get("module_regenerated_lines_differing"),
              r.get("new_task_wrong_patches_certified"))
    return 0


def certify_one(task: str, spec: Path, tests: str, wrong: list[str], out: Path) -> dict:
    try:  # a repository-relative spec path: the manifest records it, and it must not hold a home folder
        res = C.certify_into(task, spec.resolve().relative_to(ROOT), tests, wrong, None, out)
    except Exception as exc:  # noqa: BLE001 - a spec or case outside the model is a result, not a failure
        return {"status": "uncertified", "why": f"{type(exc).__name__}: {exc}"[:600]}
    man_path = out / "manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8")) if man_path.is_file() else {}
    certs = man.get("certificates") or []
    count = {}
    for c in certs:
        key = c["kind"]
        count.setdefault(key, [0, 0])
        count[key][0] += bool(c.get("checked"))
        count[key][1] += 1
    return {**{k: v for k, v in res.items() if k not in ("failed", "errors", "manifest")},
            "failed": res.get("failed", [])[:10], "errors": res.get("errors", [])[:5],
            "checked_by_kind": {k: f"{a}/{b}" for k, (a, b) in sorted(count.items())},
            "wrong_requested": wrong,
            "manifest": man_path.relative_to(ROOT).as_posix() if man_path.is_file() else None}


def certify(argv: list[str]) -> int:
    from var_bugfix import tests_of

    out_json, targets = Path(argv[0]), argv[1:]
    report = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else {}
    for target in targets:
        cdir = (ROOT / target).resolve()
        data = contract(cdir)
        ext = data.get("extensions", {})
        name = data["task"]["id"]
        if "repoforge_bug" in ext:
            original = load_feature(cdir / "spec.ir.yaml")
            mutant = load_feature(cdir / "mutant.ir.yaml")
            mutant_id = ext["repoforge_bug"]["mutant_id"]
            wrong = [mutant_id] if mutant_id.startswith("m") else []
            row = {"original": certify_one(f"{name}-original", cdir / "spec.ir.yaml",
                                           (cdir / "test_feature.py").read_text(encoding="utf-8"), wrong,
                                           EV / name / "original"),
                   "mutant": certify_one(f"{name}-mutant", cdir / "mutant.ir.yaml", tests_of(mutant), [],
                                         EV / name / "mutant"),
                   "mutant_id": mutant_id, "original_feature": original.id}
        else:
            old = existing_with_spec(sha(cdir / "spec.ir.yaml"))
            if old is None or not (old / "test_feature.py").is_file():
                row = {"original": {"status": "uncertified", "why": "no case table for this spec"}}
            else:
                row = {"original": certify_one(f"{name}-zod", cdir / "spec.ir.yaml",
                                               (old / "test_feature.py").read_text(encoding="utf-8"), wrong_ids(cdir),
                                               EV / name / "original")}
        report[name] = row
        save(out_json, report)
        print(name, {k: v.get("status") for k, v in row.items() if isinstance(v, dict)},
              {k: v.get("checked_by_kind") for k, v in row.items() if isinstance(v, dict)}, flush=True)
    return 0


if __name__ == "__main__":
    command = {"reuse": reuse, "certify": certify}[sys.argv[1]]
    raise SystemExit(command(sys.argv[2:]))
