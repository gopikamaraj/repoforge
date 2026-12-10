"""Stage 7 hand-off: ``repoforge factory generate --repo <adapter> --from-world world/gaps/<target>.json``.

The world engine replaces the enumerator's shape source: the shapes come from the accepted mappings of the ranked
gaps (``world/mappings/<target>.json``), in gap-rank order. Everything after that is the existing specgen run,
unchanged: filters, the chooser (names, limits, templates), spec, replay, the spec-compiled flow (tests, mutants,
instruction, Lean, code ladder, build, the full Harbor matrix) and the strict duplicate gate.

Two additions, both recorded in DECISIONS.md:
* the parameter-name slot drops names that the policy marks sensitive when a rule's error template renders the
  value (invariant I3, enforced before choosing instead of rejecting after);
* every chosen spec is checked against the four policy invariants before the session starts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.specgen import enumerate as E
from repoforge.specgen.run import ROOT, Run

WORLD_RUNS = ROOT / "runs" / "model" / "world-specgen"  # git-ignored


class WorldRun(Run):
    def __init__(self, *, gaps_file: Path, **kw: Any) -> None:
        super().__init__(runs_root=WORLD_RUNS, tag="world", **kw)
        self.gaps_file = gaps_file
        target = json.loads(gaps_file.read_text(encoding="utf-8"))["target"]
        self.mappings = json.loads((ROOT / "world" / "mappings" / f"{target}.json").read_text(encoding="utf-8"))
        from repoforge.world import guard as G

        self.policy = G.load_policy(ROOT / "world" / "policy.toml")
        self.funnel["world"] = {"mapped": 0, "shapes": 0, "filtered": {}, "invariant_rejected": 0}
        self.world_log: list[dict[str, Any]] = []

    def shapes(self) -> list[tuple[dict[str, Any], E.Shape]]:
        out = []
        for m in self.mappings["mappings"]:
            if not m["accepted"] or not m.get("target"):  # V20-D35: code-computed rows name operations, not shapes
                continue
            self.funnel["world"]["mapped"] += 1
            t = E.TARGETS[m["target"]]
            owners = [t["owner"]] if t.get("type_owner") or t.get("command_owner") else sorted({t["owner"], "Parameter"})
            for o in owners:
                out.append((m, E.Shape(m["target"], o, tuple(m["rules"]))))
        self.funnel["world"]["shapes"] = len(out)
        return out

    def prune_sensitive(self, cand: E.Candidate) -> None:
        frags = self.policy["sensitive"]["name_fragments"]
        if any(E.RULES[r].kind == "validate" for r in cand.shape.rules):
            for s in cand.slots:
                if s.id == "param_name":
                    s.options = [o for o in s.options if not any(f in o["id"].lower() for f in frags)]

    def cell_for(self, shape: E.Shape) -> Any:
        from repoforge.generation.planner import Cell

        kind = next((t for t in E.RULES[shape.rules[0]].tags if t != "error-format"), E.RULES[shape.rules[0]].tags[0])
        return Cell("feature", shape.area, kind, "new-parameter", len(shape.rules))

    def run(self) -> dict[str, Any]:
        accepted = 0
        n = 0
        for m, shape in self.shapes():
            if accepted >= self.count or n >= self.max_attempts:
                break
            if self.ranker_name == "model" and self.calls_used() >= self.call_budget:
                break
            cand = E.Candidate(shape, E.slots_for(shape))
            self.prune_sensitive(cand)
            v = self.verdict(cand)
            rec = {"capability": m["capability"], "gap_rank": m.get("gap_rank"), "shape": shape.id,
                   "filter": v.rejected_by, "reason": v.reason}
            if v.rejected_by is not None or shape.id in self.used_shapes or not all(s.options for s in cand.slots):
                why = v.rejected_by or ("used" if shape.id in self.used_shapes else "no slot option left")
                self.funnel["world"]["filtered"][why] = self.funnel["world"]["filtered"].get(why, 0) + 1
                self.world_log.append(rec)
                self.write()
                continue
            n += 1
            cell = self.cell_for(shape)
            out = self.attempt(n, cell, [cand])
            out.update({"capability": m["capability"], "gap_rank": m.get("gap_rank")})
            self.attempts.append(out)
            rec["attempt"] = n
            self.world_log.append(rec)
            if (out.get("duplicate") or {}).get("passed"):
                accepted += 1
            self.write()
        self.write()
        return self.summary()

    def attempt(self, n: int, cell: Any, cands: list[E.Candidate]) -> dict[str, Any]:
        """The parent's attempt, with the policy invariants checked on the chosen spec before its session."""
        import repoforge.specgen.run as R

        orig = self.session_with_retry

        def guarded(spec_path: Path, retries: int = 2) -> dict[str, Any]:
            import yaml

            from repoforge.ir.models import Feature
            from repoforge.synth.cases import derive_cases
            from repoforge.world import guard as G

            f = Feature.model_validate(yaml.safe_load(spec_path.read_text(encoding="utf-8")))
            invs = [c.inv for c in derive_cases(f) if not c.plain]
            res = G.invariants(f, self.policy, invs)
            if any(res.values()):
                self.funnel["world"]["invariant_rejected"] += 1
                return {"invariants": res, "verdict": "REJECTED_BY_POLICY", "failed_at": {"step": "policy"}}
            out = orig(spec_path, retries)
            out["invariants"] = {k: len(v) for k, v in res.items()}
            return out

        self.session_with_retry = guarded  # type: ignore[method-assign]
        try:
            return R.Run.attempt(self, n, cell, cands)
        finally:
            self.session_with_retry = orig  # type: ignore[method-assign]

    def write(self) -> None:
        super().write()
        (self.dir / "world-log.json").write_text(json.dumps(self.world_log, indent=1, default=str) + "\n",
                                                 encoding="utf-8", newline="\n")
