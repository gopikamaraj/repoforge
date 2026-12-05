"""Variety Stage 4: change tasks. An existing rule of the library is replaced by another one and described as a
requirement change. No model.

    python scripts/research/var_change.py --want 3 --minutes 60

The spec delta is one spec mutant, read as the **new** requirement. The reference is the single edit of the library
that implements it (``synth.bug_search``), kept only if the repository's own suite still passes with it (no upstream
test pins the old rule) and the strict gate holds. The task's tests are the new spec's derived tests; those that pass
at the pin are guards that the unchanged rules still hold. Wrong solutions: a lookup cheat for the reported case,
removal of the changed code, and other new rules for the same spec. Contracts: contracts/click/change/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import var_bugfix as V  # noqa: E402
from var_gate import Gate  # noqa: E402

from repoforge.adapters.click_bindings import bug_report as BR  # noqa: E402
from repoforge.adapters.click_bindings.tests_render import opts_text  # noqa: E402
from repoforge.packaging.cards import changed_ops, family_of  # noqa: E402

CONTRACTS = V.ROOT / "contracts" / "click" / "change"
EV = V.ROOT / "docs" / "research" / "variety" / "evidence" / "06-change"
SOURCE_WORDS = {"cli": "the command line", "env": "the environment variable", "config": "the default map",
                "default": "the default"}


def requirement(f, mf, mutant) -> str | None:  # noqa: ANN001
    """The new rule in words, from the changed operation. None: no wording for this kind of change."""
    changed = changed_ops(f, mf)
    if not changed:
        return None
    after = {o.id: o for o in mf.ops}
    lines = []
    for op_id in changed:
        old, new = f.op(op_id), after.get(op_id)
        if mutant.kind == "flip-precedence":
            who = opts_text(mf.param(new.param))
            order = ", then ".join(SOURCE_WORDS[s] for s in new.order)
            lines.append(f"The value of {who} is now taken from the first of these that supplies one: {order}.")
        elif mutant.kind == "alter-prompt-default":
            rules = {"always": "the prompt shows the default in brackets whatever `show_default` says",
                     "bool": "`show_default=False` hides the default in the prompt; any other value of `show_default` "
                             "shows it",
                     "string": "`show_default=False` hides the default in the prompt; a string given as `show_default` "
                               "is shown there in parentheses instead of the value; otherwise the value is shown"}
            from repoforge.ir import eras

            before = old.show_default or eras.baseline(f).prompt_show_default
            lines.append(f"Prompts change. Today {rules[before]}. From now on {rules[new.show_default]}.")
        elif mutant.kind == "alter-merge-policy":
            rules = {"last-wins": "the option processed last gives the value",
                     "first-wins": "the option processed first gives the value",
                     "explicit-over-default": "the option processed last gives the value, except that between two "
                                              "defaults a declared `default=` beats an automatic one"}
            extra = (" A value from a more explicit source (command line, then environment, then default map, then "
                     "default) still replaces a less explicit one." if new.by_source else "")
            lines.append(f"When several options store their value under `{new.dest}`, {rules[new.policy]}.{extra}")
        elif mutant.kind == "alter-help-template":
            lines.append(f"In an option's help record the item now reads `{new.template}` instead of "
                         f"`{old.template}`.")
        elif mutant.kind == "drop-help-fragment":
            lines.append(f"An option's help record no longer shows the item that reads `{old.template}`.")
        elif mutant.kind == "alter-help-settings":
            names = {"option": "the option's `show_default`", "context": "the context's `show_default`"}
            order = list(new.settings_order)
            lines.append(f"Whether a default is shown in help is now decided by {names[order[0]]} first, then by "
                         f"{names[order[1]]}: the first of the two that is set decides.")
        else:
            return None
    return " ".join(dict.fromkeys(lines))


def instruction(rule: str, sc: BR.Scenario, today: str) -> str:
    want = (f"The run must end with exit code {sc.expected.splitlines()[0].split()[-1]} and this as the last line of "
            "its output:" if sc.last_line_only else "It must print exactly:")
    shown = sc.expected.split("\n", 1)[1] if sc.last_line_only else sc.expected
    return "\n".join([
        "# Requirement change", "",
        "`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. One of "
        "its rules has to change.", "",
        "## The new rule", "", rule, "",
        "## Example", "", "```python", sc.run_code.rstrip("\n"), "```", "",
        "Today it prints:", "", "```text", today.rstrip("\n") or "(nothing)", "```", "",
        want, "", "```text", shown, "```", "",
        "## What stays", "",
        "The new rule applies wherever the old one did, not only to this program: other parameter names, values and "
        "sources will be tried. Everything the new rule does not mention behaves as before, and the repository's "
        "existing test suite keeps passing. Do not add dependencies.", "",
    ])


def write(task_id: str, f, mf, mutant, cand, edit, text: str, wrong: list[dict], sc: BR.Scenario) -> Path:  # noqa: ANN001
    original = V.pin_text(edit.path)
    cdir = CONTRACTS / task_id
    if cdir.exists():
        shutil.rmtree(cdir)
    (cdir / "wrong").mkdir(parents=True)
    spec_bytes = V.dump_spec(mf.model_copy(update={"kind": "change"})).encode()
    old_bytes = V.dump_spec(f).encode()
    files = {"instruction.md": text.encode(), "reference.diff": V.diff({edit.path: original},
                                                                       {edit.path: edit.source}).encode(),
             "test_feature.py": V.tests_of(mf).encode(), "spec.ir.yaml": spec_bytes, "previous.ir.yaml": old_bytes}
    for w in wrong:
        files[f"wrong/{w['id']}.diff"] = w["patch"].encode()
    for rel, data in files.items():
        (cdir / rel).write_bytes(data)
    changed = changed_ops(f, mf)
    kinds = sorted({V.RULE_KIND[k] for k in changed.values() if k in V.RULE_KIND}) or ["compatibility"]
    area = "help-formatting" if any(k.startswith("help") for k in changed.values()) else "core-parsing"
    lines = [
        "# Generated by scripts/research/var_change.py from a spec and one change of it. Do not edit: change the",
        "# spec or the generators and re-run.",
        'schema_version = "repoforge-contract/1"', 'instruction = "instruction.md"',
        'reference_patch = "reference.diff"', 'feature_tests = "test_feature.py"', "",
        "[repo]", 'url = "https://github.com/pallets/click"', 'tag = "8.5.1"', f'commit = "{V.PIN}"',
        'adapter = "click"', "",
        "[task]", f"id = {V.toml_str(task_id)}", 'title = "Requirement change: replace one rule"', 'type = "change"',
        f"description = {V.toml_str('A rule of the library is replaced: ' + mutant.breaks)}", 'difficulty = "medium"',
        "expert_time_estimate_min = 30", "junior_time_estimate_min = 120",
        'keywords = ["click", "python", "cli", "change", "ir-generated"]',
        'guard_note = "Guard tests are tests of the new specification that already pass today: the rules that do not '
        'change must keep holding."', "",
        "[task.variation]", f"area = {V.toml_str(area)}", f"rule_kinds = {V.toml_list(kinds)}",
        'api_surface = "changed-behaviour"', "",
        "[task.public_prior_attempt]", 'kind = "none"', "urls = []", ""]
    for w in wrong:
        lines += ["[[wrong_patches]]", f"id = {V.toml_str(w['id'])}", f'path = "wrong/{w["id"]}.diff"',
                  f"breaks = {V.toml_str(w['breaks'])}", f"expect_failing = {V.toml_list(w['expect_failing'])}", ""]
    lines += ["[resources]", "cpus = 2", "memory_mb = 4096", "agent_timeout_sec = 1800", "verifier_timeout_sec = 600",
              "build_timeout_sec = 900", "",
              "[extensions.repoforge_ir]", 'path = "spec.ir.yaml"',
              f"sha256 = {V.toml_str(hashlib.sha256(spec_bytes).hexdigest())}",
              f"spec_provenance = {V.toml_str(f.provenance)}", 'reference_provenance = "deterministic+search"',
              'tests_provenance = "deterministic"', 'instruction_provenance = "deterministic"',
              'wrong_patches_provenance = ["deterministic", "search"]', "determinism_ratio = 1.0", "",
              "[extensions.repoforge_change]", 'previous_spec = "previous.ir.yaml"',
              f"previous_sha256 = {V.toml_str(hashlib.sha256(old_bytes).hexdigest())}",
              f"source_spec = {V.toml_str(cand['spec'])}", f"mutant_id = {V.toml_str(mutant.id)}",
              f"change = {V.toml_str(mutant.kind)}", f"implemented_by = {V.toml_str('code search: ' + edit.operator)}",
              f"reported_case = {V.toml_str(sc.test_name)}", ""]
    (cdir / "contract.toml").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return cdir


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--want", type=int, default=3)
    ap.add_argument("--minutes", type=float, default=60)
    args = ap.parse_args()
    planned = json.loads((V.EV / "plan.json").read_text(encoding="utf-8"))["order"]
    screened = {r["spec"]: r for r in json.loads((V.EV / "screen.json").read_text(encoding="utf-8"))["rows"]}
    bugs = json.loads((V.EV / "build.json").read_text(encoding="utf-8"))
    used = {m["spec"] for m in bugs["made"]}
    state_path = EV / "build.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"attempts": [],
                                                                                            "made": []}
    done = {a["id"] for a in state["attempts"]}
    gate = Gate()
    for m in bugs["made"] + state["made"]:
        gate.add(m["task"], set(m["functions"]), set(m["lines"]))
    # candidates whose bug search already found passing edits are known to be implementable: try them first
    implementable = {a["id"] for a in bugs["attempts"] if a.get("passing")}
    planned.sort(key=lambda c: c["id"] not in implementable)
    upstream = V.Upstream()
    trees = V.Trees(V.WORKERS)
    deadline = time.monotonic() + args.minutes * 60
    try:
        for cand in planned:
            if len(state["made"]) >= args.want or time.monotonic() > deadline:
                break
            if cand["id"] in done or cand["spec"] in used | {m["spec"] for m in state["made"]}:
                continue
            f = V.candidate_feature(screened[cand["spec"]])
            ms = {m.id: m for m in V.all_mutants(f)}
            mutant = ms[cand["mutant"]]
            mf = mutant.feature
            rule = requirement(f, mf, mutant)
            if rule is None:
                continue
            log: dict = {"id": cand["id"], "family": cand["family"], "kind": cand["kind"], "breaks": cand["breaks"]}
            print("==", cand["id"], time.strftime("%H:%M:%S"), flush=True)
            try:
                for edit, bad in V.search(trees, f, mf, log, want=4, seconds=240, gate=gate):
                    broken = upstream.broken_by(edit.path, edit.source)
                    functions, lines = V.sites_of_fix(edit.path, edit.source, V.pin_text(edit.path))
                    verdict = gate.score(functions, lines)
                    if broken or not verdict["passes"]:
                        log.setdefault("skipped", []).append(f"{edit.operator}:{edit.line}: {len(broken)} upstream "
                                                             f"test(s) pin the old rule, gate {verdict['passes']}")
                        continue
                    # the cases the change alters: tests of the new spec that fail at the pin
                    probe = trees.q.get()
                    try:
                        today = probe.run({"test_mut.py": V.tests_of(mf)})
                    finally:
                        trees.q.put(probe)
                    must = today.failing()
                    names = [n for n in BR.all_scenarios(mf) if n in must]
                    sc = observed = None
                    for name in names[:8]:
                        trial = BR.scenario(mf, name)
                        now = V.observe({}, trial.run_code)
                        new = V.observe({edit.path: edit.source}, trial.run_code).rstrip("\n").splitlines()
                        good = ([new[0], new[-1]] == trial.expected.splitlines() if trial.last_line_only and new
                                else "\n".join(new) == trial.expected)
                        if good and now.rstrip("\n").splitlines() != new:
                            sc, observed = trial, now
                            break
                    if sc is None or len(must) < 2:
                        log.setdefault("skipped", []).append("no case shows the change as a standalone program")
                        continue
                    # wrong solutions, applied to the pin
                    wrong: list[dict] = []
                    new_tests = V.tests_of(mf)
                    original = V.pin_text(edit.path)

                    def keep(wid: str, files: dict[str, str], breaks: str, how: str) -> bool:
                        tree = trees.q.get()
                        try:
                            failing = V.judge_wrong(tree, files, new_tests)
                        finally:
                            trees.q.put(tree)
                        if failing is None or any(w["files"] == files for w in wrong):
                            return False
                        base = {rel: V.pin_text(rel) for rel in files}
                        wrong.append({"id": wid, "patch": V.diff(base, files), "files": files, "breaks": breaks,
                                      "expect_failing": V.named(failing), "failing": len(failing), "how": how})
                        return True

                    core = "src/click/core.py"
                    cheat = BR.lookup_cheat(sc, V.pin_text(core))
                    keep("w1-lookup-cheat", {core: cheat}, "Lookup cheat: answers only the example program from a "
                         "table; the old rule stays everywhere else", "lookup-cheat")
                    for new_source, where in V.deletions(edit.path, edit.source, edit.line):
                        if new_source != original and keep(
                                "w2-delete-code", {edit.path: new_source},
                                "Deletes the changed code instead of implementing the new rule", f"delete {where}"):
                            break
                    others = [m for m in V.all_mutants(mf) if m.node.split("-")[0] != mutant.node.split("-")[0]]
                    for other in others[:4]:
                        if len(wrong) >= 4:
                            break
                        sub: dict = {"mutant": other.id}
                        found = V.search(trees, mf, other.feature, sub, want=1, seconds=90)
                        if found:
                            e2 = found[0][0]
                            if e2.path == edit.path:
                                continue  # a second edit of the same file would need a three-way merge
                            keep(f"w3-other-{other.id}"[:60].rstrip("-"), {e2.path: e2.source},
                                 f"Another rule changed instead ({other.breaks})", f"mutant {other.id}")
                    if len(wrong) < 2 or wrong[0]["id"] != "w1-lookup-cheat":
                        log.setdefault("skipped", []).append(f"wrong solutions caught: {[w['id'] for w in wrong]}")
                        continue
                    text = instruction(rule, sc, observed)
                    leaks = V.leak_problems(text, [edit.path], [V.function_of(edit.path, edit.source, edit.line)],
                                            sc.run_code)
                    if leaks:
                        log.setdefault("skipped", []).append(f"instruction leaks: {leaks}")
                        continue
                    n = len(state["made"]) + 1
                    task_id = f"change-{n:02d}-{Path(cand['spec']).name[:-len('.ir.yaml')][:8]}"
                    cdir = write(task_id, f, mf, mutant, cand, edit, text, wrong, sc)
                    gate.add(task_id, functions, lines)
                    state["made"].append({"task": task_id, "spec": cand["spec"], "mutant": mutant.id,
                                          "family": family_of(mf), "operator": edit.operator, "path": edit.path,
                                          "line": edit.line, "functions": sorted(functions), "lines": sorted(lines),
                                          "gate": verdict, "contract": cdir.relative_to(V.ROOT).as_posix(),
                                          "wrong": [{k: v for k, v in w.items() if k not in ("patch", "files")}
                                                    for w in wrong]})
                    log["outcome"] = f"contract {task_id}"
                    break
                log.setdefault("outcome", "no edit became a task")
            except Exception as exc:  # noqa: BLE001
                import traceback

                log["outcome"] = f"error: {type(exc).__name__}: {exc}"[:500]
                log["traceback"] = traceback.format_exc()[-1500:].replace(str(V.ROOT), "<ROOT>").replace(
                    str(Path.home()), "<HOME>")
            state["attempts"].append(log)
            V.save(state_path, state)
            print("  ->", log.get("outcome"), flush=True)
    finally:
        trees.close()
        upstream.tree.close()
        V.save(state_path, state)
    print("made", [m["task"] for m in state["made"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
