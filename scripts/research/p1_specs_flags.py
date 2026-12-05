"""Phase 1 Stage 3: write the dev-set flag-activation replay specs (human-authored; specgen is a typing aid).

Each spec states the behaviour at its commit C, read from C's CHANGES entry and C's tests (dev set only).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from specgen import write  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "specs" / "click" / "replay"


def sentinel_spec(sha: str, full: str, subject: str) -> None:
    params = [
        # boolean flag whose flag_value is False and default True: default=True is a literal value
        {"name": "cache", "decls": ["--no-cache"], "kind": "flag", "flag_value": False, "default": True},
        # non-boolean flag with default=True: "active by default", resolves to flag_value
        {"name": "case", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "default": True},
        # boolean flag, default True, no flag_value
        {"name": "verbose", "decls": ["--verbose"], "kind": "flag", "default": True},
    ]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"],
            "default_true_sentinel": "non-bool-flags", "after": [f"{p['name']}_cli"]} for p in params]
    write(OUT / f"{sha}.ir.yaml",
          f"Phase 1 replay spec for click {sha} \"{subject}\".\n"
          "Provenance: human-authored (this session), from the commit's CHANGES entry and tests (dev set).",
          {"id": f"r-{sha}", "kind": "bugfix",
           "title": "default=True means 'active by default' only for non-boolean flags",
           "summary": "For a non-boolean flag, default=True resolves to its flag_value. For a boolean flag, "
                      "default=True is returned as the literal True, so flag_value=False, default=True gives True "
                      "when the flag is not given and False when it is.",
           "repo": {"adapter": "click", "commit": full, "tag": ""}},
          params, ops,
          [{"rule": "callable flag_value is not instantiated when used as a default",
            "why": "Lazy evaluation of defaults (546f2851, Stage 6 stretch)."}])


def main() -> int:
    sentinel_spec("6c4a77ba", "6c4a77ba24854dab793a8ff72110a0a24c403c9f",
                  "Use `default=True` as a sentinel for non-boolean flags")
    sentinel_spec("c653ec82", "c653ec820093ed1dda41aae8d35bff7834b0344a",
                  "Reconcile default value passing and default activation")

    # 17874977: envvar with flag_value gives flag_value (click 8.2 dev, flags activate to `not default`)
    params = [
        {"name": "upper", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "envvar": "UPPER"},
        {"name": "shout", "decls": ["--shout"], "kind": "flag", "envvar": "SHOUT"},
    ]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "unset_flag_value": "not_default",
            "default_true_sentinel": "non-bool-truthy", "env": "flag_value_if_set", "after": [f"{p['name']}_cli"]}
           for p in params]
    write(OUT / "17874977.ir.yaml",
          "Phase 1 replay spec for click 17874977 \"Added functionality to set flag_value correctly when using "
          "envvar (#2788)\".\nProvenance: human-authored (this session), from CHANGES and tests (dev set).",
          {"id": "r-17874977", "kind": "bugfix", "title": "A flag's envvar gives its flag_value",
           "summary": "When a flag option has an envvar and a flag_value, any non-empty value of the environment "
                      "variable makes the option take its flag_value, instead of the variable's text.",
           "repo": {"adapter": "click", "commit": "1787497713fa389435ed732c9b26274c3cdc458d", "tag": ""}},
          params, ops)

    # aa6f3601: multiple + flag_value (optional-value option) uses flag_value, not a placeholder
    params = [
        {"name": "f", "decls": ["-f"], "flag_value": "flag", "multiple": True, "attrs": {"is_flag": False}},
        {"name": "g", "decls": ["-g"], "flag_value": "dflt", "attrs": {"is_flag": False}},
        {"name": "a", "decls": ["-a"]},
    ]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "unset_flag_value": "not_default",
            "default_true_sentinel": "none", "after": [f"{p['name']}_cli"]} for p in params[:2]]
    ops.append({"id": "f_acc", "op": "accumulate", "param": "f", "policy": "append", "after": ["f_src"]})
    write(OUT / "aa6f3601.ir.yaml",
          "Phase 1 replay spec for click aa6f3601 \"option with multiple and flag_value replaces internal "
          "placeholder\".\nProvenance: human-authored (this session), from CHANGES and tests (dev set).",
          {"id": "r-aa6f3601", "kind": "bugfix",
           "title": "Optional-value options with multiple=True use flag_value for bare occurrences",
           "summary": "An option with flag_value and is_flag=False takes an optional value: a bare occurrence "
                      "stands for flag_value. With multiple=True every bare occurrence adds flag_value.",
           "repo": {"adapter": "click", "commit": "aa6f36017e5132836ea8679a4143a08944fa5c8c", "tag": ""}},
          params, ops)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
