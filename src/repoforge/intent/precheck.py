"""Which (target, rule) pairs can pass the duplicate gate at all: each rule alone, by code, cached by the repo
model's input hash. The proposal lists offer only these, so the model is never asked to choose a closed door."""

from __future__ import annotations

from typing import Any

from repoforge.intent import builder as B
from repoforge.intent import menu as MN
from repoforge.intent import model as M
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F


def open_rules(env: F.Env, input_hash: str, log=print) -> dict[str, list[str]]:  # noqa: ANN001
    # v1.9: its own cache file (new rules in the menu, new sites in the predictor); the committed gate.json stays
    path = M.OUT / "model" / env.repo / ("gate-v19.json" if MN.V19_RULES else "gate.json")
    key = K.sha(K.dumps([input_hash, MN.TARGETS, {r: sorted(x.domains) for r, x in MN.RULES.items()},
                         "v19-sites-4"]))
    if path.exists():
        have = K.read_json(path)
        if have["key"] == key:
            return have["open"]
    from repoforge.ir.models import Feature

    m = MN.menu(lambda n: True, lambda n: True)
    pin = {"adapter": env.conf["adapter"], "commit": env.conf["pin"], "tag": env.conf.get("tag") or ""}
    out: dict[str, list[str]] = {}
    closed: dict[str, dict[str, Any]] = {}
    for target, info in m["targets"].items():
        for rid in info["rules"]:
            rules = [rid]
            if MN.TARGETS[target]["domain"] == "typed" and rid in MN.TYPED_REQUIRES:
                rules.append(MN.TYPED_REQUIRES[rid])
            if MN.TARGETS[target]["domain"] == "typed" and rid in MN.OPTION_KEYWORD_RULES:
                rules.append("one-of")  # v1.9: an Option keyword on a new type is judged with a rule of the type
            choice = {"target": target, "param_name": info["param_names"][0], "type_name": "Slug",
                      "rules": [{"rule": r, "name": (m["names"].get(r) or ["unused"])[0]} for r in rules]}
            if MN.choice_problems(choice, m):
                continue  # a rule that cannot stand alone is judged with its companions at verification
            spec, _ = MN.assemble(choice, pin)
            spec, _ = B.complete(spec, pin["adapter"])
            rec: dict[str, Any] = {"steps": {}, "stopped_at": None, "stop_reason": None}
            if F.check_distinct(env, rec, Feature.model_validate(spec), {}):
                out.setdefault(target, []).append(rid)
            else:
                closed.setdefault(target, {})[rid] = rec["stop_reason"]
        log(f"precheck {target}: open {out.get(target, [])}", flush=True)
    K.write(path, K.dumps({"key": key, "open": out, "closed": closed}))
    return out


def restrict(menu: dict[str, Any], opened: dict[str, list[str]]) -> dict[str, Any]:
    """Keep only targets with an open rule, and only their open rules (companions such as report-source stay)."""
    targets = {}
    for t, info in menu["targets"].items():
        if opened.get(t):
            keep = [r for r in info["rules"] if r in opened[t] or r == "report-source"]
            targets[t] = {**info, "rules": keep}
    return {**menu, "targets": targets}
