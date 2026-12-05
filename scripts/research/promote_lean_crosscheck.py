"""Stage 4.2: cross-check the Lean model of ``wrap_bulleted_list`` against the Python interpreter.

Usage: python scripts/research/promote_lean_crosscheck.py [--n 2000]

Inputs: every case of the group's items (the calibration item and the held-out item, bound through their specs to
(items, width, first prefix, continuation prefix)), plus ``n`` seeded random inputs (seed 20261201) that include
Python's whole whitespace set and non-ASCII letters. Runs ``lake exe wrapeval`` once; no model, no network.
Writes ``promote/lean/crosscheck.json``.
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

from repoforge.ir.extensions import get_function_op
from repoforge.ir.extensions.wrap_bulleted_list.semantics import render, resolve, text_of
from repoforge.ir.function import bind
from repoforge.promote import paths as P
from repoforge.promote.calibrate import load_cases, load_spec, parse_case
from repoforge.world.schema import canonical_json

SEED = 20261201
WS = "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0        　"
LETTERS = "abcdefghijklmnopqrstuvwxyzABCXYZ0123456789-_.,é漢ßΩ"


def case_inputs() -> list[dict]:
    g = json.loads((P.DATA / "groups" / "g-text-layout-call.json").read_text(encoding="utf-8"))
    out = []
    for it in g["items"]:
        spec = load_spec(P.ROOT / it["spec"])
        a = get_function_op("wrap_bulleted_list").parse_args(spec.op(spec.returns).args)
        for c in load_cases(P.ROOT / it["cases"]):
            args, kwargs, _ = parse_case(c, spec.name)
            b = bind(spec, args, kwargs)
            out.append({"src": f"{it['id']}#{c['id']}", "items": list(resolve(a.items, b)),
                        "width": resolve(a.max_width, b), "first": text_of(a.bullet_prefix, b),
                        "rest": text_of(a.indent_prefix, b)})
    return out


def random_inputs(n: int) -> list[dict]:
    r = random.Random(SEED)

    def word() -> str:
        return "".join(r.choice(LETTERS) for _ in range(r.randint(1, 14)))

    def item() -> str:
        parts = [r.choice(["", r.choice(WS)])]
        for _ in range(r.randint(0, 9)):
            parts += [word(), "".join(r.choice(WS) for _ in range(r.randint(1, 3)))]
        return "".join(parts)

    def prefix() -> str:
        return r.choice(["", "- ", "* ", "+ ", "  ", "-  ", ">> ", "• ", r.choice("-*+") + " " * r.randint(0, 4)])

    return [{"src": f"random#{i}", "items": [item() for _ in range(r.randint(0, 5))], "width": r.randint(0, 50),
             "first": prefix(), "rest": prefix()} for i in range(n)]


def main() -> int:
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 2000
    inputs = case_inputs() + random_inputs(n)
    payload = json.dumps([{k: v for k, v in x.items() if k != "src"} for x in inputs], ensure_ascii=False)
    lean = P.ROOT / "lean"
    p = subprocess.run(["lake", "exe", "wrapeval"], cwd=lean, input=payload.encode("utf-8"), capture_output=True,
                       check=False)
    if p.returncode != 0:
        print(p.stderr.decode("utf-8", "replace"))
        return 1
    outs = json.loads(p.stdout.decode("utf-8"))
    rows, bad = [], []
    for x, lo in zip(inputs, outs, strict=True):
        po = render(x["items"], x["width"], x["first"], x["rest"])
        if po != lo:
            bad.append({"src": x["src"], "python": po, "lean": lo, "input": x})
        rows.append(x["src"])
    res = {"inputs": len(inputs), "case_inputs": sum(1 for s in rows if not s.startswith("random")),
           "random_inputs": n, "seed": SEED, "disagreements": len(bad), "examples": bad[:10]}
    out = P.DATA / "lean"
    out.mkdir(parents=True, exist_ok=True)
    (out / "crosscheck.json").write_text(canonical_json(res), encoding="utf-8", newline="\n")
    print({k: v for k, v in res.items() if k != "examples"})
    return 0 if not bad else 2


if __name__ == "__main__":
    raise SystemExit(main())
