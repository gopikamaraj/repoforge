"""Typing aid for hand-written replay specs (Phase 1): expands the standard source boilerplate.

A spec written with this aid is still ``human-authored``: the author chooses every parameter, every rule
operation and every value; the aid only writes the ``read_source`` + ``resolve_precedence`` ops for click's
always-read sources (the platform lint's list), which every parameter needs.

Usage (from Python): ``write(path, header, meta, params, extra_ops, unexpressed)``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def sources_for(p: dict[str, Any]) -> list[str]:
    return ["cli", *(["env"] if p.get("envvar") else []), "config", "default"]


def source_ops(p: dict[str, Any], *, none_is_unset: bool = False) -> list[dict[str, Any]]:
    n = p["name"]
    srcs = sources_for(p)
    ops: list[dict[str, Any]] = []
    for s in srcs:
        o: dict[str, Any] = {"id": f"{n}_{s[:3]}", "op": "read_source", "param": n, "source": s}
        if s == "default" and none_is_unset:
            o["none_is_unset"] = True
        ops.append(o)
    ops.append({"id": f"{n}_src", "op": "resolve_precedence", "param": n, "order": srcs,
                "after": [f"{n}_{s[:3]}" for s in srcs]})
    return ops


def write(path: str | Path, header: str, meta: dict[str, Any], params: list[dict[str, Any]],
          extra_ops: list[dict[str, Any]], unexpressed: list[dict[str, str]] | None = None,
          none_is_unset: bool = False, api: list[dict[str, Any]] | None = None,
          command_extra: dict[str, Any] | None = None, phases: dict[str, Any] | None = None) -> None:
    ops: list[dict[str, Any]] = []
    for p in params:
        if p.get("kind") == "argument" and not p.get("sources", True):
            continue
        ops += source_ops(p, none_is_unset=none_is_unset)
    ops += extra_ops
    doc: dict[str, Any] = {"schema_version": "repoforge-ir/1", **meta, "provenance": "human-authored"}
    if api:
        doc["api"] = api
    doc["command"] = {"name": "cli", "params": params, **(command_extra or {})}
    doc["ops"] = ops
    if phases:
        doc.update(phases)
    doc["unexpressed"] = unexpressed or []
    text = "".join(f"# {ln}\n" for ln in header.strip().splitlines()) + yaml.safe_dump(
        doc, sort_keys=False, allow_unicode=True, width=110)
    Path(path).write_text(text, encoding="utf-8", newline="\n")
