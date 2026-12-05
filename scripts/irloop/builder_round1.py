"""Stage 2.3: round 1's lint-rejected specs through the builder, then round 1's own validity check. No model."""

from __future__ import annotations

import yaml

from repoforge.intent import builder as B
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F


def main() -> None:
    env = F.Env("click")
    rows = []
    for source in ("llm-specs", "llm-specs-v2", "llm-repair"):
        for p in sorted((F.base("click", source) / "records").glob("*.json")):
            rec = K.read_json(p.relative_to(K.ROOT).as_posix())
            if rec.get("stop_reason") != "lint":
                continue
            spec = yaml.safe_load((K.ROOT / rec["spec"]).read_text(encoding="utf-8"))
            done, changes = B.complete(spec, "click")
            again = {"pid": rec["pid"], "source": source, "steps": {}, "stopped_at": None, "stop_reason": None}
            f = F.check_valid(env, again, done)
            rows.append({"pid": rec["pid"], "source": source, "inserted": len(changes), "passes": f is not None,
                         "reason": again["stop_reason"],
                         "detail": (again["steps"]["valid"].get("problems") or again["steps"]["valid"].get("findings")
                                    or [again["steps"]["valid"].get("error")])[:2] if f is None else []})
    out = {"lint_rejected_in_round1": len(rows), "pass_after_builder": sum(r["passes"] for r in rows), "rows": rows}
    K.write(K.ROOT / "docs" / "research" / "intent" / "evidence" / "02-builder-round1.json", K.dumps(out))
    print(out["lint_rejected_in_round1"], "rejected before;", out["pass_after_builder"], "pass now")
    from collections import Counter

    print(Counter((r["source"], r["passes"], r["reason"]) for r in rows))


if __name__ == "__main__":
    main()
