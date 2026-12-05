"""Stage 5.2: compare the replayed a04 (debug session, test mode) with the recorded a04 (Step 3c measurement run).

usage (cwd = repoforge-debug): python lf_compare.py <session id> <out.json>
"""
import hashlib
import json
import sys
from pathlib import Path

sid, outp = sys.argv[1], Path(sys.argv[2])
SD = Path(".repoforge/sessions") / sid
LF = Path("../repoforge-localflow").resolve()
RUN = LF / "drafts" / "20261126T132954Z-generate-079ead"
R = RUN / "a04"
N = SD / "drafts" / sid / "a04"
rep: dict = {"session": sid}

ra = json.loads((R / "attempt.json").read_text(encoding="utf-8"))
na = json.loads((N / "attempt.json").read_text(encoding="utf-8"))
VOLATILE = {"stage_seconds", "contract_dir", "package_dir", "calls", "local_runs", "validation"}
rep["attempt"] = {k: {"recorded": ra.get(k), "replayed": na.get(k)} for k in sorted(set(ra) | set(na))
                  if k not in VOLATILE and ra.get(k) != na.get(k)}
rep["verdict"] = {"recorded": [ra["verdict"], ra["stage"], ra["task_id"]], "replayed": [na["verdict"], na["stage"], na["task_id"]]}
rep["tried"] = {"recorded": [(t["idea"]["name"], t["step"], t["reason"][:200]) for t in ra["tried"]],
                "replayed": [(t["idea"]["name"], t["step"], t["reason"][:200]) for t in na["tried"]]}


def call_key(c: dict) -> tuple:
    return (c["role"], c["n"], c["status"], c.get("candidate"), c.get("tokens_in"), c.get("tokens_out"))


rep["calls"] = {"recorded": len(ra["calls"]), "replayed": len(na["calls"]),
                "same_sequence": [call_key(c) for c in ra["calls"]] == [call_key(c) for c in na["calls"]]}


def lr_key(x: dict) -> tuple:
    return (x.get("label", "").split("-", 1)[-1], x.get("applied"), json.dumps(x.get("counts") or x.get("tests") or {}, sort_keys=True),
            tuple(x.get("collection_errors") or ()))


rep["local_runs"] = {"recorded": len(ra["local_runs"]), "replayed": len(na["local_runs"]),
                     "differ": [i for i, (a, b) in enumerate(zip(ra["local_runs"], na["local_runs"]))
                                if {k: v for k, v in a.items() if k not in ("seconds", "label", "wall_s")}
                                != {k: v for k, v in b.items() if k not in ("seconds", "label", "wall_s")}][:20]}
rep["validation"] = {"recorded": (ra.get("validation") or {}).get("verdict"), "replayed": (na.get("validation") or {}).get("verdict"),
                     "recorded_runs": [(r["label"], r["reward"]) for r in (ra.get("validation") or {}).get("runs", [])],
                     "replayed_runs": [(r["label"], r["reward"]) for r in (na.get("validation") or {}).get("runs", [])]}


def steps(p: Path) -> list[tuple]:
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        out.append((e.get("step"), e.get("gap"), e.get("try"), e.get("candidate"), e.get("ok"), tuple(e.get("problems") or ()),
                    e.get("n"), e.get("status")))
    return out


rs, ns = steps(R / "steps.jsonl"), steps(N / "steps.jsonl")
first_diff = next((i for i, (a, b) in enumerate(zip(rs, ns)) if a != b), None)
rep["steps_jsonl"] = {"recorded": len(rs), "replayed": len(ns), "identical": rs == ns, "first_difference": first_diff,
                      "at": {"recorded": rs[first_diff], "replayed": ns[first_diff]} if first_diff is not None else None}

# per call record: prompt and response bytes
diff_prompts = []
for p in sorted(R.glob("*.prompt.txt")):
    q = N / p.name
    if not q.is_file() or q.read_bytes() != p.read_bytes():
        diff_prompts.append(p.name)
rep["prompt_files"] = {"recorded": len(list(R.glob("*.prompt.txt"))), "replayed": len(list(N.glob("*.prompt.txt"))),
                       "differ_or_missing": diff_prompts[:20]}


def tree(d: Path) -> dict[str, str]:
    return {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sorted(d.rglob("*")) if p.is_file()} if d.is_dir() else {}


rc = LF / "workspace" / "measure-contracts" / "generated" / "format-help-list"
nc = SD / "contracts" / "generated" / "format-help-list"
a, b = tree(rc), tree(nc)
rep["contract"] = {"recorded_files": len(a), "replayed_files": len(b),
                   "differ": sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}
# what differs inside the JSON files
for name in ("local_flow.json", "generation.json"):
    if name in rep["contract"]["differ"]:
        x = json.loads((rc / name).read_text(encoding="utf-8"))
        y = json.loads((nc / name).read_text(encoding="utf-8"))

        def flat(o, p=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    yield from flat(v, f"{p}.{k}")
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    yield from flat(v, f"{p}[{i}]")
            else:
                yield p, o
        fx, fy = dict(flat(x)), dict(flat(y))
        rep["contract"][name] = sorted(k for k in set(fx) | set(fy) if fx.get(k) != fy.get(k))[:30]
if "contract.toml" in rep["contract"]["differ"]:
    xl = (rc / "contract.toml").read_text(encoding="utf-8").splitlines()
    yl = (nc / "contract.toml").read_text(encoding="utf-8").splitlines()
    rep["contract"]["contract.toml lines"] = [(i, xa, ya) for i, (xa, ya) in enumerate(zip(xl, yl)) if xa != ya][:10]
rp = LF / "tasks" / "step3c-generated" / "click-format-help-list"
np_ = SD / "tasks" / "click-format-help-list"
a, b = tree(rp), tree(np_)
rep["package"] = {"recorded_files": len(a), "replayed_files": len(b),
                  "differ": sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}
outp.write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
print(json.dumps(rep, indent=1, default=str)[:6000])
