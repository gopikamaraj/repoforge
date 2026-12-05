"""Stage 2 (PR-D6): the model drafts the new operation's interface from the calibration item only.

Usage: python scripts/research/promote_draft_op.py [--live | --replay]

The model sees the non-held-out item's API, rules and case table, and a generality requirement that names no other
item. Writes ``promote/op-draft.json``. Code checks only the answer's form; the draft is not taken as correct: the
interpreter written from it must reproduce every calibration case.
"""

from __future__ import annotations

import json
import sys

from repoforge.promote import paths as P
from repoforge.world.schema import canonical_json

SYSTEM = ("You design operations for a typed intermediate language that specifies library behaviour. Answer with "
          "one JSON object that matches the schema, nothing else.")

ITEM = P.DATA / "items" / "step3c-format-help-list" / "local_flow.json"


def main() -> int:
    mode = "replay" if "--replay" in sys.argv else "live"
    lf = json.loads(ITEM.read_text(encoding="utf-8"))
    api = lf["api"][0]
    cases = "\n".join(f"- {c['expr']}  ->  {c['expect']['value']}" for c in lf["cases"])
    rules = "\n".join(f"- {r['id']}: given {r['given']}; when {r['when']}; then {r['then']!r}" for r in lf["rules"])
    prompt = f"""A library function renders a list of text items as wrapped, bulleted text. Its signature:
{api['signature']}
Summary: {api['summary']}
Rules:
{rules}
Every case of its verified case table (call -> exact return value):
{cases}

Design ONE operation of the intermediate language that computes this function's return value from its arguments.
Requirements:
- The operation is pure and deterministic. Its behaviour is fixed by its parameters.
- Other functions of this kind may name and order their arguments differently, may have extra arguments, and may lay
  out bullets, separators and continuation lines differently. A spec must be able to express such variants through
  the operation's parameters, without new code. Keep the parameter set small.
- A parameter's value in a spec is either a literal or a reference to one of the function's arguments.
- Give the wrapping rule precisely (how lines are filled, what counts as width, what happens to a word longer than
  the space left, how items are joined, what an empty list gives).
- Then give the spec for the function above: for each operation parameter, a literal or an argument reference."""
    schema = {"type": "object", "additionalProperties": False,
              "required": ["op_name", "summary", "parameters", "wrapping_rule", "spec_for_this_function"],
              "properties": {
                  "op_name": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,30}$"},
                  "summary": {"type": "string", "maxLength": 400},
                  "parameters": {"type": "array", "minItems": 1, "maxItems": 10, "items": {
                      "type": "object", "additionalProperties": False,
                      "required": ["name", "type", "meaning"],
                      "properties": {"name": {"type": "string", "pattern": "^[a-z][a-z0-9_]{0,30}$"},
                                     "type": {"type": "string", "enum": ["int", "string", "bool", "string-list",
                                                                         "choice", "template"]},
                                     "choices": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
                                     "meaning": {"type": "string", "maxLength": 500}}}},
                  "wrapping_rule": {"type": "string", "maxLength": 1500},
                  "spec_for_this_function": {"type": "array", "items": {
                      "type": "object", "additionalProperties": False, "required": ["parameter"],
                      "properties": {"parameter": {"type": "string"},
                                     "literal": {"type": ["string", "integer", "boolean", "null"]},
                                     "argument": {"type": "string"}}}}}}

    def check(d: dict) -> str | None:
        names = {p["name"] for p in d["parameters"]}
        for b in d["spec_for_this_function"]:
            if b["parameter"] not in names:
                return f"spec names an unknown parameter {b['parameter']!r}; use only the parameters you defined"
            if ("literal" in b) == ("argument" in b):
                return f"parameter {b['parameter']!r}: give exactly one of literal or argument"
            if "argument" in b and b["argument"] not in ("items", "width", "bullet"):
                return f"argument {b['argument']!r} is not an argument of the function"
        return None

    m = P.model(mode)
    a = m.ask(stage="s2", purpose="op:draft-interface", system=SYSTEM, prompt=prompt, schema=schema, check=check,
              max_tokens=2500)
    if not a.ok:
        print("no valid draft:", a.reasons)
        return 1
    out = {"provenance": "model-drafted", "model": m.model_name, "tries": a.tries, "draft": a.data,
           "seen": ["promote/items/step3c-format-help-list/local_flow.json (api, rules, cases)"]}
    (P.DATA / "op-draft.json").write_text(canonical_json(out), encoding="utf-8", newline="\n")
    print(json.dumps(a.data, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
