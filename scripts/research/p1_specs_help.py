"""Phase 1 Stage 5: write the dev-set help-record replay specs (human-authored; specgen is a typing aid).

Each spec states the help records at its commit C, read from C's CHANGES entry and tests (dev set only).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from specgen import write  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "specs" / "click" / "replay"


def full(sha: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT / "workspace" / "click-full"), "rev-parse", sha],
                          capture_output=True, text=True, check=True).stdout.strip()


def frags(params: list[str], *, default: dict | None = None, help_: dict | None = None, names: dict | None = None,
          extra_ops: list[dict] | None = None) -> list[dict]:
    ops = [{"id": "help_names", "op": "help_fragment", "slot": "names", "params": params, **(names or {})},
           {"id": "help_text", "op": "help_fragment", "slot": "help", "params": params, **(help_)}]
    if default is not None:
        ops.append({"id": "help_default", "op": "help_fragment", "slot": "extra", "key": "default",
                    "template": "default: {value}", "params": params, **default})
    return ops + (extra_ops or [])


def spec(sha: str, subject: str, title: str, summary: str, params: list[dict], ops: list[dict],
         unexpressed: list[dict] | None = None, api: list[dict] | None = None) -> None:
    write(OUT / f"{sha}.ir.yaml",
          f"Phase 1 replay spec for click {sha} \"{subject}\".\n"
          "Provenance: human-authored (this session), from the commit's CHANGES entry and tests (dev set).",
          {"id": f"r-{sha}", "kind": "bugfix", "title": title, "summary": summary,
           "repo": {"adapter": "click", "commit": full(sha), "tag": ""}},
          params, ops, unexpressed, api=api)


def main() -> int:
    # 61f8101f: an empty-string default is shown as ""
    p = [{"name": "limit", "decls": ["--limit"], "default": "", "attrs": {"show_default": True, "help": "Limit."}},
         {"name": "label", "decls": ["--label"], "default": "x", "attrs": {"show_default": True}},
         {"name": "count", "decls": ["-c", "--count"], "type": "int", "default": 1, "attrs": {"show_default": True}},
         {"name": "shout", "decls": ["--shout"], "secondary": ["--no-shout"], "kind": "flag", "default": False,
          "attrs": {"show_default": True}}]
    names = [x["name"] for x in p]
    spec("61f8101f", "Fix printing of default option value to handle empty strings",
         "An empty-string default is shown as \"\" in help",
         "With show_default, a default of the empty string is rendered as \"\" in the option's help record.",
         p, frags(names[:3], help_={}, default={"default_from": "default_map", "render": {"empty_string": "quoted"}},
                  extra_ops=[{"id": "help_names_switch", "op": "help_fragment", "slot": "names", "params": ["shout"]},
                             {"id": "help_text_switch", "op": "help_fragment", "slot": "help", "params": ["shout"]},
                             # a boolean switch still renders its declared default here (bf1e8be9 changes it)
                             {"id": "help_default_switch", "op": "help_fragment", "slot": "extra", "key": "default",
                              "template": "default: {value}", "params": ["shout"], "default_from": "declared"}]))

    # 144f3701: Option.show_default overrides Context.show_default
    p = [{"name": f"a{i}", "decls": [f"-{chr(97 + i)}"], "type": "int", "default": 1,
          "attrs": {"help": "value", **({} if v == "unset" else {"show_default": v})}}
         for i, v in enumerate(["unset", False, True, "one"])]
    spec("144f3701", "Option.show_default now overrides Context.show_default",
         "Option.show_default overrides Context.show_default",
         "Whether an option's help shows its default is decided by the option's show_default when it is set, "
         "and only otherwise by the context's show_default.", p,
         frags([x["name"] for x in p], help_={}, default={"settings_order": ["option", "context"]}))

    # bf1e8be9: a boolean switch's help default follows default_map
    p = [{"name": "name", "decls": ["--name"], "secondary": ["--no-name"], "kind": "flag",
          "attrs": {"show_default": True, "help": "name flag"}}]
    spec("bf1e8be9", "show correct value for flag default when using default_map",
         "A boolean switch's help default follows default_map",
         "The default shown in a --flag/--no-flag option's help is taken from the context's default_map when "
         "it has a value for the option.", p,
         frags(["name"], help_={}, default={"default_from": "default_map"}))

    # 00393594: a space between the help text and the deprecation label
    p = [{"name": "basket", "decls": ["--basket"], "attrs": {"help": "Pack the basket.", "deprecated": True}},
         {"name": "crate", "decls": ["--crate"], "attrs": {"help": "Pack the crate.", "deprecated": "USE THE BOX"}},
         {"name": "box", "decls": ["--box"], "attrs": {"deprecated": True}}]
    spec("00393594", "Add missing space between option help text and deprecation label (#3423)",
         "One space separates an option's help text and its deprecation label",
         "A deprecated option's help is its help text, one space, then (DEPRECATED) or (DEPRECATED: reason).",
         p, frags([x["name"] for x in p], help_={"label_separator": " "}))

    # 2c70a0c1: Option itself dedents its help text (not only the @option decorator)
    p = [{"name": "text", "decls": ["--text"], "attrs": {"help": "\n    First line.\n\n    Second line.\n    "}},
         {"name": "flat", "decls": ["--flat"], "attrs": {"help": "Already flat."}}]
    spec("2c70a0c1", "Option calls cleandoc on help instead of @option",
         "Option cleans the indentation of its help text",
         "Help text given to Option is dedented with inspect.cleandoc, the same as through @option.", p,
         frags([x["name"] for x in p], help_={"dedent": True}),
         [{"rule": "The record is the same whether the option is built by @option or by Option(...)",
           "why": "The test renderer builds the fixture with decorators; direct construction is covered by "
                  "the help tests' direct variant."}])

    # 684b3f5b: arguments accept help and have a help record
    p = [{"name": "name", "kind": "argument", "attrs": {"help": "The name to print"}},
         {"name": "count", "decls": ["--count"], "type": "int", "default": 1, "attrs": {"help": "number of greetings"}}]
    spec("684b3f5b", "Add help parameter to arguments", "Arguments accept help and have a help record",
         "click.Argument accepts help=; its help record is (metavar, help).", p,
         frags(["name", "count"], help_={}),
         [{"rule": "--help prints a 'Positional arguments' section before 'Options' when an argument has help",
           "why": "Screen layout is the formatter's (P1-D10): outside the help-record oracle."}])

    # 271effb3: Option.get_help_spec returns the left part, even for a hidden option
    p = [{"name": "verbose", "decls": ["-v", "--verbose"], "kind": "flag"},
         {"name": "config", "decls": ["--config"]},
         {"name": "color", "decls": ["--color"], "secondary": ["--no-color"], "kind": "flag"},
         {"name": "secret", "decls": ["--secret"], "attrs": {"hidden": True}}]
    spec("271effb3", "Add `Option.get_help_spec` to return the option's help left part",
         "Option.get_help_spec returns the help record's left part, even when hidden",
         "Option gains get_help_spec(ctx): the option strings and metavar of its help record. A hidden option "
         "still has a spec, while get_help_record returns None for it.", p,
         frags([x["name"] for x in p], help_={},
               extra_ops=[{"id": "help_hidden", "op": "help_fragment", "slot": "hidden", "params": ["secret"]}]),
         api=[{"kind": "new_function", "owner": "Option", "name": "get_help_spec",
               "signature": "Option.get_help_spec(ctx) -> str", "returns_help": "left",
               "doc": "The left column of the option's help record."}])
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
