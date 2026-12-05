"""Stage 5 and Stage 7 numbers, computed from the funnel records and the decision logs (no model)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from repoforge.irloop import common as K
from repoforge.irloop.funnel import STEPS


def source_row(folder: Path) -> dict:
    recs = [K.read_json(p.relative_to(K.ROOT).as_posix()) for p in sorted((folder / "records").glob("*.json"))]
    passed = {s: sum(1 for r in recs if (r.get("steps", {}).get(s) or {}).get("ok")) for s in STEPS}
    stop = Counter()
    for r in recs:
        for s in STEPS:
            v = r.get("steps", {}).get(s)
            if v and not v.get("ok"):
                stop[f"{s}:{v.get('reason')}"] += 1
                break
    dist = [r["steps"]["distinct"]["ir_distance_to_counted"] for r in recs
            if "ir_distance_to_counted" in (r.get("steps", {}).get("distinct") or {})]
    cells = Counter(f"{(r.get('cell') or {}).get('family')} x {(r.get('cell') or {}).get('interacting')}" for r in recs)
    reached = [r for r in recs if "distinct" in r.get("steps", {})]
    return {"candidates": len(recs), "passed": passed, "stopped": dict(sorted(stop.items())),
            "cells": dict(sorted(cells.items())), "families": sorted({c.split(" x ")[0] for c in cells}),
            "reached_distinct": len(reached),
            "duplicates": sum(1 for r in reached if not r["steps"]["distinct"]["ok"]),
            "mean_ir_distance_to_counted": round(sum(dist) / len(dist), 3) if dist else None, "ir_distances": len(dist),
            "with_real_gap": sum(1 for r in recs if r.get("real_gap_ids")),
            "with_peer_evidence": sum(1 for r in recs if r.get("peer_evidence"))}


def model_stats() -> dict:
    out = {}
    for log in sorted(K.RESEARCH.rglob("calls.jsonl")):
        rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
        infra = log.with_name("infra.jsonl")
        caps = invalid = 0
        toks_in = toks_out = 0
        for r in rows:
            resp = r.get("response") or {}
            caps += str(resp.get("done_reason") or resp.get("stop_reason")) == "length" or bool(resp.get("cap_hit"))
            toks_in += resp.get("tokens_in") or 0
            toks_out += resp.get("tokens_out") or 0
            text = resp.get("text", resp.get("content", ""))
            fmt = (r.get("request") or {}).get("schema")
            if fmt:
                try:
                    json.loads(text)
                except (json.JSONDecodeError, TypeError):
                    invalid += 1
        out[log.parent.relative_to(K.RESEARCH).as_posix()] = {
            "calls": len(rows), "not_json": invalid, "cap_hits": caps, "tokens_in": toks_in, "tokens_out": toks_out,
            "response_keys": sorted((rows[0].get("response") or {})) if rows else [],
            "request_keys": sorted((rows[0].get("request") or {})) if rows else [],
            "infra_errors": len(infra.read_text(encoding="utf-8").splitlines()) if infra.exists() else 0}
    return out


def main() -> None:
    funnel = {f"{repo.name}/{src.name}": source_row(src) for repo in sorted((K.RESEARCH / "funnel").iterdir())
              for src in sorted(repo.iterdir()) if (src / "records").is_dir()}
    out = {"funnel": funnel, "model": model_stats()}
    K.write(K.RESEARCH / "evidence" / "09-metrics.json", K.dumps(out))
    for k, v in funnel.items():
        print(k, v["candidates"], [v["passed"][s] for s in STEPS], "dup", v["duplicates"], "/", v["reached_distinct"],
              "dist", v["mean_ir_distance_to_counted"], v["ir_distances"], "gap", v["with_real_gap"], "peer", v["with_peer_evidence"])
        print("   stop", v["stopped"])
        print("   cells", v["cells"])
    for k, v in out["model"].items():
        print(k, v)


if __name__ == "__main__":
    main()
