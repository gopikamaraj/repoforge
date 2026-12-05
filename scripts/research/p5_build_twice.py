"""Phase 5 Stage 4: build a contract's package twice and prove the two builds are the same task.

``repoforge task build <contract> --out <dir>`` runs twice into two folders. Three proofs (P5-D16):

(a) **package files**: every file of the package is byte-identical (SHA-256); ``repoforge-build.json`` is equal once
    only its volatile fields are removed (``VOLATILE``: build id and time, the contract's absolute path, log folders,
    timings and the two Docker image ids, which hash the image config and so its creation time).
(b) **image file trees**: each image (env and verifier) is exported right after its build (``docker create`` +
    ``docker export``, read as a tar stream); every entry's path, type and content hash (regular files: SHA-256 of the
    bytes; links: the target) is listed, and the sorted list is hashed. Timestamps, owners and modes are not compared.
    Entries that differ are listed by path.
(c) **Harbor verdicts**: ``repoforge task validate`` runs on both packages; the verdict and every run's reward must be
    equal.

Layer digests (``RootFS.Layers``) are recorded as extra information only.

Usage: python scripts/research/p5_build_twice.py <out.json> [--no-validate] <contract dir> [<contract dir> ...]
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RF = ROOT / ".venv" / "Scripts" / "repoforge.exe"
CLONE = ROOT / "workspace" / "click-full"
VOLATILE = ["build_id", "built_at", "contract_dir", "calibration.image_build_seconds", "calibration.runs.*.logs",
            "calibration.runs.*.seconds", "calibration.env_image_id", "calibration.verifier_image_id"]
IMAGES = ["env_image_id", "verifier_image_id"]


def export_tree(image: str) -> dict:
    """(b): the image's file tree by content: {path: "f <sha256>" | "l <target>" | "d" | other type} and its hash."""
    import tarfile

    cid = subprocess.run(["docker", "create", image], capture_output=True, text=True, check=True).stdout.strip()
    entries: dict[str, str] = {}
    try:
        proc = subprocess.Popen(["docker", "export", cid], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=proc.stdout, mode="r|") as tf:
            for m in tf:
                name = m.name.lstrip("./")
                if m.isreg():
                    h = hashlib.sha256()
                    fh = tf.extractfile(m)
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                    entries[name] = "f " + h.hexdigest()
                elif m.issym() or m.islnk():
                    entries[name] = "l " + m.linkname
                elif m.isdir():
                    entries[name] = "d"
                else:
                    entries[name] = "t" + repr(m.type)
        proc.wait()
    finally:
        subprocess.run(["docker", "rm", "-f", cid], capture_output=True)
    listing = "\n".join(f"{k} {v}" for k, v in sorted(entries.items()))
    return {"entries": len(entries), "sha256": hashlib.sha256(listing.encode()).hexdigest(), "_entries": entries}


def validate(pkg: Path, ev: Path) -> dict:
    """(c): the Harbor matrix on one package; the verdict and each run's reward."""
    proc = subprocess.run([str(RF), "task", "validate", str(pkg), "--evidence-dir", str(ev), "--json"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    vj = sorted(ev.rglob("validation.json"))
    d = json.loads(vj[-1].read_text(encoding="utf-8")) if vj else {}
    runs = {(r.get("label") or r.get("name")): r.get("reward") for r in d.get("runs") or []}
    return {"exit": proc.returncode, "verdict": d.get("verdict"), "runs": runs,
            "evidence": vj[-1].parent.as_posix() if vj else None}


def inspect(build_json: Path) -> dict:
    """Creation time and layer digests of the build's images (by id, right after the build)."""
    cal = json.loads(build_json.read_text(encoding="utf-8")).get("calibration") or {}
    out: dict = {}
    for k in IMAGES:
        iid = cal.get(k)
        if not iid:
            continue
        proc = subprocess.run(["docker", "image", "inspect", iid, "--format", "{{json .}}"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        d = json.loads(proc.stdout) if proc.returncode == 0 else {}
        out[k] = {"id": iid, "created": d.get("Created"), "layers": (d.get("RootFS") or {}).get("Layers"),
                  "tree": export_tree(iid)}
    return out


def drop(d: dict, path: list[str]) -> None:
    if not isinstance(d, dict) or not path:
        return
    head, rest = path[0], path[1:]
    keys = list(d) if head == "*" else [head] if head in d else []
    for k in keys:
        if rest:
            drop(d[k], rest)
        else:
            d.pop(k, None)


def stable(build_json: Path) -> dict:
    d = json.loads(build_json.read_text(encoding="utf-8"))
    for v in VOLATILE:
        drop(d, v.split("."))
    return d


def files_of(pkg: Path) -> dict[str, str]:
    return {p.relative_to(pkg).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(pkg.rglob("*")) if p.is_file() and p.name != "repoforge-build.json"}


def build(contract: Path, out: Path) -> Path:
    proc = subprocess.run([str(RF), "task", "build", str(contract), "--out", str(out), "--clone", str(CLONE)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"build failed for {contract}: {(proc.stdout + proc.stderr)[-800:]}")
    pkgs = [p for p in out.iterdir() if (p / "repoforge-build.json").is_file()]
    return pkgs[0]


def main() -> None:
    args = sys.argv[2:]
    do_validate = "--no-validate" not in args
    args = [a for a in args if a != "--no-validate"]
    report: dict = {"volatile_fields": VOLATILE,
                    "compared": ["(a) package files, and build json minus the volatile fields",
                                 "(b) image file trees by content",
                                 "(c) Harbor verdicts" if do_validate else "(c) not run"],
                    "contracts": {}}
    for c in args:
        contract = Path(c)
        tmp = Path(tempfile.mkdtemp(prefix="p5-build-twice-"))
        a = build(contract, tmp / "a")
        ia = inspect(a / "repoforge-build.json")
        b = build(contract, tmp / "b")
        ib = inspect(b / "repoforge-build.json")
        fa, fb = files_of(a), files_of(b)
        sa, sb = stable(a / "repoforge-build.json"), stable(b / "repoforge-build.json")
        diff_files = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
        diff_json = sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))
        tree = hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(fa.items())).encode()).hexdigest()
        tree_b = hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(fb.items())).encode()).hexdigest()
        images: dict = {}
        for k in IMAGES:
            ta, tb = (ia.get(k) or {}).get("tree") or {}, (ib.get(k) or {}).get("tree") or {}
            ea, eb = ta.get("_entries") or {}, tb.get("_entries") or {}
            differ = sorted(x for x in set(ea) | set(eb) if ea.get(x) != eb.get(x))
            images[k] = {"entries": [ta.get("entries"), tb.get("entries")],
                         "tree_sha256": [ta.get("sha256"), tb.get("sha256")],
                         "identical": bool(ea) and not differ, "n_differ": len(differ), "differ": differ[:200],
                         "extra_layers_identical": (ia.get(k) or {}).get("layers") == (ib.get(k) or {}).get("layers"),
                         "extra_ids": [(ia.get(k) or {}).get("id"), (ib.get(k) or {}).get("id")]}
        val: dict = {}
        if do_validate:
            va, vb = validate(a, tmp / "val-a"), validate(b, tmp / "val-b")
            val = {"build1": va, "build2": vb, "same": va["verdict"] == vb["verdict"] and va["runs"] == vb["runs"]}
        row = {"package": a.name, "files": len(fa), "tree_sha256_build1": tree, "tree_sha256_build2": tree_b,
               "a_files_differ": diff_files, "a_build_json_fields_differ": diff_json,
               "b_images": images, "c_harbor": val or "not run",
               "identical": (not diff_files and not diff_json and all(v["identical"] for v in images.values())
                             and (not do_validate or val["same"]))}
        report["contracts"][contract.name] = row
        cv = f"c: {val['build1']['verdict']}/{val['build2']['verdict']} same={val['same']}" if val else "c: -"
        print(contract.name, "SAME" if row["identical"] else "DIFFERS",
              f"a: files={len(diff_files)} json={diff_json};",
              "b: " + " ".join(f"{k}={v['n_differ']}" for k, v in images.items()) + ";", cv, tree[:16], flush=True)
        Path(sys.argv[1]).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                     newline="\n")


if __name__ == "__main__":
    main()
