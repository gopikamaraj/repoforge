"""Phase 1 Stage 7: the four new task specs (human-authored; specgen is a typing aid). Pin: click 8.5.1.

1. option-example     help-record feature: Option(example=...) adds "e.g. <example>" to the help record.
2. env-presence       flag activation: Option(env_presence=True) makes any non-empty envvar value activate a flag.
3. envvar-first       declaration-time check + invocation rule: Option(envvar_first=True) prefers the envvar over
                      the command line; declaring it without an envvar is a TypeError.
4. envvar-default     interacting: Option(envvar_default=True) on a flag: the envvar (by presence) supplies the
                      default, below the command line and the default map, and the help record says so.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from specgen import source_ops, write  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "specs" / "click" / "new-p1"
PIN = {"adapter": "click", "commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "tag": "8.5.1"}
HDR = "Phase 1 Stage 7: new task spec (human-authored by this session). Pin click 8.5.1."


def kw(name: str, value_type: str, doc: str) -> dict:
    return {"kind": "new_parameter", "owner": "Option", "name": name, "value_type": value_type,
            "signature": f"click.Option(..., {name}={'False' if value_type == 'bool' else 'None'})", "doc": doc}


def help_frags(params: list[str], extra: list[dict]) -> list[dict]:
    return [{"id": "help_names", "op": "help_fragment", "slot": "names", "params": params},
            {"id": "help_text", "op": "help_fragment", "slot": "help", "params": params}, *extra]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. option-example ---------------------------------------------------------------------------
    params = [
        {"name": "timeout", "decls": ["-t", "--timeout"], "type": "int", "default": 30,
         "attrs": {"help": "Seconds to wait.", "show_default": True}, "api_args": {"example": "90"}},
        {"name": "user", "decls": ["--user"], "api_args": {"example": "alice"}},
        {"name": "mode", "decls": ["--mode"], "type": "Choice", "type_args": {"choices": ["fast", "slow"]},
         "envvar": "APP_MODE", "attrs": {"help": "Mode.", "show_envvar": True}, "api_args": {"example": "fast"}},
        {"name": "plain", "decls": ["--plain"], "attrs": {"help": "No example."}},
    ]
    names = [p["name"] for p in params]
    ops = help_frags(names, [
        {"id": "help_envvar", "op": "help_fragment", "slot": "extra", "key": "envvar", "template": "env var: {value}",
         "params": names},
        {"id": "help_default", "op": "help_fragment", "slot": "extra", "key": "default",
         "template": "default: {value}", "params": names},
        {"id": "help_example", "op": "help_fragment", "slot": "extra", "key": "attr", "attr": "example",
         "template": "e.g. {value}", "params": names}])
    ops.append({"id": "mode_choice", "op": "validate", "param": "mode", "after": ["mode_src"],
                "predicate": {"kind": "one_of", "values": ["fast", "slow"]}, "on_error": "bad_mode"})
    ops.append({"id": "bad_mode", "op": "format_error", "error_class": "bad_parameter",
                "template": "{value} is not one of {choices}.", "fields": {"value": "raw.repr", "choices": "choices.repr"}})
    write(OUT / "option-example.ir.yaml", HDR,
          {"id": "option-example", "kind": "feature", "title": "Options can show an example value in their help",
           "summary": "Option gains example=. When it is set, the option's help record (get_help_record) ends its "
                      "bracketed extra list with 'e.g. <example>', after the env var and default items.",
           "repo": PIN}, params, ops,
          [{"rule": "The example is not validated against the option's type",
            "why": "Not part of the feature; nothing checks it."}],
          api=[kw("example", "str", "An example value shown at the end of the option's help, as 'e.g. <example>'.")])

    # 2. env-presence -----------------------------------------------------------------------------
    params = [
        {"name": "upper", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "envvar": "APP_UPPER",
         "api_args": {"env_presence": True}},
        {"name": "shout", "decls": ["--shout"], "kind": "flag", "envvar": "APP_SHOUT",
         "api_args": {"env_presence": True}},
        {"name": "quiet", "decls": ["--quiet"], "kind": "flag", "envvar": "APP_QUIET"},
    ]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "env": "flag_value_if_set",
            "after": [f"{p['name']}_cli"]} for p in params[:2]]
    # Stage 7 retry 1 (P1-D11): the declaration rule; without it the spec had one killable mutant only.
    ops.append({"id": "presence_needs_envvar", "op": "declare_check",
                "when": [{"attr": "env_presence", "is": True}, {"attr": "envvar", "is": None}],
                "error_class": "TypeError", "template": "'env_presence' requires 'envvar' to be set."})
    write(OUT / "env-presence.ir.yaml", HDR,
          {"id": "env-presence", "kind": "feature", "title": "Flags can be activated by the mere presence of their envvar",
           "summary": "Option gains env_presence=. For a flag with env_presence=True, any non-empty value of its "
                      "environment variable activates the flag (it takes its flag value), instead of being read as "
                      "a boolean word. The command line still wins over the environment. Declaring "
                      "env_presence=True on an option without an envvar raises TypeError.",
           "repo": PIN}, params, ops,
          [{"rule": "env_presence on a non-flag option", "why": "Not specified; not tested."}],
          api=[kw("env_presence", "bool", "When True and the option is a flag, any non-empty value of its "
                                          "environment variable activates it.")])

    # 3. envvar-first ------------------------------------------------------------------------------
    region = {"name": "region", "decls": ["--region"], "envvar": "APP_REGION", "api_args": {"envvar_first": True}}
    zone = {"name": "zone", "decls": ["--zone"], "envvar": "APP_ZONE"}
    ops = [o for o in source_ops(region) if o["op"] == "read_source"]
    ops.append({"id": "region_src", "op": "resolve_precedence", "param": "region",
                "order": ["env", "cli", "config", "default"],
                "after": ["region_cli", "region_env", "region_con", "region_def"]})
    ops += source_ops(zone)
    ops.append({"id": "first_needs_envvar", "op": "declare_check",
                "when": [{"attr": "envvar_first", "is": True}, {"attr": "envvar", "is": None}],
                "error_class": "TypeError", "template": "'envvar_first' requires 'envvar' to be set."})
    from specgen import write as w2
    doc = {"id": "envvar-first", "kind": "feature",
           "title": "An option can prefer its environment variable over the command line",
           "summary": "Option gains envvar_first=. With envvar_first=True a non-empty environment variable wins "
                      "over the command line (then the default map, then the default). Declaring envvar_first=True "
                      "on an option without an envvar raises TypeError.", "repo": PIN}
    _write_raw(OUT / "envvar-first.ir.yaml", HDR, doc, [region, zone], ops,
               [kw("envvar_first", "bool", "When True, the option's environment variable takes precedence over the "
                                           "command line.")])

    # 4. envvar-default ------------------------------------------------------------------------------
    color = {"name": "color", "decls": ["--color"], "kind": "flag", "flag_value": "always", "envvar": "APP_COLOR",
             "attrs": {"help": "Colour output."}, "api_args": {"envvar_default": True}}
    pager = {"name": "pager", "decls": ["--pager"], "kind": "flag", "envvar": "APP_PAGER",
             "api_args": {"envvar_default": True}}
    fast = {"name": "fast", "decls": ["--fast"], "kind": "flag", "envvar": "APP_FAST", "attrs": {"help": "Go fast."}}
    ops = []
    for p in (color, pager):
        n = p["name"]
        ops += [o for o in source_ops(p) if o["op"] == "read_source"]
        ops.append({"id": f"{n}_src", "op": "resolve_precedence", "param": n, "order": ["cli", "config", "env", "default"],
                    "after": [f"{n}_cli", f"{n}_con", f"{n}_env", f"{n}_def"]})
        ops.append({"id": f"{n}_act", "op": "activate", "param": n, "env": "flag_value_if_set", "after": [f"{n}_cli"]})
    ops += source_ops(fast)
    ops += help_frags(["color", "pager", "fast"], [
        {"id": "help_env_default", "op": "help_fragment", "slot": "extra", "key": "attr", "attr": "envvar",
         "template": "default from {value}", "params": ["color", "pager", "fast"], "when": [{"attr": "envvar_default"}]}])
    doc = {"id": "envvar-default", "kind": "feature",
           "title": "A flag's environment variable can act as its default",
           "summary": "Option gains envvar_default=. For a flag with envvar_default=True the environment variable "
                      "supplies the default: the command line and the default map win over it, any non-empty value "
                      "activates the flag, and the help record ends with 'default from <ENVVAR>'.", "repo": PIN}
    _write_raw(OUT / "envvar-default.ir.yaml", HDR, doc, [color, pager, fast], ops,
               [kw("envvar_default", "bool", "When True on a flag, its environment variable supplies the default "
                                             "(below the command line and the default map) and activates the flag by "
                                             "presence.")])
    return 0


def _write_raw(path: Path, header: str, meta: dict, params: list[dict], ops: list[dict], api: list[dict]) -> None:
    import yaml

    doc = {"schema_version": "repoforge-ir/1", **meta, "provenance": "human-authored", "api": api,
           "command": {"name": "cli", "params": params}, "ops": ops, "unexpressed": []}
    path.write_text("".join(f"# {ln}\n" for ln in header.splitlines()) + yaml.safe_dump(doc, sort_keys=False, width=110),
                    encoding="utf-8", newline="\n")


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
