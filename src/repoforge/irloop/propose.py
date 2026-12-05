"""Stage 2: the local model reads only the brief and proposes features as IR specs. Code schema-checks each answer.

Rounds of 10, each told which grid cells the earlier rounds filled. Every prompt and response is logged
(``llm``), so ``mode="replay"`` rebuilds the same proposals file with no model.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.irloop import brief as BR
from repoforge.irloop import common as K
from repoforge.irloop import llm

ROUND = 10
MAX_TOKENS = 24_000
ADDED_BY_CODE = ("repo", "provenance", "schema_version", "target", "rules", "unexpressed")

SYSTEM = ("You design new features for a software library as typed operation graphs (specs). You answer only with "
          "JSON that follows the given schema. You never write code.")

INSTRUCTION = (
    "Propose new features for this repo that peer libraries show users need, that the repo lacks at the pinned "
    "commit, that fall in under-covered cells of the grid, and that differ in behaviour, rules or interactions from "
    "everything already built. Return each as an IR spec in the schema, using only catalogue operations, with a 2–3 "
    "sentence user scenario, the capability and gap ids it rests on, the target grid cell, and why it is not a "
    "variant of an existing spec. If a good idea needs an operation the catalogue lacks, return it as `needs_new_op` "
    "with the operation's purpose, inputs, outputs and 3 example input→output pairs.")


SPECS_ONLY_NOTE = (
    "\nThis pass takes IR specs only: express each idea with catalogue operations alone. Ideas that would need a "
    "new operation are left out; build the feature from the existing operations (for example new checks, transforms, "
    "parse grammars, conflicts, requirements, counting limits, merges and help items on a new keyword)."
    "\n")


def families() -> list[str]:
    f = K.read_json("world/families.json")
    return [x[0] for x in f["families"]] + [f["default"]]


def spec_schema() -> tuple[dict[str, Any], dict[str, Any]]:
    """(the Feature schema without the fields code fills in, its $defs)."""
    s = BR.feature_schema()
    defs = s.pop("$defs", {})
    for k in ADDED_BY_CODE:
        s["properties"].pop(k, None)
    s["required"] = [r for r in s.get("required", []) if r not in ADDED_BY_CODE]
    for k in ("command", "ops", "api"):
        if k not in s["required"]:
            s["required"].append(k)
    for k in ("Target", "RepoPin", "Unexpressed"):
        defs.pop(k, None)
    return s, defs


def answer_schema(n: int, kinds: tuple[str, ...] = ("spec", "needs_new_op"), version: int = 2) -> dict[str, Any]:
    feature, defs = spec_schema()
    if version >= 2:  # IL-D9: the server orders properties alphabetically, so these cannot stay optional
        param = defs["ParamSpec"]
        param["required"] = sorted(set(param.get("required", [])) | {"name", "kind", "decls", "type", "api_args"})
    text = {"type": "string"}
    meta = {"scenario": text, "capability_id": text,
            "gap_ids": {"type": "array", "items": text, "maxItems": 4},
            "target_cell": {"type": "object", "properties": {
                "family": {"enum": families()}, "interacting_rules": {"enum": ["1", "2", "3", "4+"]}},
                "required": ["family", "interacting_rules"]},
            "why_not_variant": text}
    example = {"type": "object", "properties": {"input": text, "output": text}, "required": ["input", "output"]}
    new_op = {"type": "object", "properties": {
        "name": text, "purpose": text, "inputs": text, "outputs": text,
        "examples": {"type": "array", "items": example, "minItems": 3, "maxItems": 3}},
        "required": ["name", "purpose", "inputs", "outputs", "examples"]}

    def shape(kind: str, key: str, body: dict[str, Any]) -> dict[str, Any]:
        props = {"kind": {"const": kind}, "title": text, **meta, key: body}
        return {"type": "object", "properties": props, "required": list(props)}

    shapes = {"spec": shape("spec", "spec", feature), "needs_new_op": shape("needs_new_op", "new_op", new_op)}
    item = {"anyOf": [shapes[k] for k in kinds]}
    return {"type": "object", "$defs": defs,
            "properties": {"proposals": {"type": "array", "items": item, "minItems": n, "maxItems": n}},
            "required": ["proposals"]}


def prompt_for(brief_text: str, n: int, filled: list[str], names: list[str]) -> str:
    p = [brief_text, "", "## Task", INSTRUCTION, "",
         f"Return exactly {n} proposals. Every spec is complete: id, kind, title, summary, api, command, ops. "
         "Do not give repo, provenance or schema_version. Keep notes and docs short."]
    if filled:
        p += ["", "Earlier rounds already filled these grid cells (prefer other cells): " + "; ".join(filled),
              "Earlier rounds already proposed these new names (do not repeat them or close variants): "
              + ", ".join(names)]
    return "\n".join(p) + "\n"


def salvage(text: str) -> list[Any]:
    """The complete objects of a ``proposals`` array in a truncated answer."""
    i = text.find("[", text.find('"proposals"'))
    out: list[Any] = []
    if i < 0:
        return out
    dec, i = json.JSONDecoder(), i + 1
    while i < len(text):
        while i < len(text) and text[i] in " \r\n\t,":
            i += 1
        try:
            obj, i = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            break
        out.append(obj)
    return out


def parse(text: str) -> tuple[list[Any], str | None]:
    """(items, why the answer as a whole is invalid or None)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return salvage(text), f"invalid JSON: {exc.msg}"
    if not isinstance(data, dict) or not isinstance(data.get("proposals"), list):
        return [], "no proposals array"
    return data["proposals"], None


def envelope_problem(item: Any) -> str | None:
    if not isinstance(item, dict) or item.get("kind") not in ("spec", "needs_new_op"):
        return "not a proposal object"
    need = ["title", "scenario", "capability_id", "gap_ids", "target_cell", "why_not_variant",
            "spec" if item["kind"] == "spec" else "new_op"]
    missing = [k for k in need if k not in item]
    return f"missing {missing}" if missing else None


def full_spec(conf: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """The model's spec with the fields only code decides: schema version, provenance and the repository pin."""
    d = {k: v for k, v in body.items() if k not in ADDED_BY_CODE}
    return {"schema_version": "repoforge-ir/1", **d, "provenance": "search",
            "repo": {"adapter": conf["adapter"], "commit": conf["pin"], "tag": conf["tag"]}}


def computed_cell(conf: dict[str, Any], item: dict[str, Any]) -> tuple[str, bool]:
    from repoforge.ir.models import Feature
    from repoforge.ir.validation import problems

    claimed = f"{item['target_cell'].get('family')} x {item['target_cell'].get('interacting_rules')}"
    if item["kind"] == "spec":
        try:
            f = Feature.model_validate(full_spec(conf, item["spec"]))
            if not problems(f):
                fam, n = BR.cell_of(f)
                return f"{fam} x {n}", True
        except Exception:  # noqa: BLE001
            pass
    return claimed, False


def names_of(item: dict[str, Any]) -> list[str]:
    if item["kind"] == "spec":
        return [str(a.get("name")) for a in (item["spec"].get("api") or []) if isinstance(a, dict)]
    return [str(item["new_op"].get("name"))]


def run(repo: str, n: int, mode: str = "live", out: Path | None = None, temperature: float = 0.0,
        pass_name: str = "", seed: int = llm.SEED, kinds: tuple[str, ...] = ("spec", "needs_new_op"), version: int = 2) -> dict[str, Any]:
    conf = K.repo_conf(repo)
    meta = BR.build(repo)
    brief_text = (K.RESEARCH / "brief" / repo / "brief.txt").read_text(encoding="utf-8")
    prefix = f"{repo}-{pass_name}" if pass_name else repo
    out = out or K.RESEARCH / "propose" / prefix
    logs = K.RESEARCH / "propose" / repo / "log"
    counters = llm.install(logs, mode)
    rows: list[dict[str, Any]] = []
    rounds: list[dict[str, Any]] = []
    filled: list[str] = []
    names: list[str] = []
    left, r = n, 0
    while left > 0:
        r += 1
        k = min(ROUND, left)
        prompt = prompt_for(brief_text, k, filled, names)
        items: list[Any] = []
        if kinds == ("spec",):
            prompt += SPECS_ONLY_NOTE
        info: dict[str, Any] = {"round": r, "asked": k, "tries": []}
        for attempt in (1, 2):
            p = prompt if attempt == 1 else prompt + ("\nYour previous answer was rejected as a whole: "
                                                      f"{info['tries'][-1]['invalid']}. Answer again, shorter.\n")
            c = llm.ask(role=f"propose-{repo}-r{r}", system=SYSTEM, prompt=p, schema=answer_schema(k, kinds, version),
                        max_tokens=MAX_TOKENS, temperature=temperature, seed=seed)
            items, why = parse(c.text)
            capped = (c.tokens_out or 0) >= MAX_TOKENS or c.meta.get("done_reason") == "length"
            info["tries"].append({"try": attempt, "prompt_sha256": K.sha(p), "response_sha256": K.sha(c.text),
                                  "tokens_in": c.tokens_in, "tokens_out": c.tokens_out, "cap_hit": capped,
                                  "invalid": why, "items": len(items)})
            print(f"round {r} try {attempt}: {len(items)} items, {c.tokens_in}+{c.tokens_out} tokens, "
                  f"{c.seconds:.0f}s{' CAP HIT' if capped else ''}{' invalid: ' + why if why else ''}", flush=True)
            if items:
                break
        rounds.append(info)
        for i, item in enumerate(items[:k], 1):
            pid = f"{prefix}-r{r}-{i:02d}"
            why = envelope_problem(item)
            row: dict[str, Any] = {"pid": pid, "round": r, "schema_problem": why, "item": item}
            if why is None:
                cell, computed = computed_cell(conf, item)
                row.update(kind=item["kind"], cell=cell, cell_computed=computed)
                if cell not in filled:
                    filled.append(cell)
                names += [x for x in names_of(item) if x not in names]
            rows.append(row)
        left -= k
        K.write(out / "proposals.json", K.dumps(rows))
        K.write(out / "rounds.json", K.dumps(rounds))
    return {"repo": repo, "pass": pass_name or "primary", "kinds_allowed": list(kinds), "schema_version": version, "brief_sha256": meta["sha256"],
            "model": llm.MODEL, "seed": seed,
            "temperature": temperature, "asked": n, "returned": len(rows),
            "schema_invalid": sum(1 for x in rows if x["schema_problem"]),
            "specs": sum(1 for x in rows if x.get("kind") == "spec"),
            "needs_new_op": sum(1 for x in rows if x.get("kind") == "needs_new_op"),
            "proposals_sha256": K.sha((out / "proposals.json").read_bytes()),
            "live_calls": counters["live"], "replayed_calls": counters["replayed"]}


def repair(repo: str, from_pass: str = "specs-v2", mode: str = "live", minutes: float = 9.0) -> dict[str, Any]:
    """Exploratory (IL-D10): each spec the checker rejected goes back once with the checker's own messages."""
    import time

    conf = K.repo_conf(repo)
    BR.build(repo)
    brief_text = (K.RESEARCH / "brief" / repo / "brief.txt").read_text(encoding="utf-8")
    source = f"llm-{from_pass}"
    rows = json.loads((K.RESEARCH / "propose" / f"{repo}-{from_pass}" / "proposals.json").read_text(encoding="utf-8"))
    out = K.RESEARCH / "propose" / f"{repo}-repair"
    llm.install(K.RESEARCH / "propose" / repo / "log", mode)
    schema_all = answer_schema(1, ("spec",))
    spec_s = schema_all["properties"]["proposals"]["items"]["anyOf"][0]["properties"]["spec"]
    schema = {**spec_s, "$defs": schema_all["$defs"]}
    done: list[dict[str, Any]] = []
    t0 = time.monotonic()
    for r in rows:
        recp = K.RESEARCH / "funnel" / repo / source / "records" / f"{r['pid']}.json"
        if r["schema_problem"] or not recp.is_file():
            continue
        v = json.loads(recp.read_text(encoding="utf-8"))["steps"]["valid"]
        if v["ok"]:
            continue
        if time.monotonic() - t0 > minutes * 60:
            break
        errors = v.get("problems") or v.get("findings") or [v.get("error", v.get("reason"))]
        item = r["item"]
        prompt = "\n".join([brief_text, "", "## Task",
                            "This spec was rejected by the checker. Return the corrected spec for the same feature, "
                            "using only catalogue operations. Fix every message.",
                            "", "Scenario: " + item["scenario"], "", "Rejected spec:",
                            json.dumps(item["spec"], separators=(",", ":"), ensure_ascii=False), "",
                            "Checker messages:", *[f"- {str(m)[:400]}" for m in errors[:8]], ""])
        c = llm.ask(role=f"repair-{repo}-{r['pid']}", system=SYSTEM, prompt=prompt, schema=schema, max_tokens=6000)
        try:
            spec, why = json.loads(c.text), None
        except json.JSONDecodeError as exc:
            spec, why = None, f"invalid JSON: {exc.msg}"
        pid = r["pid"].replace(from_pass, "repair")
        done.append({"pid": pid, "from": r["pid"], "round": r["round"], "schema_problem": why, "kind": "spec",
                     "item": {**item, "spec": spec}, "cap_hit": (c.tokens_out or 0) >= 6000,
                     "tokens_out": c.tokens_out})
        K.write(out / "proposals.json", K.dumps(done))
        print(pid, c.tokens_out, "tokens", why or "", flush=True)
    return {"repo": repo, "pass": "repair", "from": from_pass, "repaired": len(done),
            "invalid_answers": sum(1 for d in done if d["schema_problem"]),
            "cap_hits": sum(1 for d in done if d["cap_hit"])}
