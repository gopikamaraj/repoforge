"""``tasks/variety/set.json``: this run's ACCEPTED tasks, with tier, provenance and the counting decision.

    python scripts/research/var_set.py

Rows come from ``docs/research/variety/evidence/jobs.jsonl`` (the last ``validate`` row per contract). A task is
listed when its verdict is ACCEPTED. It is **counted** when it also passes the strict code-site gate (PREREGISTER M3)
against the base's counted tasks and the new tasks counted before it, in the order they were accepted. A task whose IR
spec is byte-identical to a counted base task's is flagged (``shares_spec_with``): same rules, another repository.
Also writes ``evidence/05-set.json`` with every verdict, accepted or not.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from var_gate import Gate, sites  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "research" / "variety" / "evidence"


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def main() -> int:
    spec = importlib.util.spec_from_file_location("tiers", ROOT / "scripts" / "release" / "tiers.py")
    tiers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tiers)  # type: ignore[union-attr]
    rows = [json.loads(x) for x in (EV / "jobs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    last: dict[str, dict] = {}
    for r in rows:
        if r.get("event") in ("validate", "build"):
            if r["event"] == "build" and r["exit"] == 0:
                continue
            key = Path(r["contract"]).as_posix()  # a re-queued contract may carry a trailing slash
            last[key] = {**r, "contract": key}
    base = json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))
    base_specs = {digest(ROOT / t["contract"] / "spec.ir.yaml"): t["id"] for t in base if t["counted"]}
    gate = Gate([(t["id"], ROOT / t["contract"]) for t in base if t["counted"]])
    out, verdicts = [], []
    for contract, r in sorted(last.items(), key=lambda kv: kv[1]["time"]):
        verdicts.append({k: r.get(k) for k in ("contract", "event", "exit", "verdict", "reasons", "validation", "time",
                                               "seconds")})
        if r.get("verdict") != "ACCEPTED":
            continue
        cdir = ROOT / contract
        adapter = Path(contract).parts[1]
        task = cdir.name
        bug = adapter == "click" and Path(contract).parts[2] == "bugfix"
        change = adapter == "click" and Path(contract).parts[2] == "change"
        task_id = task if bug or change else f"{adapter}-{task}"
        functions, lines = sites(cdir)
        verdict = gate.score(functions, lines)
        item = {"id": task_id, "task": task, "origin": ("variety: bugfix from a spec mutant" if bug else
                                                       "variety: change from a spec mutant" if change else
                                                       "variety: shared IR spec, second repository"),
                "counted": bool(verdict["passes"]), "contract": contract, "package": r["package"],
                "evidence": Path(r["validation"]).parent.as_posix(), "repo": adapter}
        row = tiers.tier_of(item) if item["counted"] else tiers.tier_of({**item, "counted": True})
        item.update(tier=row["tier"], tier_why=row["why"],
                    strict_gate={"s_site": verdict["nearest"]["s_site"], "nearest": verdict["nearest"]["against"]})
        shared = base_specs.get(digest(cdir / "spec.ir.yaml"))
        if shared and not bug and not change:
            item["shares_spec_with"] = shared
        if item["counted"]:
            gate.add(task_id, functions, lines)
        out.append(item)
    path = ROOT / "tasks" / "variety" / "set.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    (EV / "05-set.json").write_text(json.dumps({"verdicts": verdicts, "accepted": out}, indent=1) + "\n",
                                    encoding="utf-8", newline="\n")
    for v in verdicts:
        print(v["contract"], v["event"], v["verdict"], (v["reasons"] or [])[:2])
    print(f"accepted {len(out)}, counted {sum(t['counted'] for t in out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
