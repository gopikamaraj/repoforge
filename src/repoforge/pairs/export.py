"""``repoforge export pairs``: chosen/rejected patch pairs from the shipped tasks, and scored agent patches.

Built from committed files only (packages, contracts, the v1.6 validation records, the counted agent runs). Patches
and instructions only: never trajectories or logs. Every record is scanned; a record with a hit is dropped and listed.
"""

from __future__ import annotations

import importlib.util
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from repoforge.adapters.click_bindings import extras as REPO
from repoforge.pairs import score as S

ROOT = S.ROOT
AGENT_RUNS = ROOT / "docs" / "research" / "agents" / "evidence" / "runs"  # never runs-superseded
AGENT_MODELS = {"qwen3-coder-30b": "qwen3-coder:30b", "devstral-small-2-24b": "devstral-small-2:24b",
                "gemma4-31b": "gemma4:31b"}  # the counted runs of AGENT_EVAL_RESULTS.md
HARNESS = "mini-swe-agent 2.4.6 under Harbor 0.25.0"
PUBLIC_URL = REPO.PUBLIC_URL
URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s\"'`)>\]]+", re.I)
HOST = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[a-z0-9-]+\.(?:local|internal|lan|corp)\b|(?-i:\b[A-Z]{2,}-(?=[A-Z0-9]*[0-9])[A-Z0-9]{6,}\b)", re.I)


def _scanner() -> Any:
    spec = importlib.util.spec_from_file_location("rf_secret_scan", ROOT / "scripts" / "release" / "secret_scan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def hits(record: dict[str, Any], scanner: Any) -> list[str]:
    text = "\n".join(str(v) if not isinstance(v, list) else "\n".join(map(str, v)) for v in record.values())
    found = sorted({cat for cat, _, _ in scanner.scan_text(text)})
    if any(not u.startswith(PUBLIC_URL) for u in URL.findall(text)):
        found.append("url")
    if HOST.search(text):
        found.append("host_name")
    return found


def task_records() -> list[dict[str, Any]]:
    out = []
    for tid, it in S.items().items():
        pkg = ROOT / it["package"]
        vpath, runs = S.validation(it)
        instruction = (pkg / "instruction.md").read_text(encoding="utf-8")
        chosen = (pkg / "solution" / "patch.diff").read_text(encoding="utf-8")
        for w in S.wrong_patches(it):
            run = runs[w["id"]]
            rule, _ = S.target_rules(it, w["breaks"])
            out.append({"source": "shipped-task", "task_id": tid, "tier": it["tier"], "counted": it["counted"],
                        "instruction": instruction, "chosen": chosen,
                        "rejected": (ROOT / it["contract"] / w["path"]).read_text(encoding="utf-8"),
                        "wrong_solution_id": w["id"], "rule_broken": rule, "description": w["breaks"],
                        "failed_tests": run["feature_not_passed"], "chosen_reward": 1.0,
                        "rejected_reward": run["reward"]["reward"],
                        "evidence": vpath.relative_to(ROOT).as_posix()})
    return out


def failure_class(s: dict[str, Any]) -> str:
    """As scripts/agents/analyse.py."""
    if s["reward"] == 1:
        return "solved"
    if not s["patch_bytes"]:
        return "no patch"
    if s["regression_failed"] >= 2434:
        return "breaks the package (whole regression suite fails)"
    if s["feature_passed"] == s["feature_total"] and s["regression_failed"]:
        return "all feature tests pass, breaks existing tests"
    if s["regression_failed"]:
        return "incomplete feature and breaks existing tests"
    return "incomplete feature"


def agent_records() -> list[dict[str, Any]]:
    out = []
    tiers = {tid: it["tier"] for tid, it in S.items().items()}
    for path in sorted(AGENT_RUNS.glob("*__*__a*/summary.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        tid, model, attempt = s["run"].split("__")
        if model not in AGENT_MODELS or s["reward"] is None:
            continue
        diff = path.parent / "agent.diff"
        out.append({"source": "agent-run", "run": s["run"], "task_id": tid, "tier": tiers[tid],
                    "model": AGENT_MODELS[model], "attempt": attempt, "harness": HARNESS,
                    "label": "alternative_correct" if s["reward"] == 1 else "rejected",
                    "patch": diff.read_text(encoding="utf-8", errors="replace") if diff.is_file() else "",
                    "official_reward": s["reward"], "feature_passed": s["feature_passed"],
                    "feature_total": s["feature_total"], "regression_failed": s["regression_failed"],
                    "failure_class": failure_class(s)})
    return out


def _write(path: Path, records: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8", newline="\n")


def readme(kept: dict[str, list[dict[str, Any]]], dropped: list[dict[str, Any]]) -> str:
    t, a = kept["task_pairs.jsonl"], kept["agent_pairs.jsonl"]

    def table(counter: Counter) -> str:
        return "\n".join(f"| {k} | {v} |" for k, v in sorted(counter.items()))

    return f"""# RepoForge training pairs

Built by `repoforge export pairs` from committed files. Nothing here is a task or is counted.

## `task_pairs.jsonl`: one record per shipped task and wrong solution

Fields: `source, task_id, tier, counted, instruction, chosen` (the verified reference patch), `rejected` (a wrong
solution), `wrong_solution_id, rule_broken, description, failed_tests, chosen_reward, rejected_reward, evidence`
(the v1.6 Harbor validation the reward and failed tests come from).

| tier | records |
|---|---|
{table(Counter(r["tier"] for r in t))}
| **total** | {len(t)} ({sum(r["counted"] for r in t)} from the counted tasks) |

## `agent_pairs.jsonl`: one record per counted agent run

Fields: `source, run, task_id, tier, model, attempt, harness, label, patch, official_reward, feature_passed,
feature_total, regression_failed, failure_class`. `alternative_correct`: reward 1.0 under the task's tests.
`rejected`: anything less. Join to `task_pairs.jsonl` on `task_id` for the instruction and reference. Patches only:
no trajectories, no logs. An empty `patch` means the run changed nothing.

| tier | alternative_correct | rejected |
|---|---|---|
""" + "\n".join(
        f"| {tier} | {sum(r['tier'] == tier and r['label'] == 'alternative_correct' for r in a)} | "
        f"{sum(r['tier'] == tier and r['label'] == 'rejected' for r in a)} |" for tier in sorted({r["tier"] for r in a})
    ) + f"""
| **total** | {sum(r["label"] == "alternative_correct" for r in a)} | {sum(r["label"] == "rejected" for r in a)} |

## Provenance

- Task pairs: `tasks/`, `contracts/`, `evidence/validation/*/v16/` of tag `v1.7.1-submission`.
- Agent pairs: `docs/research/agents/evidence/runs/` (counted runs only); harness: {HARNESS}.
- Records dropped by the secret and path scan: {len(dropped)}{"".join(chr(10) + f"  - {d['file']}: {d['id']} ({', '.join(d['hits'])})" for d in dropped)}

## Limits

- A rejected patch is wrong under these tests; `alternative_correct` means it passes them, not that it was reviewed.
- Some wrong solutions are broader than the one rule they target (for example option-example m1 and m2).

## Licence

{REPO.LICENCE_NOTE}
"""


def export(out: Path) -> dict[str, Any]:
    scanner = _scanner()
    out.mkdir(parents=True, exist_ok=True)
    kept: dict[str, list[dict[str, Any]]] = {}
    dropped: list[dict[str, Any]] = []
    for name, records in (("task_pairs.jsonl", task_records()), ("agent_pairs.jsonl", agent_records())):
        kept[name] = []
        for r in records:
            found = hits(r, scanner)
            if found:
                dropped.append({"file": name, "id": r.get("run") or f"{r['task_id']}/{r['wrong_solution_id']}",
                                "hits": found})
            else:
                kept[name].append(r)
        _write(out / name, kept[name])
    (out / "README.md").write_text(readme(kept, dropped), encoding="utf-8", newline="\n")
    return {"out": out.as_posix(), "task_pairs": len(kept["task_pairs.jsonl"]),
            "agent_pairs": len(kept["agent_pairs.jsonl"]), "dropped": dropped,
            "task_pairs_by_tier": dict(Counter(r["tier"] for r in kept["task_pairs.jsonl"])),
            "agent_labels": dict(Counter(r["label"] for r in kept["agent_pairs.jsonl"]))}
