"""The typed questions the controller asks, their JSON schemas (Ollama structured output) and the answer checks.

Every question lists options by id; the schema's id fields are enums of exactly those ids, and the check rejects an
answer that does not parse, does not match the schema or names an id that is not in the list (an *invalid* answer).

  locate(op, sites[])            -> a ranked list of site ids, each with a one-line reason
  template(op, site, templates[]) -> a ranked list of template ids
  fill(slot, options[])          -> one option id
  assign(ops[], sites[])         -> which op goes to which site (multi-site specs)
  diagnose(failure, decisions[]) -> the id of the decision most likely wrong

What a prompt may contain: the spec's own text (title, summary, operations), the **public** cases (inputs and expected
results), candidate code from the target repository at the pinned commit, and the decision log so far. Never test
source, hidden cases or the upstream diff (``forbidden`` lines are checked before every prompt by the caller).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

SYSTEM = ("You advise a code generator that edits a Python library. The generator has listed candidates; you only "
          "choose among them, by id. Answer with a single JSON object that matches the schema, nothing else. Use only "
          "ids that appear in the lists. Keep every reason to one short line.")


@dataclass
class Question:
    kind: str
    prompt: str
    schema: dict[str, Any]
    ids: list[str]  # the ids an answer may use (for the main field)
    extra_ids: list[str] = field(default_factory=list)  # assign: the op ids
    max_tokens: int = 400


def _enum(ids: list[str]) -> dict[str, Any]:
    return {"type": "string", "enum": list(ids)}


def locate(op_text: str, sites: list[dict[str, str]], *, k: int = 5) -> Question:
    lines = [f"{s['id']}: {s['where']}\n    {s['snippet']}" for s in sites]
    prompt = (f"{op_text}\n\nWhere in the library must code change to implement this behaviour? Candidate functions "
              f"(id: file and function, then its first line):\n" + "\n".join(lines) +
              f"\n\nRank the {k} most likely sites, most likely first.")
    schema = {"type": "object", "required": ["ranking"], "additionalProperties": False, "properties": {
        "ranking": {"type": "array", "minItems": 1, "maxItems": k, "items": {
            "type": "object", "required": ["id", "reason"], "additionalProperties": False,
            "properties": {"id": _enum([s["id"] for s in sites]), "reason": {"type": "string", "maxLength": 160}}}}}}
    return Question("locate", prompt, schema, [s["id"] for s in sites])


def template(op_text: str, site_text: str, templates: list[dict[str, str]], *, k: int = 4) -> Question:
    lines = [f"{t['id']}: {t['what']}" for t in templates]
    prompt = (f"{op_text}\n\nThe change goes in this function:\n{site_text}\n\nWhich kind of edit implements it? "
              f"Edit kinds:\n" + "\n".join(lines) + f"\n\nRank up to {k}, most likely first.")
    schema = {"type": "object", "required": ["ranking"], "additionalProperties": False, "properties": {
        "ranking": {"type": "array", "minItems": 1, "maxItems": k, "items": _enum([t["id"] for t in templates])}}}
    return Question("template", prompt, schema, [t["id"] for t in templates])


def fill(op_text: str, site_text: str, slot: str, options: list[dict[str, str]], *, k: int = 3) -> Question:
    """P4-D20: a ranking of up to ``k`` edits (one question orders the first ``k`` checks of the block)."""
    lines = [f"{o['id']}: {o['text']}" for o in options]
    prompt = (f"{op_text}\n\nIn this function:\n{site_text}\n\nWhich edit is right ({slot})? Options:\n" +
              "\n".join(lines) + f"\n\nRank the {k} most likely edits, most likely first.")
    schema = {"type": "object", "required": ["ranking"], "additionalProperties": False, "properties": {
        "ranking": {"type": "array", "minItems": 1, "maxItems": k, "items": {
            "type": "object", "required": ["id", "reason"], "additionalProperties": False,
            "properties": {"id": _enum([o["id"] for o in options]), "reason": {"type": "string", "maxLength": 120}}}}}}
    return Question("fill", prompt, schema, [o["id"] for o in options])


def assign(op_text: str, ops: list[dict[str, str]], sites: list[dict[str, str]]) -> Question:
    prompt = (f"{op_text}\n\nOperations:\n" + "\n".join(f"{o['id']}: {o['text']}" for o in ops) +
              "\n\nSites:\n" + "\n".join(f"{s['id']}: {s['where']}" for s in sites) +
              "\n\nAssign each operation to the site where its code goes.")
    schema = {"type": "object", "required": ["assignments"], "additionalProperties": False, "properties": {
        "assignments": {"type": "array", "minItems": 1, "maxItems": len(ops), "items": {
            "type": "object", "required": ["op", "site"], "additionalProperties": False,
            "properties": {"op": _enum([o["id"] for o in ops]), "site": _enum([s["id"] for s in sites])}}}}}
    return Question("assign", prompt, schema, [s["id"] for s in sites], extra_ids=[o["id"] for o in ops])


def diagnose(op_text: str, failure: str, decisions: list[dict[str, str]]) -> Question:
    prompt = (f"{op_text}\n\nThe generator built a patch from these decisions:\n" +
              "\n".join(f"{d['id']}: {d['text']}" for d in decisions) +
              f"\n\nThe tests then failed:\n{failure}\n\nWhich decision is most likely wrong?")
    schema = {"type": "object", "required": ["decision", "reason"], "additionalProperties": False, "properties": {
        "decision": _enum([d["id"] for d in decisions]), "reason": {"type": "string", "maxLength": 160}}}
    return Question("diagnose", prompt, schema, [d["id"] for d in decisions])


def check(q: Question, text: str | None) -> tuple[Any, str | None]:
    """(the answer's ids, None) or (None, why the answer is invalid)."""
    if text is None or not text.strip():
        return None, "no answer"
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
        body = body.rsplit("```", 1)[0]
    try:
        obj = json.loads(body)
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc.msg}"
    if not isinstance(obj, dict):
        return None, "not an object"
    ok = set(q.ids)
    if q.kind in ("locate", "fill"):
        rk = obj.get("ranking")
        if not isinstance(rk, list) or not rk:
            return None, "no ranking"
        ids = []
        for r in rk:
            i = r.get("id") if isinstance(r, dict) else None
            if i not in ok:
                return None, f"unknown id {i!r}"
            if i not in ids:
                ids.append(i)
        return ids, None
    if q.kind == "template":
        rk = obj.get("ranking")
        if not isinstance(rk, list) or not rk or any(i not in ok for i in rk):
            return None, f"unknown or missing ids {rk!r}"[:200]
        return list(dict.fromkeys(rk)), None
    if q.kind == "diagnose":
        c = obj.get("decision")
        return ([c], None) if c in ok else (None, f"unknown id {c!r}")
    if q.kind == "assign":
        out = []
        for a in obj.get("assignments") or []:
            if not isinstance(a, dict) or a.get("op") not in q.extra_ids or a.get("site") not in ok:
                return None, f"unknown ids in {a!r}"[:200]
            out.append((a["op"], a["site"]))
        return (out, None) if out else (None, "no assignments")
    return None, f"unknown question kind {q.kind}"
