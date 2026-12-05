"""Stage 7: RQ1 annotations (made by this Claude Code session as annotator: SUBJECTIVE) and the report.

Each entry: commit prefix -> (verdict, ops used in the sketch graph, missing capability, note, certainty).
verdict: encodable | partially | not encodable | no behaviour change.
certainty: 1 (least sure) .. 3 (sure). The 10 least certain are flagged for the owner's review.
Writes docs/research/phase0/evidence/07-rq1.md.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "docs" / "research" / "phase0" / "evidence"

E, P, N, X = "encodable", "partially", "not encodable", "no behaviour change"
A: dict[str, tuple[str, list[str], str, str, int]] = {
    "c53d3732": (N, [], "help-render", "show_envvar text in help for a list / empty envvar: help output, no op renders help", 3),
    "405a5481": (N, [], "help-render", "moves `help=` to Parameter; arguments gain help text: API + help output", 3),
    "271effb3": (N, [], "help-render", "new Option.get_help_spec returns the help left column", 3),
    "047adef2": (N, [], "help-render", "order of --help option names: help/declaration, not invocation", 3),
    "8f300853": (N, [], "flag-activation", "internal flag reconciliation refactor; behaviour is flag_value/default activation, which no op models", 1),
    "684b3f5b": (N, [], "help-render", "help text for arguments", 3),
    "00393594": (N, [], "help-render", "spacing before the deprecation label in help", 3),
    "0f71fe77": (P, ["read_source", "resolve_precedence"], "shared-destination",
                 "two options writing one parameter name; precedence by source is expressible, the arbitration between options sharing a slot is not", 1),
    "831c8f09": (N, [], "command-dispatch", "NoSuchCommand with suggestions: subcommand lookup and fuzzy matching", 2),
    "d2e4a42f": (N, [], "type-inference", "inferring a ParamType from the default value: declaration-time", 2),
    "e3c08989": (X, [], "-", "codespell fixes in comments/docstrings", 3),
    "607316f9": (N, [], "prompt", "show_default string used in prompts: no prompt source or prompt rendering", 3),
    "c653ec82": (P, ["read_source", "resolve_precedence", "transform"], "flag-activation",
                 "default=True on a non-boolean flag resolves to flag_value: needs a 'map to activation value' transform", 2),
    "bb7be1f6": (P, ["read_source", "resolve_precedence", "transform"], "flag-activation", "revert of 6c4a77ba (same rule, removed)", 2),
    "6c4a77ba": (P, ["read_source", "resolve_precedence", "transform"], "flag-activation", "same rule as c653ec82", 2),
    "546f2851": (N, [], "callable-default", "callable flag_value must not be instantiated when used as default: evaluation laziness", 2),
    "1c20dc6e": (P, ["read_source", "resolve_precedence"], "shared-destination",
                 "UNSET vs explicit None defaults when several options share a name", 2),
    "a2456134": (P, ["read_source", "transform"], "flag-activation", "narrows the default=True -> flag_value alignment", 2),
    "b9abeaa3": (X, [], "-", "explanatory comments in Parameter", 2),
    "96e4c759": (X, [], "-", "explanatory comment about casting", 2),
    "06847da9": (P, ["read_source", "transform"], "flag-activation", "legacy alignment of default=True to flag_value", 2),
    "b64ea071": (P, ["read_source", "resolve_precedence"], "absent-vs-none-default",
                 "absence of a default vs a default of None (UNSET sentinel): read_source(default) has no 'absent' state", 1),
    "f2ae6799": (N, [], "help-render", "Enum default shown by value in help", 3),
    "9caedb92": (P, ["read_source", "resolve_precedence", "parse"], "flag-activation",
                 "envvar + flag_value + type reconciliation for flags; env-to-bool is expressible, activation value is not", 2),
    "1b0e19f5": (P, ["format_error"], "conditional-error-field",
                 "error hint omits '(env var: ...)' when no envvar: needs a conditional field in format_error", 1),
    "0b7a9acc": (N, [], "help-render", "customising the help option from its decorator", 3),
    "70c673d3": (N, [], "eager-order", "eagerness of the generated help option: processing order of eager params", 2),
    "4271fe28": (E, ["read_source", "validate", "format_error"], "-",
                 "Choice failure message via an overridable method: one_of + format_error with the choices field (the method itself is API shape)", 1),
    "17874977": (P, ["read_source", "resolve_precedence", "transform"], "flag-activation",
                 "envvar with flag_value yields flag_value: needs an activation-value transform", 2),
    "a6e0d293": (N, [], "prompt", "default hidden in prompts when show_default=False", 3),
    "1a4d8c1b": (N, [], "help-render", "Choice metavar when show_choices=False", 3),
    "26aa7bf3": (N, [], "help-render", "dedupe the --help option definition", 3),
    "bf1e8be9": (N, [], "help-render", "flag default shown correctly with default_map in help", 3),
    "61f8101f": (N, [], "help-render", "empty-string default printed as \"\" in help", 3),
    "61ee5802": (X, [], "-", "drop Python 3.7 (version_option uses importlib.metadata)", 3),
    "b36e3ede": (E, ["read_source", "resolve_precedence", "accumulate"], "-",
                 "multiple=True on flags: repeated flags collect a tuple, default () (accumulate append, no max)", 1),
    "daa2d8e4": (N, [], "declaration-check", "TypeError for is_flag + multiple: declaration-time", 3),
    "f2e579ab": (N, [], "completion", "shell completion of option values that start with a prefix", 3),
    "2c70a0c1": (N, [], "help-render", "help text dedented in Option instead of the decorator", 3),
    "144f3701": (N, [], "help-render", "Option.show_default overrides Context.show_default (settings precedence for help, not value sources)", 1),
    "06b15883": (P, ["read_source", "validate", "format_error"], "fs-predicate",
                 "Path(executable=True): validate exists, but no filesystem predicate in the library", 2),
    "28082793": (N, [], "help-render", "callable default with its own str() in help", 3),
    "662a30e4": (P, ["read_source", "parse"], "ctx-invoke-source",
                 "ctx.invoke type-casts defaults: the invocation model has no ctx.invoke path", 1),
    "aa6f3601": (P, ["read_source", "accumulate", "transform"], "flag-activation",
                 "multiple + flag_value: occurrences become flag_value", 2),
    "f82ee1ff": (N, [], "introspection", "get_default() no longer type-casts: API introspection", 2),
    "3d029e03": (N, [], "help-render", "count option help hides the default range", 3),
    "f40631ba": (P, ["validate", "format_error"], "fs-predicate", "win32 path-prefix hint URL in a Path error message", 1),
    "2cc7244b": (N, [], "help-render", "False default hidden for single boolean flags in help", 3),
    "8967b81b": (N, [], "help-render", "empty multiple default not shown in help", 3),
    "ffebd597": (N, [], "declaration-check", "clearer 'defined twice' TypeError: declaration-time", 3),
}


def main() -> int:
    sel = json.loads((EVID / "07" / "selection.json").read_text(encoding="utf-8"))
    rows = []
    for i, p in enumerate(sel["picked"], 1):
        key = p["sha"][:8]
        v, ops, missing, note, cert = A[key]
        rows.append({"n": i, "sha": key, "date": p["date"], "subject": p["subject"], "verdict": v, "ops": ops,
                     "missing": missing, "note": note, "certainty": cert})
    assert len(rows) == len(A) == 50
    counts = Counter(r["verdict"] for r in rows)
    behavioural = [r for r in rows if r["verdict"] != X]
    in_domain = [r for r in behavioural if r["missing"] != "help-render"]
    missing = Counter(r["missing"] for r in behavioural if r["verdict"] != E)
    opsdist = Counter(len(r["ops"]) for r in rows if r["verdict"] in (E, P))
    opfreq = Counter(o for r in rows if r["verdict"] in (E, P) for o in r["ops"])
    uncertain = sorted(rows, key=lambda r: (r["certainty"], r["n"]))[:10]

    def pct(a: int, b: int) -> str:
        return f"{a}/{b} = {100 * a / b:.0f}%" if b else "n/a"

    enc_b = sum(1 for r in behavioural if r["verdict"] == E)
    par_b = sum(1 for r in behavioural if r["verdict"] == P)
    enc_d = sum(1 for r in in_domain if r["verdict"] == E)
    par_d = sum(1 for r in in_domain if r["verdict"] == P)
    q = ("git -C workspace/click-full log --no-merges --format=%H%x09%as%x09%s cf19179 -- "
         "src/click/core.py src/click/parser.py src/click/types.py click/core.py click/parser.py click/types.py")
    md = [
        "# Stage 7: RQ1. Does the 10-operation catalogue cover real feature work in click?", "",
        "> **The encoding judgements below were made by this Claude Code session acting as annotator, so they are "
        "subjective.** No second annotator was available. The 10 least certain judgements are listed at the end for "
        "the owner's review.", "",
        "## Selection (exact query)", "",
        f"```\n{q}\n```", "",
        "This lists the commits before the pin that touch the three files. The pre-2020 paths (`click/…`) are "
        "included because click moved to `src/` in 8.0. Then, in `scripts/research/rq1_select.py`:",
        "- the subject must match the keywords (whole word, case-insensitive): add/adds/added, support/supports, "
        "allow/allows, new, option/options, envvar, default/defaults, multiple;",
        "- docs-, typing-, tests- and release-only subjects are dropped by keyword;",
        "- the commit must change a non-blank line of a `.py` file under `click/` or `src/click/`;",
        "- the newest 50 survivors are taken.", "",
        f"{sel['scanned']} commits were scanned and 50 picked. The newest is c53d3732 (2026-10-06) and the oldest "
        "ffebd597 (2021-06-28). The list with diffstats is in `evidence/07/selection.json`.", "",
        "**The keyword filter is noisy.** It passed 4 commits with no behaviour change (comments, a codespell run, "
        "dropping Python 3.7) and 18 help-output commits. Both groups are kept in the table so the selection stays "
        "exactly as queried, and the results are reported three ways.", "",
        "## Result", "",
        "| Population | Encodable | Partially | Not encodable |",
        "|---|---|---|---|",
        f"| All 50 picked | {pct(counts[E], 50)} | {pct(counts[P], 50)} | {pct(counts[N], 50)} (+{counts[X]} with no behaviour change) |",
        f"| Behaviour-changing ({len(behavioural)}) | {pct(enc_b, len(behavioural))} | {pct(par_b, len(behavioural))} | "
        f"{pct(len(behavioural) - enc_b - par_b, len(behavioural))} |",
        f"| Behaviour-changing, excluding help output ({len(in_domain)}) | {pct(enc_d, len(in_domain))} | "
        f"{pct(par_d, len(in_domain))} | {pct(len(in_domain) - enc_d - par_d, len(in_domain))} |", "",
        f"**Gate (at least 60% encodable): FAILED.** Even on the most favourable population, {pct(enc_d, len(in_domain))} "
        f"is encodable, and {pct(enc_d + par_d, len(in_domain))} is at least partially encodable.", "",
        "**Most frequent missing capability** (over the behaviour-changing commits that are not fully encodable):", "",
        "| Missing capability | Commits |", "|---|---|",
        *[f"| {k} | {v} |" for k, v in missing.most_common()], "",
        "- Help output (`help-render`) is the largest gap. It is outside the catalogue's domain (input handling), "
        "but the selection shows that much of click's real option work *is* help output.",
        "- The most frequent missing **operation** inside the input domain is **flag activation**: mapping a flag "
        "occurrence or `default=True` to `flag_value`. It could be a `transform` function (`activate`) plus a "
        "flag-value-aware `read_source`.",
        "- The next most frequent in-domain gaps:",
        "  - shared destinations (two options writing one parameter);",
        "  - absent-vs-None defaults;",
        "  - filesystem predicates for `validate`.", "",
        "**Operations per feature** (sketch graphs of the encodable and partial commits):", "",
        "| Ops in graph | Commits |", "|---|---|",
        *[f"| {k} | {v} |" for k, v in sorted(opsdist.items())], "",
        "Operation frequency in those graphs: " + ", ".join(f"`{k}` {v}" for k, v in opfreq.most_common()) + ".", "",
        "`conflict` and `require_together` never appear. Click itself has no cross-parameter rules at the pin, "
        "which is why they make novel tasks. The new-task specs of Stage 6 exercise operations that the project's "
        "own history barely uses.", "",
        "## What this means", "",
        "- **The catalogue is a good generator, not a good descriptor.** It produced 5 valid features (2 golden, 3 "
        "new) end to end. But it describes only about 4–7% of click's real recent parameter-handling commits "
        "completely (2/46 to 2/28), and 37–61% at least partially (17/46 to 17/28).",
        "- **Real work in this area is dominated by three things the catalogue does not express:**",
        "  - help and output rendering;",
        "  - flag/default reconciliation semantics;",
        "  - declaration-time checks.",
        "- **For Phase 1**, extend the catalogue in this order:",
        "  1. `render_help` (an output op);",
        "  2. flag activation (a `transform` fn plus a flag-aware source);",
        "  3. `declare_check` (a declaration-time validate);",
        "  4. shared destinations.",
        "- Mine bindings for them from these same commits.", "",
        "## Per-commit judgements", "",
        "| # | Commit | Date | Subject | Verdict | Sketch graph (ops) | Missing | Note | Certainty |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        md.append(f"| {r['n']} | `{r['sha']}` | {r['date']} | {r['subject'].replace('|', '/')} | {r['verdict']} | "
                  f"{', '.join(r['ops']) or '-'} | {r['missing']} | {r['note']} | {r['certainty']} |")
    md += ["", "## The 10 least certain judgements (for review)", "",
           "| # | Commit | Verdict | Why uncertain |", "|---|---|---|---|"]
    for r in uncertain:
        md.append(f"| {r['n']} | `{r['sha']}` {r['subject']} | {r['verdict']} | {r['note']} |")
    (EVID / "07-rq1.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (EVID / "07" / "annotations.json").write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")
    print(counts, "behavioural", len(behavioural), "enc", enc_b, "par", par_b, "in-domain", len(in_domain), enc_d, par_d)
    print(missing.most_common(5), opsdist)
    for r in uncertain:
        print(r["n"], r["sha"], r["verdict"], r["subject"][:60])
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
