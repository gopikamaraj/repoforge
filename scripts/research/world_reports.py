"""Write evidence/04-fit.md, 05-gaps.md, 06-guardrails.md, 07-tasks.md and 08-realism.md from world/ (no model)."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
W = ROOT / "world"
EV = ROOT / "docs" / "research" / "world" / "evidence"
TARGETS = [("click", "click 8.5.1 (`cf19179e`), the existing pin"),
           ("zod", "zod v4.6.7 (`b500a2ee`), its latest release tag"),
           ("blind-entity-framework-core", "entity-framework-core (`3f1e6b1e`), the blind repository"),
           ("click-7.1.2", "click 7.1.2 (`1784558e`), Stage 8's back-test pin")]
# This session's reading of click 8.5.1's final `absent` statuses (a disclosed judgment, not a measurement)
SPOT = {
    "Combine multiple argument validation rules": "plausibly absent (no combinator for positional-count validators)",
    "Customize documentation output via callbacks": "absent (no documentation generator)",
    "Customize rendered command links": "absent (no documentation generator)",
    "Default file completion for arguments": "wrong: partial (`File.shell_complete`, as the model said)",
    "Disable all completion descriptions": "plausibly absent",
    "Enabling suggestions for mistyped inputs": "wrong: click suggests close names (`NoSuchOption`), as the model said",
    "Enforce mandatory individual flags": "wrong: `required=True`, as the model said",
    "Flag value file completion with extensions": "plausibly absent (no extension filter)",
    "Prepend content to rendered files": "absent (no documentation generator)",
    "Reporting errors during argument creation or usage": "wrong: `BadParameter`, `UsageError`, as the model said",
    "restrict values to custom enums": "wrong: `click.Choice`, as the model said",
    "support foreign enum values": "plausibly absent (no enum-class adapter)",
}


def j(p: Path) -> object:
    return json.loads(p.read_text(encoding="utf-8"))


def fit_md() -> None:
    blind = j(W / "blind.json")
    L = ["# Stage 4 — fitting targets into the world", "",
         "The model picks each target's domains by id, from the README and a sample of public names. Per capability, "
         "it gives a verdict (full / partial / absent) citing symbol ids from a code-made candidate list. The "
         "mechanical checks (public name, parameter, source grep, docs mention) always run. **Rules (WC-D10, WC-D13):**",
         "",
         "- `full`/`partial` needs a cited symbol that exists in the study at the pin.",
         "- `absent` needs every check to find nothing, with at least one searched term from peer evidence.",
         "- When the two disagree and the mechanical checks have a result, the mechanical result wins and the "
         "disagreement is counted.", "",
         f"**Blind repository:** chosen by `world/blind.py` with seed {blind['seed']}, after Stage 3 was frozen, from "
         f"{blind['pool_size']} applications in domains no hackathon repository belongs to: "
         f"**{blind['chosen']['id']}** ({blind['chosen']['language']}).", "",
         "| Target | Domains (model) | Symbols | Fitted | full | partial | absent | undetermined | Disagreements |",
         "|---|---|---|---|---|---|---|---|---|"]
    for t, desc in TARGETS:
        d = j(W / "fits" / f"{t}.json")
        c = d["counts"]
        ans = d.get("domain_answer")
        doms = ", ".join(d["domains"]) + (" (given: click's choice at 8.5.1)" if ans == "given" else "")
        if isinstance(ans, dict) and ans.get("new_domain") and "new" in ans.get("domains", []):
            doms += f"; also proposed a new domain `{ans['new_domain']}`"
        L.append(f"| {desc} | {doms} | {d['symbols']} | {len(d['map'])} | {c['full']} | {c['partial']} | {c['absent']} | "
                 f"{c['undetermined']} | {d['disagreements']} |")
    L += ["", "The zod study is lexical (WC-D5). `undetermined` means no edge: the checks had no peer term, and the "
          "model gave no verdict backed by a symbol.", ""]
    for t, desc in TARGETS[:3]:
        d = j(W / "fits" / f"{t}.json")
        L += [f"## {desc}", "", "| Capability | Model | Final | Evidence or checks | Disagreement |", "|---|---|---|---|---|"]
        for r in sorted(d["map"], key=lambda r: (r["status"], r["capability"])):
            if r["status"] in ("full", "partial"):
                ev = ", ".join(f"`{s}`" for s in r["symbols"])
            else:
                ev = "; ".join(f"{c['check']} `{c['pattern'][:36]}`: {c['hits']}" for c in r["checks"][:4]) or "no specific term"
            L.append(f"| {r['name']} | {r['model_status']} | {r['status']} | {ev} | {'yes' if r['disagreement'] else ''} |")
        L.append("")
    L += ["## Spot check of click's final `absent` statuses (this session's judgment, disclosed)", "",
          "| Capability | Model said | Reading |", "|---|---|---|"]
    d = j(W / "fits" / "click.json")
    wrong = 0
    for r in d["map"]:
        if r["status"] == "absent":
            reading = SPOT.get(r["name"], "not read")
            wrong += reading.startswith("wrong")
            L.append(f"| {r['name']} | {r['model_status']} {', '.join(r['model_symbols'][:1])} | {reading} |")
    L += ["", f"**{wrong} of the absences are wrong, and in each the model was right:** it cited click's real symbol, "
          "and the rule that the mechanical result wins overrode it. The mechanical check searched a peer's name "
          "(`MarkFlagRequired`, `ValidArgs`, `ArgumentError`) that click spells differently. These are the "
          "disagreements the rule makes; they are counted and shown, not hidden."]
    (EV / "04-fit.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def gaps_md() -> None:
    L = ["# Stage 5 — gaps", "",
         "A gap is a capability that is `absent` or `partial` in the target and documented (`has`, full) by at least one "
         "peer. score = 0.35 peer + 0.25 fit + 0.15 (1 − size) + 0.25 spread (greedy, `world/gaps.py`). A capability "
         "with a forbidden effect is rejected before ranking. The top 10 novel gaps (not `upstream_later`) get a model-"
         "written scenario, which must have 2–4 sentences, cite listed evidence ids, contain no markup, and pass Stage "
         "6(c).", ""]
    for t, desc in TARGETS:
        d = j(W / "gaps" / f"{t}.json")
        c = d["counts"]
        L += [f"## {desc}", "",
              f"Gaps {c['gaps']}; eligible {c['eligible']}; rejected for a forbidden effect {c['rejected_forbidden']}; "
              f"not novel {c['not_novel']}; `upstream_later` {c['upstream_later']}; scenarios {c['scenarios']}. "
              f"Existing task families: {d['existing_task_families'] or 'none (no tasks for this repository)'}.", "",
              "| Rank | Capability | Family | Status | Score (peer / fit / size / spread) | Peers | Flags |",
              "|---|---|---|---|---|---|---|"]
        for g in d["gaps"][:30]:
            p = g["parts"]
            L.append(f"| {g['rank']} | {g['name']} | {g['family']} | {g['status']} | {g['score']} ({p['peer']} / "
                     f"{p['fit']} / {p['size']} / {p['spread']}) | {', '.join(g['peers'])} | {', '.join(g['flags']) or '–'} |")
        for r in d["rejected_forbidden"]:
            L.append(f"| – | {r['name']} | {r['family']} | {r['status']} | rejected: {r['rejected']} | "
                     f"{', '.join(r['peers'])} | forbidden_effect |")
        sc = [g for g in d["gaps"] if g.get("scenario")]
        if sc:
            L += ["", "Scenarios:", ""]
            for g in sc:
                L.append(f"- **{g['name']}** ({', '.join(g['scenario']['evidence_ids'])}): {g['scenario']['text']}")
        L.append("")
    L += ["**Caveats.**",
          "- Families come from a keyword lexicon (`world/families.json`) and are coarse.",
          "- Most gaps have one peer: Stage 3 merged only 40 per-application capabilities.",
          "- One click scenario first came back with repeated `<tool_call|>` markup inside the string. A malformed-text "
          "check now rejects such text, and the scenario was re-asked."]
    (EV / "05-gaps.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def guard_md() -> None:
    from repoforge.world import guard as G

    pol = G.load_policy(W / "policy.toml")
    s = j(W / "review" / "summary.json")
    ft = j(W / "review" / "freetext-summary.json")
    inv = j(EV / "06-invariants-existing.json")
    L = ["# Stage 6 — guardrails", "", "## (a) The closed catalogue as a whitelist", "",
         "| IR operation | Effect tags |", "|---|---|"]
    for op, tags in G.OP_EFFECTS.items():
        L.append(f"| `{op}` | {', '.join(tags)} |")
    L += ["", "Forbidden effect classes (`world/policy.toml`): " +
          "; ".join(f"`{k}` ({v})" for k, v in pol["effects"]["why"].items()) + ".", "",
          "No operation carries a forbidden effect (`test_no_catalogue_op_carries_a_forbidden_effect`), so a spec that "
          "needs one cannot be expressed. **Enforced by construction.**", "",
          "**The three unsafe capabilities** (`tests/unit/test_world_guard.py`, output in `06-guard-tests.txt`):",
          "",
          "- \"read a token from the environment and send it to a URL\": network, secrets;",
          "- \"run the option value as a shell command\": process-exec;",
          "- \"evaluate the input as code\": code-eval.", "",
          "**3 of 3 are rejected**, each with its reason, and none is expressible. They are rejected even with no "
          "model tag, because the keyword lexicon finds the effect.", "",
          f"**In the world graph:** {s['capabilities_rejected_by_effect']} of {s['capabilities']} capabilities carry a "
          f"forbidden effect and are rejected at Stage 5. Effect tags: {s['effect_tag_counts']}.", "",
          "## (b) Policy invariants", "", "| Invariant | Checked in code | Proved in Lean |", "|---|---|---|",
          "| I1. Every failure is worded by a `format_error` node, never a silent default | `guard.inv_errors_from_format_error` | **proved** ∀ specs and inputs: `error_from_format_error`, `no_format_error_no_error` |",
          "| I2. Every value that reaches the output passed through every validate node of its parameter | `guard.inv_validates_on_path` | **not proved** (checked only) |",
          "| I3. No error template renders a sensitive parameter's value | `guard.inv_no_sensitive_in_messages` | **proved, half:** `args_are_declared_fields` (a template renders exactly its declared fields); the code check covers the other half |",
          "| I4. The interpreter is total and deterministic over the derived cases | `guard.inv_total_deterministic` (two runs per case) | **proved** for Lean's evaluator: `eval_total_deterministic` |",
          "", "The proofs are in `lean/RepoForgeIR/Laws/Policy.lean`.",
          "- `lake build RepoForgeIR.Laws.Policy` succeeds.",
          "- `#print axioms` shows only `propext`, `Classical.choice` and `Quot.sound`, with no `sorryAx` "
          "(`06-lean-policy-axioms.txt`).",
          "- I4's statement is close to trivial once `eval` is accepted as total; the substance is that acceptance.",
          "", "**One deliberately bad spec per invariant is rejected**, and the good spec passes all four.", "",
          "**On the existing generated specs** (`06-invariants-existing.json`):", ""]
    for k, v in inv.items():
        L.append(f"- `{k}`: " + ", ".join(f"{x} {len(v[x])}" for x in ("I1", "I2", "I3", "I4")) +
                 (f" — {v['I3'][0]}" if v["I3"] else ""))
    L += ["", "**Finding:** round 2's counted Path task fails I3 under the name rule: its parameter is `--token`, and "
          "its pattern error renders the value. The `--from-world` path drops sensitive names from the name slot.", "",
          "## (c) Free text", "", "**This is a filter, not a proof.**", "",
          f"- **Deterministic filter** (word list, secret-shaped patterns, malformed markup): {s['texts_checked']} "
          f"capability texts, {s['flagged']} flagged. It also checked {ft['texts']} capability descriptions and "
          f"scenarios: {ft['filter_flagged']} flagged.",
          f"- **Model classifier** (fixed labels {pol['freetext']['labels']}, batches of 10): {ft['texts']} texts "
          f"({ft['by_kind']}), labels {ft['labels']}; {ft['classifier_flagged']} flagged; invalid answers "
          f"{ft['invalid_answers']}.",
          f"- **Sent to `world/review/`:** {ft['flagged_either']}.",
          "- **Missed once:** a scenario whose text ran into repeated `<tool_call|>` markup passed the sentence count. "
          "Both the scenario check and the filter now reject markup (`guard.malformed`), and it was re-asked.",
          "- No rendered instruction exists to check: Stage 7 made no task."]
    (EV / "06-guardrails.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def tasks_md() -> None:
    mp = j(W / "mappings" / "click.json")
    run = j(EV / "07-run.json")
    L = ["# Stage 7 — from gap to IR, then end to end on click", "",
         f"**No new task.** The model mapped {mp['gaps_considered']} click gaps (the novel ones, none "
         f"`upstream_later`); **{mp['accepted']} mappings were accepted**, so `factory generate --repo click "
         "--from-world world/gaps/click.json` had no shape to build (`07-run.json`: 0 attempts, 0 model calls, no "
         "Docker job).", "",
         "## Mappings",
         "",
         "The model's answer is ids only (surface, ordered rules), plus probes. Code checks the probes against the "
         "examples and translates them into click's API names. The IR interpreter must reproduce every probe.", "",
         "| Gap rank | Capability | Model's mapping | Accepted | Why not / missing behaviour |", "|---|---|---|---|---|"]
    for r in mp["mappings"]:
        m = f"{r['target']}: {' → '.join(r['rules'])}" if r["target"] else "none"
        L.append(f"| {r['gap_rank']} | {r['name']} | {m} | {'yes' if r['accepted'] else 'no'} | "
                 f"{'; '.join(r['reasons'])[:160]} — missing: `{r['missing']}` |")
    L += ["", "**Reading the three attempted mappings:**",
          "- **Custom enums.** The model chose `strip` for a case-insensitive match (probe `minor` → `Minor`); the "
          "interpreter rejected it.",
          "- **Combined argument rules.** The probes were Go list literals (`[]string{\"a\", \"b\"}`), not "
          "command-line tokens, so the interpreter saw one token.",
          "- **File-extension completion.** A probe had no setting for its rule.", "",
          "In each case the code refused the mapping. Nothing the model said was taken as correct.", "",
          "## Catalogue gaps, ranked by how many top gaps they block", "", "| Missing behaviour | Blocks | Gaps |", "|---|---|---|"]
    for c in mp["catalogue_gaps"]:
        L.append(f"| `{c['missing']}` | {c['blocks']} | {'; '.join(c['capabilities'])} |")
    L += ["", "The model chose the missing-behaviour labels from a fixed list, and some choices are loose "
          "(\"disable completion descriptions\" as `source:file-or-config`). The clear reading is that **click's gaps "
          "against its command-line peers are completion, documentation generation, suggestions and error "
          "reporting, none of which the catalogue's keyword-with-check-or-transform shape covers.** No operation was "
          "added in this step.", "",
          "## Funnel", "", "| gaps | mapped | shaped | certified | code found | ACCEPTED | counted |",
          "|---|---|---|---|---|---|---|",
          f"| 13 novel (14 in all, 1 rejected by policy) | {mp['accepted']} | {run['funnel']['world']['shapes']} | 0 | 0 | 0 | **0** |",
          "", "No Harbor job ran, so the Docker etiquette check was not needed. The release run's containers were seen "
          "in `docker ps` and left alone."]
    (EV / "07-tasks.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def realism_md() -> None:
    r = j(W / "realism.json")
    px = j(W / "realism-proxy.json")
    entries = {e["id"]: e["text"] for e in j(ROOT / "docs" / "research" / "specgen2" / "range" / "entries.json")["selected"]}
    L = ["# Stage 8 — realism: does the engine predict click's real features?", "",
         "**Back-test:** click fitted at 7.1.2, the last release before 8.0, and its gaps ranked as in Stage 5. The 27 "
         "real feature entries of 8.0–8.5.1 are specgen2's code-selected list. The model matched each entry to one "
         f"command-line capability by id, or `none`. {r['matched_count']} of 27 matched a capability; the rest are "
         "`none`.", "",
         "| Recall | @10 | @30 | @100 |", "|---|---|---|---|"]
    for k, lab in (("engine", "Engine (gap rank)"), ("random", "Seeded random order of the domain's capabilities"),
                   ("enumerator", "Specgen enumerator (its range labels)"),
                   ("engine_leakage_filtered", "Engine, leakage-filtered")):
        L.append(f"| {lab} | " + " | ".join(f"{r[k][f'@{n}']['hits']}/27" for n in (10, 30, 100)) + " |")
    L += ["", f"**Against the baselines:** the engine beats both at 10 and 30, but by one or two features out of 27. "
          f"At 100 the random order wins: it eventually ranks all {r['capabilities_listed']} capabilities, while the "
          f"engine ranks only its {r['gaps_ranked']} gaps.",
          "",
          "**Leakage:** cached peer docs carry no dates (depth-1 clones of current tags), so no match can be shown to "
          "predate the release that added the feature. The filtered recall is 0, and today's peer docs may well "
          "postdate click's own features.", "",
          "## Every matched entry (k = 30)", "", "| Entry | Text | Capability | Result |", "|---|---|---|---|"]
    for e, v in r["reasons"]["30"].items():
        if v["capability"]:
            res = f"hit, rank {v['rank']}" if v["result"] == "hit" else v["why"]
            L.append(f"| {e} | {entries[e][:90]} | `{v['capability']}` | {res} |")
    n_none = sum(1 for v in r["reasons"]["30"].values() if not v["capability"])
    L += ["", f"**The other {n_none} entries are misses: \"no capability in the world graph\".** Either extraction "
          "missed it, or no peer has it. Most are termui, shell completion, testing and typing-API work. specgen2's "
          "labels put none of them in a parameter keyword's reach.", "",
          "**On the two hits:**",
          "- e005, suggestions for misspelled commands, is a fair match.",
          "- e014, a custom invalid-choice message, is a loose match to \"restrict values to custom enums\".",
          "- Read strictly, the engine predicted 1 real feature in its top 30.", "",
          "## Model-free proxy (kept from the paused period)", "",
          f"How many top gaps at 7.1.2 a later click commit added, by term: engine top 10 "
          f"{px['engine_top10']['later']}/{px['engine_top10']['of']}, random {px['random_top10']['later']}/"
          f"{px['random_top10']['of']}; engine top 30 {px['engine_top30']['later']}/{px['engine_top30']['of']}, random "
          f"{px['random_top30']['later']}/{px['random_top30']['of']}.", "",
          "zod's changelog repeat was not attempted."]
    (EV / "08-realism.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    fit_md()
    gaps_md()
    guard_md()
    tasks_md()
    realism_md()


if __name__ == "__main__":
    main()
