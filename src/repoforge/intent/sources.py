"""The two comparison sources of the evaluation, through the same verification chain as intent synthesis.

* ``enumerator``: the spec enumerator's 30 specs of round 1 (no model, no world knowledge). Grounding is reported but
  does not gate: it cites no gap by construction.
* ``freeform``: round 1's free-form model proposals, taking its best variant (the repaired specs, ``llm-repair``);
  they cite gap ids, and grounding gates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from repoforge.intent import verify as V
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F

FOLDERS = {"enumerator": ("enum", False), "freeform": ("llm-repair", True)}


def surface_of(spec: dict[str, Any]) -> str:
    api = spec.get("api") or [{}]
    if any(a.get("kind") == "new_type" for a in api):
        return "new_type"
    return str(api[0].get("owner") or "unknown")


def run(repo: str, source: str, out: Path, log=print) -> list[dict[str, Any]]:  # noqa: ANN001
    from repoforge.intent import model as M

    folder, gating = FOLDERS[source]
    env = F.Env(repo)
    model = M.load(repo)
    accepted: dict[str, Any] = {}
    rows = []
    for path in sorted((K.RESEARCH / "funnel" / repo / folder / "records").glob("*.json")):
        old = json.loads(path.read_text(encoding="utf-8"))
        spec = yaml.safe_load((K.ROOT / old["spec"]).read_text(encoding="utf-8")) if old.get("spec") else None
        rec = V.new_record(old["pid"], source)
        if spec is None:
            rec["no_spec_reason"] = "no_spec_in_round1"
        else:
            rec["surface"] = surface_of(spec)
        f = V.verify(env, model, rec, spec, accepted, out, gap_ids=old.get("gap_ids") or [], gate_grounded=gating)
        if f is not None:
            accepted[rec["pid"]] = f
        K.write(out / "intents" / f"{rec['pid']}.json", K.dumps(rec))
        rows.append(rec)
        log(f"{rec['pid']} {rec['stopped_at'] or 'certified'} {rec['stop_reason'] or ''}", flush=True)
    K.write(out / "intents.json", K.dumps(rows))
    return rows
