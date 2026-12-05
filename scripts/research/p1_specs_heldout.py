"""Phase 1 Stage 8.2: held-out replay specs, written ONLY from each commit's message and CHANGES entry
(docs/research/phase1/evidence/08/read/<sha8>.txt), without its diff and without its tests.

Human-authored by this session. Note on independence: the author has read the dev-set commits, Phase 0's
material and click's code at the pin, so general knowledge of click carries over; the held-out diffs and tests
were not opened before the replays (PROGRESS.md records this).

Commits with no spec (cannot be written with the frozen catalogue; classified after the diff is opened):
  607316f9 prompt rendering; 06b15883 Path(executable=); 28082793 callable default with __str__;
  662a30e4 ctx.invoke defaults; ffebd597 (no CHANGES entry: the new message is unknown; command-level check).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from specgen import source_ops, write  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "specs" / "click" / "heldout"
NOT_WRITTEN = {
    "607316f9": "prompt: the catalogue has no prompt source or prompt rendering (Stage 6 stretch not built)",
    "06b15883": "fs-predicate: validate has no filesystem predicates (not added: 0 dev commits, stopping rule)",
    "28082793": "callable-default: the IR value domain has no callable objects (a default with __call__/__str__)",
    "662a30e4": "ctx-invoke-source: the invocation model has no ctx.invoke path",
    "ffebd597": "no CHANGES entry and a one-line message: the clarified message text is unknown, and the check "
                "spans two options of a command (declare_check is per option)",
}


def full(sha: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT / "workspace" / "click-full"), "rev-parse", sha],
                          capture_output=True, text=True, check=True).stdout.strip()


def meta(sha: str, kind: str, title: str, summary: str) -> dict:
    return {"id": f"h-{sha}", "kind": kind, "title": title, "summary": summary,
            "repo": {"adapter": "click", "commit": full(sha), "tag": ""}}


HDR = ("Phase 1 Stage 8 held-out replay spec for click {sha}, written only from the commit message and its\n"
       "CHANGES entry (evidence/08/read/{sha}.txt). Provenance: human-authored (this session).")


def help_ops(params: list[str], *, default: dict | None = None, envvar: bool = False) -> list[dict]:
    ops = [{"id": "help_names", "op": "help_fragment", "slot": "names", "params": params},
           {"id": "help_text", "op": "help_fragment", "slot": "help", "params": params}]
    if envvar:
        ops.append({"id": "help_envvar", "op": "help_fragment", "slot": "extra", "key": "envvar",
                    "template": "env var: {value}", "params": params})
    if default is not None:
        ops.append({"id": "help_default", "op": "help_fragment", "slot": "extra", "key": "default",
                    "template": "default: {value}", "params": params, **default})
    return ops


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # c53d3732: an empty envvar shows the same help and error as no envvar (sequence part not expressible)
    params = [{"name": "foo", "decls": ["--foo"], "envvar": "", "attrs": {"show_envvar": True, "help": "Foo.", "required": True}},
              {"name": "bar", "decls": ["--bar"], "envvar": "APP_BAR", "attrs": {"show_envvar": True, "help": "Bar.", "required": True}}]
    ops = help_ops(["foo", "bar"], envvar=True)
    ops += [{"id": f"{p['name']}_req", "op": "validate", "param": p["name"], "predicate": {"kind": "required"},
             "after": [f"{p['name']}_src"], "on_error": "missing"} for p in params]
    ops.append({"id": "missing", "op": "format_error", "error_class": "usage", "template": "Missing option {hint}{env}.",
                "fields": {"hint": "param.opts"},
                "conditional": {"env": {"when": [{"attr": "show_envvar"}, {"attr": "envvar"}],
                                        "template": " (env var: '{envvar}')"}}})
    write(OUT / "c53d3732.ir.yaml", HDR.format(sha="c53d3732"),
          meta("c53d3732", "bugfix", "An empty envvar is shown like no envvar",
               "With show_envvar=True, an option whose envvar is empty shows the same help and error message as one "
               "without an envvar: no '[env var: ]' in help and no env-var hint in the error."),
          params, ops, [{"rule": "An envvar sequence prints all its variables in the error message",
                         "why": "ParamSpec.envvar is a single string; envvar sequences are not in the IR."}])

    # bb7be1f6: revert of 6c4a77ba: default=True resolves to flag_value for every flag again
    params = [{"name": "cache", "decls": ["--no-cache"], "kind": "flag", "flag_value": False, "default": True},
              {"name": "case", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "default": True},
              {"name": "verbose", "decls": ["--verbose"], "kind": "flag", "default": True}]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "default_true_sentinel": "all-flags",
            "after": [f"{p['name']}_cli"]} for p in params]
    write(OUT / "bb7be1f6.ir.yaml", HDR.format(sha="bb7be1f6"),
          meta("bb7be1f6", "change", "default=True resolves to flag_value for every flag (revert)",
               "Reverts 6c4a77ba: a flag with a flag_value and default=True defaults to its flag_value, whether or "
               "not it is a boolean flag."), params, ops)

    # 1c20dc6e: two flags sharing a parameter; the one with a default wins whatever the declaration order
    params = [{"name": "a_first", "dest": "mode", "decls": ["--fast"], "kind": "flag", "flag_value": "fast"},
              {"name": "a_second", "dest": "mode", "decls": ["--slow"], "kind": "flag", "flag_value": "slow",
               "default": "slow"},
              {"name": "b_first", "dest": "level", "decls": ["--high"], "kind": "flag", "flag_value": "high",
               "default": "high"},
              {"name": "b_second", "dest": "level", "decls": ["--low"], "kind": "flag", "flag_value": "low"}]
    ops = [{"id": "mode_slot", "op": "merge", "dest": "mode", "params": ["a_first", "a_second"],
            "policy": "explicit-over-default", "after": ["a_first_src", "a_second_src"]},
           {"id": "level_slot", "op": "merge", "dest": "level", "params": ["b_first", "b_second"],
            "policy": "explicit-over-default", "after": ["b_first_src", "b_second_src"]}]
    write(OUT / "1c20dc6e.ir.yaml", HDR.format(sha="1c20dc6e"),
          meta("1c20dc6e", "bugfix", "Shared-parameter flags keep the first explicit default, in any order",
               "When two flags point at the same parameter and only one has a default, that default is the "
               "parameter's value when neither is given, whichever flag is declared first."), params, ops,
          [{"rule": "'first non-UNSET default' when both flags declare a default",
            "why": "Encoded with the closest policy (explicit-over-default; its ties are last-wins, the message says "
                   "first): the message only describes the one-default case."}])

    # 06847da9: legacy case: a flag with flag_value and default=True defaults to its flag_value
    params = [{"name": "case", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "default": True},
              {"name": "cache", "decls": ["--no-cache"], "kind": "flag", "flag_value": False, "default": True},
              {"name": "name", "decls": ["--name"], "default": None}]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "default_true_sentinel": "all-flags",
            "after": [f"{p['name']}_cli"]} for p in params[:2]]
    write(OUT / "06847da9.ir.yaml", HDR.format(sha="06847da9"),
          meta("06847da9", "change", "default=True on a flag still defaults to its flag_value",
               "default is passed through as given (any type, including None), except for flag options, where "
               "default=True keeps the legacy meaning: default to the flag_value."), params, ops)

    # 9caedb92: a flag's envvar is read as a boolean word, then reconciled with flag_value
    params = [{"name": "upper", "decls": ["--upper"], "kind": "flag", "flag_value": "upper", "envvar": "UPPER"},
              {"name": "shout", "decls": ["--shout"], "kind": "flag", "envvar": "SHOUT"}]
    ops = [{"id": f"{p['name']}_act", "op": "activate", "param": p["name"], "unset_flag_value": "not_default",
            "default_true_sentinel": "non-bool-truthy", "env": "bool", "after": [f"{p['name']}_cli"]} for p in params]
    write(OUT / "9caedb92.ir.yaml", HDR.format(sha="9caedb92"),
          meta("9caedb92", "bugfix", "A flag's envvar is parsed as a boolean and reconciled with flag_value",
               "For flag options the environment variable is normalised as a boolean word: a true word activates "
               "the flag (its flag_value), a false word does not."), params, ops)

    # 1a4d8c1b: show_choices=False shows the type name as the Choice metavar
    params = [{"name": "fruit", "decls": ["--fruit"], "type": "Choice", "type_args": {"choices": ["apple", "pear"]},
               "attrs": {"show_choices": False, "help": "Fruit."}},
              {"name": "veg", "decls": ["--veg"], "type": "Choice", "type_args": {"choices": ["leek", "kale"]},
               "attrs": {"help": "Veg."}}]
    ops = help_ops(["fruit", "veg"])
    ops += [{"id": f"{p['name']}_ok", "op": "validate", "param": p["name"], "after": [f"{p['name']}_src"],
             "predicate": {"kind": "one_of", "values": p["type_args"]["choices"]}, "on_error": "bad"} for p in params]
    ops.append({"id": "bad", "op": "format_error", "error_class": "bad_parameter",
                "template": "{value} is not one of {choices}.", "fields": {"value": "raw.repr", "choices": "choices.repr"}})
    write(OUT / "1a4d8c1b.ir.yaml", HDR.format(sha="1a4d8c1b"),
          meta("1a4d8c1b", "bugfix", "Choice metavar with show_choices=False",
               "In help, a Choice option with show_choices=False shows the type's name instead of the choices."),
          params, ops, [{"rule": "the metavar becomes the ParamType name",
                         "why": "The help oracle's metavar has no show_choices rule (written anyway: replay decides)."}])

    # 3d029e03: a count option's help shows no default range
    params = [{"name": "verbose", "decls": ["-v", "--verbose"], "count": True, "attrs": {"help": "Verbosity."}},
              {"name": "name", "decls": ["--name"], "attrs": {"help": "Name."}}]
    write(OUT / "3d029e03.ir.yaml", HDR.format(sha="3d029e03"),
          meta("3d029e03", "bugfix", "A count option's help hides its default range",
               "An option with count=True does not show '[x>=0]' in its help text."), params, help_ops(["verbose", "name"]),
          [{"rule": "the [x>=0] range item", "why": "The help oracle has no range item at all, so it states the fixed "
                                                    "behaviour only by omission."}])

    # 2cc7244b: a single boolean flag with show_default shows its default only when it is True
    params = [{"name": "verbose", "decls": ["--verbose"], "kind": "flag", "default": False,
               "attrs": {"show_default": True, "help": "Verbose."}},
              {"name": "color", "decls": ["--color"], "kind": "flag", "default": True,
               "attrs": {"show_default": True, "help": "Color."}},
              {"name": "name", "decls": ["--name"], "default": "x", "attrs": {"show_default": True}}]
    write(OUT / "2cc7244b.ir.yaml", HDR.format(sha="2cc7244b"),
          meta("2cc7244b", "bugfix", "A single boolean flag hides a False default",
               "With show_default=True a single (no secondary) boolean flag shows its default only if it is True."),
          params, help_ops(["verbose", "color", "name"], default={"render": {"bool_flag_false": "hidden"}}))

    # 8967b81b: an empty multiple default is not shown
    params = [{"name": "tags", "decls": ["--tag"], "multiple": True, "default": [], "attrs": {"show_default": True}},
              {"name": "labels", "decls": ["--label"], "multiple": True, "default": ["a", "b"],
               "attrs": {"show_default": True}}]
    write(OUT / "8967b81b.ir.yaml", HDR.format(sha="8967b81b"),
          meta("8967b81b", "bugfix", "An empty multiple default is not shown",
               "With show_default, an option with multiple=True and an empty default shows no default in help."),
          params, help_ops(["tags", "labels"], default={}))
    (OUT / "NOT_WRITTEN.json").write_text(__import__("json").dumps(NOT_WRITTEN, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
