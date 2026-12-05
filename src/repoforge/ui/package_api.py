"""Read-only route ``/api/p/package``: the five parts of a shipped package, each with its path and SHA-256.

Everything is read from ``tasks/<set>/<package>/`` (frozen since v1.6) through ``sources.py``; nothing is written or
run here. The reward rule and the test lists use the package's own ``tests/score.py`` definitions: a *guard* test is a
feature-file test listed in ``feature_tests.txt`` but not in ``fail_to_pass.json``; the *regression* tests are the
pass-to-pass entries that are the target repository's own tests (``regression_baseline.txt``).
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from functools import lru_cache
from typing import Any

from repoforge.ui import sources

MANIFEST = "tasks/MANIFEST.json"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@lru_cache(maxsize=1)
def manifest_rows() -> tuple[dict[str, Any], ...]:
    data = sources.read_json(MANIFEST) or {}
    return tuple(data.get("tasks", []))


def resolve(ident: str) -> dict[str, Any]:
    """The manifest row for a UI id (the package folder name) or a manifest id (``max-uses``)."""
    ident = (ident or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", ident):
        raise ValueError("bad task id")
    for r in manifest_rows():
        base = str(r["path"]).rsplit("/", 1)[-1]
        if ident in (r["id"], base):
            return r
    raise KeyError("no such package")


def package_dir(row: dict[str, Any]) -> str:
    return str(row["path"])


def _files(base: str, sub: str) -> list[dict[str, Any]]:
    out = []
    prefix = f"{base}/{sub}/" if sub else f"{base}/"
    for p in sources.tree(None, f"{base}/{sub}" if sub else base):
        if not p.startswith(prefix):
            continue
        rel = p[len(base) + 1:]
        b = sources.read_bytes(p) or b""
        out.append({"path": rel, "sha256": _sha(b), "bytes": len(b)})
    return out


def tree_sha(files: list[dict[str, Any]]) -> str:
    """SHA-256 over ``<path>\\0<file sha256>\\n`` lines of the sorted files: one hash for a folder."""
    h = hashlib.sha256()
    for f in sorted(files, key=lambda x: x["path"]):
        h.update(f["path"].encode() + b"\0" + f["sha256"].encode() + b"\n")
    return h.hexdigest()


def _lines(text: str | None) -> list[str]:
    return [x.strip() for x in (text or "").splitlines() if x.strip()]


def split_tests(tests: dict[str, Any]) -> dict[str, Any]:
    """The feature, guard and regression lists, by the rule of ``tests/score.py``."""
    f2p = list(tests["fail_to_pass"])
    feature = list(tests["feature_tests"])
    guards = sorted(set(feature) - set(f2p))
    regression = list(tests["regression_baseline"])
    groups: dict[str, list[str]] = {}
    for tid in regression:
        mod = tid.split("::", 1)[0]
        groups.setdefault(mod, []).append(tid.split("::", 1)[1] if "::" in tid else tid)
    return {
        "feature": f2p, "guards": guards, "regression_count": len(regression),
        "groups": [{"module": m, "file": m.replace(".", "/") + ".py", "count": len(v), "tests": v}
                   for m, v in sorted(groups.items())],
    }


def load_tests(base: str) -> dict[str, Any]:
    f2p = sources.read_json(f"{base}/tests/fail_to_pass.json") or []
    feat = _lines(sources.read_text(f"{base}/tests/feature_tests.txt"))
    reg = _lines(sources.read_text(f"{base}/tests/regression_baseline.txt"))
    return {"fail_to_pass": f2p, "feature_tests": feat, "regression_baseline": reg}


def wrong_solutions(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Wrong solutions from the contract (id, path, what it breaks, the node it changes, the tests it must fail)."""
    build = sources.read_json(f"{package_dir(row)}/repoforge-build.json") or {}
    cdir = build.get("contract_dir") or row.get("contract") or ""
    text = sources.read_text(f"{cdir}/contract.toml") if cdir else None
    if text is None:
        return []
    out = []
    for w in tomllib.loads(text).get("wrong_patches", []):
        m = re.search(r"node ([A-Za-z0-9_.-]+)", w.get("breaks", ""))
        diff = sources.read_text(f"{cdir}/{w['path']}") or ""
        out.append({"id": w["id"], "path": f"{cdir}/{w['path']}", "breaks": w.get("breaks", ""),
                    "node": m.group(1) if m else None, "expect_failing": list(w.get("expect_failing", [])),
                    "sha256": _sha(diff.encode()), "diff": diff})
    return out


_HL = ("base_commit", "license", "repo_license", "repo_url", "repo_tag", "task_type", "tags", "factory_version",
       "contract_sha256", "adapter", "base_image", "repoforge_snapshot_id", "feature_tests", "regression_tests",
       "public_prior_attempt")


def package(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG001
    row = resolve(q.get("id", ""))
    base = package_dir(row)
    build = sources.read_json(f"{base}/repoforge-build.json") or {}
    recorded = build.get("files", {})
    files = {k: _files(base, k) for k in ("solution", "tests", "environment")}
    for k, lst in files.items():
        for f in lst:
            f["in_build_record"] = recorded.get(f["path"]) == f["sha256"]

    def one(rel: str) -> dict[str, Any]:
        b = sources.read_bytes(f"{base}/{rel}") or b""
        return {"path": rel, "sha256": _sha(b), "bytes": len(b), "in_build_record": recorded.get(rel) == _sha(b),
                "text": b.decode("utf-8", errors="replace").replace("\r\n", "\n")}

    toml_part = one("task.toml")
    meta = tomllib.loads(toml_part["text"]) if toml_part["text"] else {}
    md = meta.get("metadata", {})
    tests = load_tests(base)
    sp = split_tests(tests)
    prov = {"tier": row.get("tier"), "origin": row.get("origin"), "spec_sha256": row.get("spec_sha256"),
            "contract_sha256": row.get("contract_sha256"), "set": row.get("set")}
    patch = one("solution/patch.diff")
    return {
        "id": str(row["path"]).rsplit("/", 1)[-1],  # the package folder name is the UI id
        "manifest_id": row["id"], "has_spec": bool(row.get("spec_sha256")), "path": base, "counted": bool(row.get("counted")), "tier": row.get("tier"),
        "package_sha256": row.get("package_sha256"), "task_name": row.get("task_name"),
        "instruction": one("instruction.md"),
        "solution": {"path": f"{base}/solution/", "tree_sha256": tree_sha(files["solution"]), "files": files["solution"],
                     "diff": patch["text"], "solve_sh": one("solution/solve.sh")["text"]},
        "tests": {"path": f"{base}/tests/", "tree_sha256": tree_sha(files["tests"]), "files": files["tests"],
                  "test_sh": one("tests/test.sh"), "score_py": one("tests/score.py")["sha256"],
                  "feature": sp["feature"], "guards": sp["guards"], "regression_count": sp["regression_count"],
                  "groups": sp["groups"], "pass_to_pass_total": len(sp["guards"]) + sp["regression_count"]},
        "environment": {"path": f"{base}/environment/", "tree_sha256": tree_sha(files["environment"]),
                        "files": files["environment"], "dockerfile": one("environment/Dockerfile")},
        "task_toml": {**toml_part, "highlight": {k: md.get(k) for k in _HL if k in md}, "provenance": prov},
        "wrong_solutions": [{k: v for k, v in w.items() if k != "diff"} for w in wrong_solutions(row)],
        "files_checked_against_build_record": all(f["in_build_record"] for lst in files.values() for f in lst),
    }


def packages(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG001
    return {"packages": [{"id": str(r["path"]).rsplit("/", 1)[-1], "manifest_id": r["id"], "tier": r.get("tier"),
                          "counted": bool(r.get("counted")), "package_sha256": r.get("package_sha256")}
            for r in manifest_rows()]}


GET_ROUTES = {"p/package": package, "p/packages": packages}
__all__ = ["GET_ROUTES", "package", "packages", "resolve", "split_tests", "tree_sha", "wrong_solutions", "load_tests"]
