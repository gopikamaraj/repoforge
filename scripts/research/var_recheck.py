"""Variety Stage 5: re-check every new ACCEPTED task.

    python scripts/research/var_recheck.py twice  <out.json>   # build each twice: byte-identical (Docker)
    python scripts/research/var_recheck.py static <out.json>   # leaks, secrets, home paths, tiers, strict gate

New tasks are the entries of ``tasks/variety/set.json``. ``twice`` builds each contract two more times into scratch
folders (one job at a time, behind the same container, memory and disk checks as the first builds) and compares the
package files of both with each other and with the shipped package, and the build record without its documented
volatile fields (``scripts/research/p5_build_twice.VOLATILE``).
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tomllib
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import var_job  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def module(path: str, name: str):  # noqa: ANN201
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def items() -> list[dict]:
    return json.loads((ROOT / "tasks" / "variety" / "set.json").read_text(encoding="utf-8"))


def save(path: str, data) -> None:  # noqa: ANN001
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def twice(argv: list[str]) -> int:
    BT = module("scripts/research/p5_build_twice.py", "p5bt")
    out = Path(argv[0])
    stop = None
    if "--until" in argv:  # HH:MM: start no new task after this time
        h, m = map(int, argv[argv.index("--until") + 1].split(":"))
        stop = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
    done =json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    for it in items():
        if it["id"] in done and done[it["id"]].get("identical") is not None:
            continue
        shipped = ROOT / it["package"]
        scratch = ROOT / "workspace" / "variety" / "rebuild" / it["id"][:24]
        shutil.rmtree(scratch, ignore_errors=True)
        row: dict = {"package": it["package"]}
        built = []
        if stop and datetime.now() >= stop:
            print("stop time reached; remaining tasks not rebuilt", flush=True)
            break
        # the memory rule (wait 5 minutes) is applied once per task: its two builds are one job
        gated = var_job.gate()
        for name in ("a", "b"):
            if not gated:
                row["error"] = "disk blocker"
                break
            log = scratch / f"{name}.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            code = var_job.run([str(var_job.RF), "task", "build", it["contract"], "--out", str(scratch / name)], log,
                               3600)
            pkg = scratch / name / shipped.name
            if code != 0 or not (pkg / "repoforge-build.json").is_file():
                row["error"] = f"build {name} failed (exit {code}): " + log.read_text(
                    encoding="utf-8", errors="replace")[-600:]
                break
            built.append(pkg)
        if len(built) == 2:
            fa, fb, fs = BT.files_of(built[0]), BT.files_of(built[1]), BT.files_of(shipped)
            sa, sb, ss = (BT.stable(p / "repoforge-build.json") for p in (*built, shipped))
            row.update(
                files=len(fs),
                files_differ_between_builds=sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
                files_differ_from_shipped=sorted(k for k in set(fa) | set(fs) if fa.get(k) != fs.get(k)),
                record_fields_differ_between_builds=sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k)),
                record_fields_differ_from_shipped=sorted(k for k in set(sa) | set(ss) if sa.get(k) != ss.get(k)))
            row["identical"] = not any(row[k] for k in row if k.startswith(("files_differ", "record_fields")))
        else:
            row["identical"] = None
        done[it["id"]] = row
        save(argv[0], done)
        print(it["id"], row.get("identical"), {k: v for k, v in row.items() if "differ" in k and v},
              row.get("error", "")[:200], flush=True)
        shutil.rmtree(scratch, ignore_errors=True)
    return 0


def static(argv: list[str]) -> int:
    from var_gate import Gate, counted_contracts, sites

    from repoforge.generation.checks import instruction_leaks

    SCAN = module("scripts/release/secret_scan.py", "secret_scan")
    ECHO = module("scripts/release/secret_echo_scan.py", "echo_scan")
    TIERS = module("scripts/release/tiers.py", "tiers")
    new = {it["id"] for it in items()}
    gate = Gate([(i, d) for i, d in counted_contracts() if i not in new])
    rows = {}
    for it in items():
        pkg, cdir = ROOT / it["package"], ROOT / it["contract"]
        text = (pkg / "instruction.md").read_text(encoding="utf-8")
        data = tomllib.loads((cdir / "contract.toml").read_text(encoding="utf-8"))
        leaks = instruction_leaks(text)
        if data.get("setup_patch"):  # a bug report must not name the changed file
            for line in (cdir / "reference.diff").read_text(encoding="utf-8").splitlines():
                if line.startswith("+++ b/") and (line[6:] in text or Path(line[6:]).name in text):
                    leaks.append(f"names the changed file {line[6:]}")
        paths = [h for base in (pkg, cdir) for h in SCAN.scan_tree(base)]
        echo = ECHO.scan_task({"id": it["id"], "tier": it["tier"], "path": it["package"], "contract": it["contract"]})
        tier = TIERS.tier_of(it)
        provenance = {k: v for k, v in data.get("extensions", {}).get("repoforge_ir", {}).items()
                      if k.endswith("provenance")}
        functions, lines = sites(cdir)
        verdict = gate.score(functions, lines)
        if it["counted"] and verdict["passes"]:
            gate.add(it["id"], functions, lines)
        rows[it["id"]] = {"instruction_leaks": leaks, "scan_hits": paths, "secret_echo": echo["echo"],
                          "echo_details": {k: echo[k] for k in ("lint", "examples", "tests", "patch", "names")},
                          "tier": tier["tier"], "tier_recorded": it["tier"], "tier_why": tier["why"],
                          "provenance": provenance, "strict_gate": verdict, "counted": it["counted"]}
        print(it["id"], "leaks", len(leaks), "scan", len(paths), "echo", echo["echo"], tier["tier"], "S_site",
              verdict["nearest"]["s_site"], "pass" if verdict["passes"] else "DUPLICATE")
    save(argv[0], rows)
    return 0


if __name__ == "__main__":
    raise SystemExit({"twice": twice, "static": static}[sys.argv[1]](sys.argv[2:]))
