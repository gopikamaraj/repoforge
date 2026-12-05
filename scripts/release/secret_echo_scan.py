"""Final merge Stage 2: scan every shipped task for a secret-named parameter whose value is rendered (FM-D2).

For each package in ``tasks/MANIFEST.json`` (its contract and its shipped files):

1. **Spec lint** (IR tasks): ``repoforge.ir.policy.secret_echo`` on the contract's ``spec.ir.yaml``.
2. **Names:** every option string (``--x-y``) and Python keyword or parameter name in the instruction, the tests and
   the reference patch that is secret-named (``policy.secret_name``).
3. **Example output** (instruction): each example command that passes a value to a secret-named option, and whose
   shown output contains that value.
4. **Tests:** each test function that passes a value to a secret-named option (``[..., "--opt", "value", ...]``) and
   also expects some output string that contains the value. A hit is an echo when the expected string is an error,
   usage or help line; when it is the fixture command's own callback output (``name='value'``, how every generated
   test observes the parsed value), it is reported as an observation, not an echo (FM-D3).
5. **Messages** (reference patch): added lines that format a secret-named variable into a message string.

A hit in 3, 4 or 5, or a lint problem, is an echo. A name in 2 alone is reported, not counted as an echo.

    python scripts/release/secret_echo_scan.py <out.json> <out.md>
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import yaml

from repoforge.ir import policy

ROOT = Path(__file__).resolve().parents[2]
OPT = re.compile(r"(?<![\w-])--([a-z][a-z0-9-]*)")
IDENT = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
OBS = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*$")  # the fixture callback's 'name=repr(value)' line
EXAMPLE = re.compile(r"^- `(?P<cmd>[^`]+)` fails[^\n]*\n\n```?\s*\n?(?:  )?```\n  (?P<out>[^\n]*)\n  ```", re.M)


def contract_dir(task: dict) -> Path | None:
    c = task.get("contract")
    return (ROOT / c) if c else None


def names_in(text: str) -> set[str]:
    out = {"--" + m for m in OPT.findall(text) if policy.secret_name(m)}
    out |= {m for m in IDENT.findall(text) if policy.secret_name(m) and not m.isupper() and len(m) < 40}
    return out


def instruction_echo(text: str) -> list[dict]:
    hits = []
    blocks = re.split(r"\n(?=- `)", text)
    for b in blocks:
        m = re.match(r"- `(?P<cmd>[^`]+)` fails.*?```\s*\n\s*(?P<out>.+?)\n\s*```", b, re.S)
        if not m:
            continue
        toks = re.findall(r"'[^']*'|\"[^\"]*\"|\S+", m["cmd"])
        for i, t in enumerate(toks[:-1]):
            if t.startswith("--") and policy.secret_name(t.split("=")[0][2:]):
                v = toks[i + 1].strip("'\"")
                if v and v in m["out"]:
                    hits.append({"command": m["cmd"], "option": t, "value": v, "output": m["out"].strip()})
            elif t.startswith("--") and "=" in t and policy.secret_name(t.split("=")[0][2:]):
                v = t.split("=", 1)[1].strip("'\"")
                if v and v in m["out"]:
                    hits.append({"command": m["cmd"], "option": t, "value": v, "output": m["out"].strip()})
    return hits


def tests_echo(src: str) -> list[dict]:
    hits = []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return hits
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        if not fn.name.startswith("test"):
            continue
        values: list[tuple[str, str]] = []
        in_args: set[int] = set()
        for node in ast.walk(fn):
            if isinstance(node, (ast.List, ast.Tuple)):
                els = node.elts
                for i, e in enumerate(els[:-1]):
                    if isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.startswith("--") \
                            and policy.secret_name(e.value[2:].split("=")[0]):
                        nxt = els[i + 1]
                        if isinstance(nxt, ast.Constant) and isinstance(nxt.value, str)                                 and not nxt.value.startswith("-"):
                            values.append((e.value, nxt.value))
                            in_args.add(id(nxt))
        if not values:
            continue
        others = [n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and id(n) not in in_args]
        for opt, v in values:
            vv = v.strip()
            if len(vv) < 2:
                continue
            for s in others:
                if vv in s and s.strip() != vv and not s.startswith("--"):
                    kind = "observation" if OBS.match(s.strip()) else "output"
                    hits.append({"test": fn.name, "option": opt, "value": v, "expected": s[:160], "kind": kind})
                    break
    return hits


def patch_echo(diff: str) -> list[dict]:
    hits = []
    for ln in diff.splitlines():
        if not ln.startswith("+") or ln.startswith("+++"):
            continue
        for m in re.finditer(r"\{([A-Za-z_][A-Za-z0-9_.]*)(?:![rs])?\}", ln):
            var = m.group(1).split(".")[0]
            if policy.secret_name(var) and ("f\"" in ln or "f'" in ln or ".format" in ln):
                hits.append({"line": ln[:200], "variable": var})
    return hits


def scan_task(t: dict) -> dict:
    pkg = ROOT / t["path"]
    cdir = contract_dir(t)
    row: dict = {"id": t["id"], "tier": t["tier"], "package": t["path"], "lint": [], "names": [], "examples": [],
                 "tests": [], "patch": []}
    spec = (cdir / "spec.ir.yaml") if cdir else None
    if spec and spec.is_file():
        from repoforge.ir.validation import load_feature

        row["lint"] = policy.secret_echo(load_feature(spec))
        row["spec"] = spec.relative_to(ROOT).as_posix()
    files = {"instruction": pkg / "instruction.md", "tests": pkg / "tests" / "test_feature.py",
             "patch": pkg / "solution" / "patch.diff"}
    names: set[str] = set()
    for kind, f in files.items():
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        names |= names_in(text)
        if kind == "instruction":
            row["examples"] = instruction_echo(text)
        elif kind == "tests":
            row["tests"] = tests_echo(text)
        else:
            row["patch"] = patch_echo(text)
    row["names"] = sorted(names)
    row["observations"] = [h for h in row["tests"] if h["kind"] == "observation"]
    row["tests"] = [h for h in row["tests"] if h["kind"] == "output"]
    row["echo"] = bool(row["lint"] or row["examples"] or row["tests"] or row["patch"])
    return row


def main() -> None:
    manifest = json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))
    rows = [scan_task(t) for t in manifest["tasks"]]
    out = {"policy_words": list(policy.SECRET_WORDS), "echo_fields": sorted(policy.ECHO_FIELDS),
           "tasks": len(rows), "echo": [r["id"] for r in rows if r["echo"]],
           "named_only": [r["id"] for r in rows if r["names"] and not r["echo"]], "rows": rows}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    md = ["| Task | Tier | Secret-named names | Spec lint | Example output | Test output | Patch messages | "
          "Callback observations (not echoes, FM-D3) | Echo |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| `{r['id']}` | {r['tier']} | {', '.join(f'`{n}`' for n in r['names']) or '-'} | "
                  f"{len(r['lint'])} | {len(r['examples'])} | {len(r['tests'])} | {len(r['patch'])} | "
                  f"{len(r['observations'])} | "
                  f"{'**yes**' if r['echo'] else 'no'} |")
    Path(sys.argv[2]).write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("tasks", "echo", "named_only")}, indent=1))


if __name__ == "__main__":
    main()
