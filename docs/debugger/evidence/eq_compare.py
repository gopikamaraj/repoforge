"""Stage 5.1: compare old (pre-refactor 0de5124) and new (refactored) outputs for each task.

Contract and package: byte for byte (CRLF normalised), except repoforge-build.json, compared without the fields
listed in BUILD_EXCLUDE. Evidence: every file; pipeline.json without PIPELINE_EXCLUDE; pytest outputs and junit
files are reported separately (they contain timings and container names).

usage: python eq_compare.py <eq dir> <out.json>
"""
import hashlib
import json
import re

TIMING = re.compile(rb" in [0-9]+\.[0-9]+s")  # pytest's "1 failed in 2.33s" in synthesis logs
import sys
from pathlib import Path

E, outp = Path(sys.argv[1]), Path(sys.argv[2])
R = E / "runs3"
NOTE = "reference-synthesis-log.txt is compared with pytest timings (' in N.NNs') masked"
BUILD_EXCLUDE = ["build_id", "built_at", "contract_dir", "calibration.env_image_id", "calibration.verifier_image_id",
                 "calibration.image_build_seconds", "calibration.runs.*.seconds", "calibration.runs.*.logs"]
PIPELINE_EXCLUDE = ["foreign_containers_at_start", "seconds", "reference.seconds", "contract.dir"]


def h(p: Path) -> str:
    data = p.read_bytes().replace(b"\r\n", b"\n")
    if p.name == "reference-synthesis-log.txt":
        data = TIMING.sub(b" in <t>s", data)
    return hashlib.sha256(data).hexdigest()


def tree(d: Path) -> dict[str, str]:
    return {p.relative_to(d).as_posix(): h(p) for p in sorted(d.rglob("*")) if p.is_file()} if d.is_dir() else {}


def drop(o: dict, path: str) -> None:
    head, _, rest = path.partition(".")
    if head == "*":
        for v in o.values():
            if isinstance(v, dict):
                drop(v, rest) if rest else None
        return
    if not rest:
        o.pop(head, None)
    elif isinstance(o.get(head), dict):
        drop(o[head], rest)


def json_without(p: Path, excl: list[str]) -> dict:
    o = json.loads(p.read_text(encoding="utf-8"))
    for e in excl:
        drop(o, e)
    return o


report = {"build_exclude": BUILD_EXCLUDE, "pipeline_exclude": PIPELINE_EXCLUDE, "tasks": {}}
for td in sorted(R.iterdir()):
    o, n = td / "old", td / "new"
    if not (o / "rc.txt").is_file() or not (n / "rc.txt").is_file():
        print(td.name, "not finished")
        continue
    t: dict = {"rc": [(o / "rc.txt").read_text().strip() if (o / "rc.txt").is_file() else None,
                      (n / "rc.txt").read_text().strip() if (n / "rc.txt").is_file() else None]}
    co, cn = tree(o / "contract"), tree(n / "contract")
    t["contract"] = {"files": [len(co), len(cn)], "differ": sorted(k for k in set(co) | set(cn) if co.get(k) != cn.get(k))}
    po, pn = tree(o / "pkg"), tree(n / "pkg")
    pd = sorted(k for k in set(po) | set(pn) if po.get(k) != pn.get(k))
    t["package"] = {"files": [len(po), len(pn)], "differ_raw": pd}
    real = []
    for k in pd:
        if k.endswith("repoforge-build.json") and (o / "pkg" / k).is_file() and (n / "pkg" / k).is_file():
            if json_without(o / "pkg" / k, BUILD_EXCLUDE) != json_without(n / "pkg" / k, BUILD_EXCLUDE):
                real.append(k)
        else:
            real.append(k)
    t["package"]["differ_after_exclusions"] = real
    eo, en = tree(o / "evidence"), tree(n / "evidence")
    ed = sorted(k for k in set(eo) | set(en) if eo.get(k) != en.get(k))
    noisy = [k for k in ed if k.endswith(("pytest-output.txt", "junit.xml"))]
    other = [k for k in ed if k not in noisy]
    pj = [k for k in other if k.endswith("pipeline.json")]
    pj_real = [k for k in pj if json_without(o / "evidence" / k, PIPELINE_EXCLUDE) != json_without(n / "evidence" / k, PIPELINE_EXCLUDE)]
    t["evidence"] = {"files": [len(eo), len(en)], "test_run_outputs_differ": len(noisy),
                     "other_differ": [k for k in other if k not in pj] + pj_real}
    if (o / "misses.json").is_file():
        t["model_misses"] = [len(json.loads((o / "misses.json").read_text())), len(json.loads((n / "misses.json").read_text()))]
    t["identical"] = (not t["contract"]["differ"] and not real and not t["evidence"]["other_differ"]
                      and t["rc"][0] == t["rc"][1])
    report["tasks"][td.name] = t
    print(td.name, "IDENTICAL" if t["identical"] else "DIFFERENT", json.dumps(t)[:600])
outp.write_text(json.dumps(report, indent=1), encoding="utf-8")
