"""Variety Stage 2: bugfix tasks on click's existing code, built from spec mutants. No model in this script.

    python scripts/research/var_bugfix.py screen              # which IR specs describe behaviour that exists at the pin
    python scripts/research/var_bugfix.py plan                # their non-equivalent mutants, least-covered cells first
    python scripts/research/var_bugfix.py build --want 8      # search a bug for each planned mutant, write contracts

``build`` goes down the plan (one bug per spec). For each mutant it
1. runs the mutant spec's tests at the pin; the failing ones are what a bug must change;
2. searches click's existing code (``repoforge.synth.bug_search``) for one edit after which every mutant test passes
   and an original test fails (PREREGISTER T1);
3. runs click's own suite on each such tree and keeps the most contained one that passes the strict gate;
4. writes the contract: the bug report (instruction), the injected bug (setup patch), the fix (reference patch), the
   original spec's tests, a reproduction script, and wrong solutions (other mutants as partial fixes, a lookup cheat,
   a patch that deletes the check).

Records: docs/research/variety/evidence/02/. Contracts: contracts/click/bugfix/. Docker calibration and the Harbor
matrix are separate steps (``repoforge task build`` / ``task validate``).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import queue
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from var_gate import Gate, elements_from  # noqa: E402

from repoforge.adapters.click_bindings import bug_report as BR  # noqa: E402
from repoforge.adapters.click_bindings.tests_render import render_module  # noqa: E402
from repoforge.generation.checks import instruction_leaks  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.ir.models import Feature  # noqa: E402
from repoforge.packaging.cards import Card, build_cards, changed_ops, family_of, plan, read_sets  # noqa: E402
from repoforge.packaging.variation import _changed_lines, _enclosing, _function_spans  # noqa: E402
from repoforge.synth.bug_search import Edit, candidates, suspiciousness  # noqa: E402
from repoforge.synth.cases import derive_cases, differential_rows  # noqa: E402
from repoforge.synth.local_tree import LocalTree  # noqa: E402
from repoforge.synth.bug_mutants import bug_mutants, library_rule_mutants  # noqa: E402
from repoforge.synth.mutants import equivalent, mutants  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PIN_DIR = ROOT / "workspace" / "click-pin"
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
EV = ROOT / "docs" / "research" / "variety" / "evidence" / "02"
WORK = ROOT / "workspace" / "variety" / "bugfix"
CONTRACTS = ROOT / "contracts" / "click" / "bugfix"
WORKERS = 4
MAX_CANDIDATES = 1200
MAX_PASSING = 4
SEARCH_SECONDS = 420
RULE_KIND = {"conflict": "cross-parameter", "require_together": "cross-parameter", "accumulate": "boundary",
             "validate": "boundary", "format_error": "error-format", "parse": "parsing",
             "resolve_precedence": "source-precedence", "record_state": "state", "help_fragment": "output-format",
             "help_option": "output-format", "activate": "parsing", "declare_check": "compatibility",
             "merge": "cross-parameter", "transform": "parsing", "extension": "output-format", "prompt": "state"}


def save(path: Path, data) -> None:  # noqa: ANN001
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def at_pin(f: Feature) -> Feature:
    """The spec read as a statement about the pinned release: no target era, the pin as its commit."""
    data = f.model_dump(mode="json", by_alias=True)
    data["target"] = None
    data["repo"] = {"adapter": "click", "commit": PIN, "tag": "8.5.1"}
    return Feature.model_validate(data)


def tests_of(f: Feature) -> str:
    return render_module(f, derive_cases(f), differential_rows(f))


def dump_spec(f: Feature) -> str:
    data = f.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    data["schema_version"] = f.schema_version
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


# --- screen -------------------------------------------------------------------------------------

def screen(_args) -> int:  # noqa: ANN001
    rows, seen = [], {}
    with LocalTree(PIN_DIR) as tree:
        for path in sorted((ROOT / "specs" / "click").rglob("*.ir.yaml")):
            rel = path.relative_to(ROOT).as_posix()
            row: dict = {"spec": rel, "variants": []}
            base = load_feature(path)
            for variant in ("as-is", "at-pin"):
                try:
                    f = base if variant == "as-is" else at_pin(base)
                    tests = tests_of(f)
                except Exception as exc:  # noqa: BLE001 - a spec the pin's era cannot express is skipped
                    row["variants"].append({"variant": variant, "error": f"{type(exc).__name__}: {exc}"[:300]})
                    continue
                run = tree.run({"test_orig.py": tests})
                failing = run.failing()
                row["variants"].append({"variant": variant, "tests": len(run.outcomes), "failing": len(failing),
                                        "first_failing": failing[:5],
                                        "tests_sha256": hashlib.sha256(tests.encode()).hexdigest(),
                                        "passes_at_pin": run.all_passed})
                if run.all_passed:
                    digest = hashlib.sha256(tests.split('"""', 2)[2].encode()).hexdigest()
                    row["selected"] = variant
                    row["duplicate_of"] = seen.get(digest)
                    seen.setdefault(digest, rel)
                    break
            row["candidate"] = bool(row.get("selected")) and not row.get("duplicate_of")
            rows.append(row)
            print(rel, row.get("selected", "skipped"), "dup" if row.get("duplicate_of") else "", flush=True)
    out = {"pin": PIN, "specs": len(rows), "pass_at_pin": sum(1 for r in rows if r.get("selected")),
           "candidates": sum(1 for r in rows if r["candidate"]), "rows": rows}
    save(EV / "screen.json", out)
    print({k: out[k] for k in ("specs", "pass_at_pin", "candidates")})
    return 0


def all_mutants(f: Feature) -> list:
    return mutants(f) + bug_mutants(f) + library_rule_mutants(f)


def candidate_feature(row: dict) -> Feature:
    f = load_feature(ROOT / row["spec"])
    return f if row["selected"] == "as-is" else at_pin(f)


# --- plan ---------------------------------------------------------------------------------------

def make_plan(_args) -> int:  # noqa: ANN001
    screened = json.loads((EV / "screen.json").read_text(encoding="utf-8"))
    cards = build_cards(read_sets([ROOT / "tasks" / "set.json"]), ROOT, {"click": ROOT / "workspace" / "click-full"})
    cands = []
    for row in screened["rows"]:
        if not row["candidate"]:
            continue
        f = candidate_feature(row)
        for m in all_mutants(f):
            changed = changed_ops(f, m.feature)
            try:
                eq = equivalent(f, m.feature)
            except Exception as exc:  # noqa: BLE001 - a mutant the interpreter cannot run is not a bug definition
                eq = {"equivalent": True, "error": str(exc)[:200]}
            cands.append({"id": f"{Path(row['spec']).parent.name}/{Path(row['spec']).name[:-8]}:{m.id}",
                          "spec": row["spec"], "variant": row["selected"], "mutant": m.id, "kind": m.kind,
                          "node": m.node, "breaks": m.breaks, "equivalent": eq["equivalent"],
                          "family": family_of(f, changed), "task_type": "bugfix", "repo": "click",
                          "changed_ops": changed})
    live = [c for c in cands if not c["equivalent"]]
    # rule-wide mutants first (one code edit can implement them, V-D17); the planner orders each group by coverage
    wide = plan([c for c in live if c["mutant"].startswith("r")], cards)
    taken = cards + [Card(id=c["id"], counted=True, repo=c["repo"], task_type=c["task_type"], surface="", family=c["family"],
                          family_from="", rules=None, interacting_rules=None, sources=None, phases=None, sites=[],
                          contract="") for c in wide[:6]]
    ordered = wide + plan([c for c in live if not c["mutant"].startswith("r")], taken)
    save(EV / "plan.json", {"mutants": len(cands), "non_equivalent": len(ordered), "order": ordered,
                            "equivalent": [c["id"] for c in cands if c["equivalent"]]})
    for c in ordered:
        print(f"{c['family']:22s} {c['kind']:20s} {c['id']}")
    return 0


# --- search -------------------------------------------------------------------------------------

def template_rewrites(f: Feature, mf: Feature) -> list[tuple[str, str]]:
    """How the mutated spec's templates differ, as string rewrites the library's own templates may contain."""
    out: list[tuple[str, str]] = []
    changed = {o.id: o for o in mf.ops}
    for o in f.ops:
        other = changed.get(o.id)
        if other is None or getattr(o, "template", None) is None or o.template == other.template:
            continue
        for name in ("value", "default", "var", "envvar", "envvars", "range", "label", "extra", "reason"):
            a = o.template.replace("{value}", "{%s}" % name)
            b = other.template.replace("{value}", "{%s}" % name)
            out.append((a, b))
    return out


def git(cwd: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(cwd), "-c", "core.autocrlf=false", *args], check=True,
                          capture_output=True).stdout


def pin_text(rel: str) -> str:
    return git(PIN_DIR, "show", f"{PIN}:{rel}").decode("utf-8")


def diff(old: dict[str, str], new: dict[str, str]) -> str:
    """A ``git diff`` between two versions of the same files."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "-q")
        for rel, text in old.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8", newline="\n")
        git(root, "add", "-A", "-f")
        for rel, text in new.items():
            (root / rel).write_text(text, encoding="utf-8", newline="\n")
        return git(root, "diff", "--no-color", "--abbrev=7").decode("utf-8")


class Trees:
    def __init__(self, n: int) -> None:
        self.q: queue.Queue = queue.Queue()
        self.all = [LocalTree(PIN_DIR) for _ in range(n)]
        for t in self.all:
            self.q.put(t)

    def close(self) -> None:
        for t in self.all:
            t.close()


def search(trees: Trees, f: Feature, mf: Feature, log: dict, *, want: int = MAX_PASSING,
           seconds: float = SEARCH_SECONDS, gate: Gate | None = None) -> list[tuple[Edit, list[str]]]:
    """Edits after which all of ``mf``'s tests pass and some of ``f``'s fail, with those failing tests.

    With ``gate``, an edit inside a function whose one-function patch the strict gate would already reject is not
    tried at all (the gate is binding, so such an edit can never become a task)."""
    mut_tests, orig_tests = tests_of(mf), tests_of(f)
    t = trees.q.get()
    try:
        base = t.run({"test_mut.py": mut_tests}, trace=True)
    finally:
        trees.q.put(t)
    must_change = base.failing()
    log.update(mutant_tests=len(base.outcomes), must_change=len(must_change))
    if not must_change:
        log["outcome"] = "the mutant spec's tests already pass at the pin: nothing to inject"
        return []
    ranked = suspiciousness(base.traces, set(must_change))
    files = sorted({p for p, _ in ranked})
    sources = {p: pin_text(p) for p in files if (PIN_DIR / p).is_file()}
    quick = must_change[:25]

    def judge(edit: Edit):  # noqa: ANN202
        tree = trees.q.get()
        try:
            tree.write(edit.path, edit.source)
            if not tree.quick("test_mut", mut_tests, quick):
                return None
            if not tree.run({"test_mut.py": mut_tests}, first_failure=True, timeout=120).all_passed:
                return None
            orig = tree.run({"test_orig.py": orig_tests}, timeout=180)
            bad = {n: orig.outcomes[n][1] for n in orig.failing()}
            if not bad or any(c not in ("ASSERTION", "MISSING_API") for c in bad.values()):
                return None
            return edit, sorted(bad)
        finally:
            tree.restore()
            trees.q.put(tree)

    passing: list[tuple[Edit, list[str]]] = []
    tried, started = 0, time.monotonic()
    gen = candidates(sources, ranked, template_rewrites(f, mf))
    blocked: dict[tuple[str, int], bool] = {}

    def allowed(edit: Edit) -> bool:
        key = (edit.path, edit.line)
        if key not in blocked:
            fn = function_of(edit.path, sources[edit.path], edit.line)
            blocked[key] = not gate.score({fn}, set())["passes"]
            if blocked[key]:
                skipped_functions.add(fn)
        return not blocked[key]

    skipped_functions: set[str] = set()
    if gate is not None:
        gen = filter(allowed, gen)
    with ThreadPoolExecutor(max_workers=len(trees.all)) as pool:
        while tried < MAX_CANDIDATES and len(passing) < want:
            if time.monotonic() - started > seconds or (passing and time.monotonic() - started > seconds / 2):
                break
            batch = [e for _, e in zip(range(len(trees.all) * 4), gen)]
            if not batch:
                break
            for res in pool.map(judge, batch):
                if res is not None and len(passing) < want:
                    passing.append(res)
            tried += len(batch)
    if gate is not None:
        log["functions_skipped_by_gate"] = sorted(skipped_functions)
    log.update(candidates_tried=tried, search_seconds=round(time.monotonic() - started, 1),
               ranked_lines=len(ranked), passing=[{"operator": e.operator, "path": e.path, "line": e.line,
                                                   "detail": e.detail, "original_failing": len(bad)}
                                                  for e, bad in passing])
    if not passing:
        log["outcome"] = "no single edit implements the mutated spec"
    return passing


class Upstream:
    """click's own suite on the host: which tests an edit breaks (screening only; the build re-measures in Docker)."""

    def __init__(self) -> None:
        self.tree = LocalTree(PIN_DIR, with_tests=True)
        base = self.tree.run(target="tests", timeout=900)
        self.passing = {n for n, (s, _) in base.outcomes.items() if s == "PASSED"}
        self.baseline = {"passed": len(self.passing), "failing_on_host": base.failing()}

    def broken_by(self, path: str, source: str) -> list[str]:
        try:
            self.tree.write(path, source)
            run = self.tree.run(target="tests", timeout=900)
        finally:
            self.tree.restore()
        return sorted(n for n in self.passing if run.outcomes.get(n, ("MISSING", None))[0] != "PASSED")


def function_of(path: str, source: str, line: int) -> str:
    return f"{path}::{_enclosing(_function_spans(source), line)}"


def sites_of_fix(path: str, buggy: str, original: str) -> tuple[set[str], set[str]]:
    patch = diff({path: buggy}, {path: original})
    return elements_from(_changed_lines(patch), {path: buggy}, {path: original})


# --- wrong solutions ----------------------------------------------------------------------------

def deletions(path: str, buggy: str, line: int):  # noqa: ANN201
    """The buggy file with the statements around the injected line deleted, smallest enclosing statement first."""
    tree = ast.parse(buggy)
    around = sorted((n for n in ast.walk(tree) if isinstance(n, ast.stmt)
                     and not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     and n.lineno <= line <= (n.end_lineno or n.lineno)), key=lambda n: (n.end_lineno - n.lineno))
    if not around:  # the injected line was deleted: remove the neighbouring statements instead
        around = sorted((n for n in ast.walk(tree) if isinstance(n, ast.If) and abs(n.lineno - line) <= 6),
                        key=lambda n: abs(n.lineno - line))
    lines = buggy.split("\n")
    for node in around:
        start, end = node.lineno - 1, node.end_lineno
        indent = lines[start][: len(lines[start]) - len(lines[start].lstrip())]
        if lines[start].lstrip().startswith("elif "):
            continue
        new = "\n".join(lines[:start] + [indent + "pass"] + lines[end:])
        try:
            compile(new, path, "exec")
        except SyntaxError:
            continue
        yield new, f"lines {start + 1}-{end}"


def judge_wrong(tree: LocalTree, files: dict[str, str], orig_tests: str) -> list[str] | None:
    """The original tests this wrong tree fails by assertion (None when it passes everything or does not run)."""
    try:
        for rel, text in files.items():
            tree.write(rel, text)
        run = tree.run({"test_orig.py": orig_tests}, timeout=180)
    finally:
        tree.restore()
    bad = [n for n in run.failing() if run.outcomes[n][1] == "ASSERTION"]
    return bad or None


def named(failing: list[str]) -> list[str]:
    return (sorted(n for n in failing if not n.startswith("test_differential")) or sorted(failing))[:3]


def wrong_solutions(trees: Trees, f: Feature, chosen: Edit, sc: BR.Scenario, others: list, log: dict) -> list[dict]:
    path, buggy = chosen.path, chosen.source
    orig_tests = tests_of(f)
    out: list[dict] = []
    seen = {(path, buggy), (path, pin_text(path))}

    def keep(wid: str, files: dict[str, str], breaks: str, how: str) -> bool:
        key = tuple(sorted(files.items()))
        if any((p, s) in seen for p, s in key if len(files) == 1):
            return False
        tree = trees.q.get()
        try:
            failing = judge_wrong(tree, files, orig_tests)
        finally:
            trees.q.put(tree)
        if failing is None:
            log.setdefault("not_caught", []).append({"id": wid, "how": how})
            return False
        base = {rel: (buggy if rel == path else pin_text(rel)) for rel in files}
        out.append({"id": wid, "patch": diff(base, files), "breaks": breaks, "expect_failing": named(failing),
                    "failing": len(failing), "how": how})
        seen.update(key)
        return True

    # 1. a lookup cheat that special-cases only the reported case (the bug stays everywhere else)
    core = "src/click/core.py"
    try:
        cheat_core = BR.lookup_cheat(sc, buggy if path == core else pin_text(core))
        files = {core: cheat_core} if path == core else {core: cheat_core, path: buggy}
        tree = trees.q.get()
        try:
            for rel, text in files.items():
                tree.write(rel, text)
            probe = tree.run({"test_orig.py": orig_tests}, [f"test_orig.py::{sc.test_name}"], timeout=120)
        finally:
            tree.restore()
            trees.q.put(tree)
        log["cheat_passes_reported_case"] = probe.all_passed
        if probe.all_passed:
            keep("w1-lookup-cheat", {core: cheat_core} if path == core else files,
                 "Lookup cheat: answers only the reported program from a table; the bug stays everywhere else",
                 "lookup-cheat")
        else:
            log["cheat_probe_output"] = probe.output[-800:]
    except ValueError as exc:
        log["cheat_error"] = str(exc)
    # 2. delete the check around the injected line
    for new, where in deletions(path, buggy, chosen.line):
        if keep("w2-delete-check", {path: new},
                "Deletes the code around the bug instead of correcting it", f"delete {where}"):
            break
    # 3. partial fixes: the tree that implements another mutant of the same spec
    for m in others:
        if sum(1 for w in out if w["id"].startswith("w3-")) >= 2:
            break
        sub: dict = {"mutant": m.id}
        found = search(trees, f, m.feature, sub, want=1, seconds=240)
        log.setdefault("partial_searches", []).append(sub)
        if not found:
            continue
        edit = found[0][0]
        if edit.path == path:
            files = {path: edit.source}
        else:  # the other mutant lives in another file: the bug is restored, the other rule broken
            files = {path: pin_text(path), edit.path: edit.source}
        wid = f"w3-partial-{m.id}"[:60].rstrip("-")
        keep(wid, files, f"Partial fix: removes this bug but breaks another rule ({m.breaks})", f"mutant {m.id}")
    return out


# --- contract -----------------------------------------------------------------------------------

def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def toml_list(xs: list[str]) -> str:
    return "[" + ", ".join(toml_str(x) for x in xs) + "]"


def observe(buggy_files: dict[str, str], program: str) -> str:
    with LocalTree(PIN_DIR) as tree:
        for rel, text in buggy_files.items():
            tree.write(rel, text)
        proc = subprocess.run([sys.executable, "-c", program], capture_output=True, cwd=tree.work, timeout=120,
                              env={**__import__("os").environ, "PYTHONPATH": str(tree.src),
                                   "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
    out = proc.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    if proc.returncode != 0:
        out += proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n").strip().splitlines()[-1] + "\n"
    return out


def leak_problems(text: str, paths: list[str], functions: list[str], program: str) -> list[str]:
    """Beyond the factory's leak check: no changed file, and no changed function the program itself does not name."""
    problems = list(instruction_leaks(text))
    prose = text.replace(program.rstrip("\n"), "")
    for p in paths:
        if p in text or Path(p).name in prose:
            problems.append(f"names the changed file {p}")
    for fn in functions:
        short = fn.split("::", 1)[1].split(".")[-1]
        if not short.startswith("<") and short not in ("__init__",) and short in prose:
            problems.append(f"names the changed function {short}")
    return problems


def write_contract(task_id: str, f: Feature, mutant, cand: dict, chosen: Edit, broken: list[str],  # noqa: ANN001
                   sc: BR.Scenario, observed: str, wrong: list[dict]) -> Path:
    path, buggy = chosen.path, chosen.source
    original = pin_text(path)
    setup, fix = diff({path: original}, {path: buggy}), diff({path: buggy}, {path: original})
    instruction = BR.instruction(sc, observed)
    fn = function_of(path, buggy, chosen.line)
    leaks = leak_problems(instruction, [path], [fn], sc.run_code)
    if leaks:
        raise ValueError(f"instruction leaks: {leaks}")
    spec_source = ROOT / cand["spec"]
    spec_bytes = (spec_source.read_bytes().replace(b"\r\n", b"\n") if cand["variant"] == "as-is"
                  else dump_spec(f).encode())
    mutant_bytes = dump_spec(mutant.feature).encode()
    cdir = CONTRACTS / task_id
    if cdir.exists():
        shutil.rmtree(cdir)
    (cdir / "wrong").mkdir(parents=True)
    files = {"instruction.md": instruction.encode(), "reference.diff": fix.encode(), "setup.diff": setup.encode(),
             "test_feature.py": tests_of(f).encode(), "repro.py": BR.reproduction(sc).encode(),
             "spec.ir.yaml": spec_bytes, "mutant.ir.yaml": mutant_bytes}
    for w in wrong:
        files[f"wrong/{w['id']}.diff"] = w["patch"].encode()
    for rel, data in files.items():
        (cdir / rel).write_bytes(data)
    changed = changed_ops(f, mutant.feature)
    kinds = sorted({RULE_KIND[k] for k in changed.values() if k in RULE_KIND}) or ["compatibility"]
    area = ("help-formatting" if any(k.startswith("help") for k in changed.values()) else
            "types" if path.endswith("types.py") else "core-parsing")
    lines = [
        "# Generated by scripts/research/var_bugfix.py from an IR spec and one of its mutants. Do not edit:",
        "# change the spec or the generators and re-run.",
        'schema_version = "repoforge-contract/1"', 'instruction = "instruction.md"',
        'reference_patch = "reference.diff"', 'feature_tests = "test_feature.py"', 'setup_patch = "setup.diff"',
        'reproduction = "repro.py"', "",
        "[repo]", 'url = "https://github.com/pallets/click"', 'tag = "8.5.1"', f'commit = "{PIN}"',
        'adapter = "click"', "",
        "[task]", f"id = {toml_str(task_id)}", f"title = {toml_str(BR.title(sc.kind))}", 'type = "bugfix"',
        f"description = {toml_str(BR.title(sc.kind) + '. The repository has a bug; the instruction shows one case.')}",
        'difficulty = "medium"', "expert_time_estimate_min = 30", "junior_time_estimate_min = 120",
        'keywords = ["click", "python", "cli", "bugfix"]',
        'guard_note = "Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep '
        'them passing."', "",
        "[task.variation]", f"area = {toml_str(area)}", f"rule_kinds = {toml_list(kinds)}",
        'api_surface = "changed-behaviour"', "",
        "[task.public_prior_attempt]",
        "# The bug is injected by RepoForge; the fix is the pinned code itself (see KNOWN_LIMITATIONS).",
        'kind = "none"', "urls = []", ""]
    for w in wrong:
        lines += ["[[wrong_patches]]", f"id = {toml_str(w['id'])}", f'path = "wrong/{w["id"]}.diff"',
                  f"breaks = {toml_str(w['breaks'])}", f"expect_failing = {toml_list(w['expect_failing'])}", ""]
    lines += ["[resources]", "cpus = 2", "memory_mb = 4096", "agent_timeout_sec = 1800", "verifier_timeout_sec = 600",
              "build_timeout_sec = 900", "",
              "[extensions.repoforge_ir]", 'path = "spec.ir.yaml"',
              f"sha256 = {toml_str(hashlib.sha256(spec_bytes).hexdigest())}",
              f"spec_provenance = {toml_str(f.provenance)}", 'reference_provenance = "deterministic+search"',
              'tests_provenance = "deterministic"', 'instruction_provenance = "deterministic"',
              'wrong_patches_provenance = ["deterministic", "search"]', "determinism_ratio = 1.0", "",
              "[extensions.repoforge_bug]", 'mutant_spec = "mutant.ir.yaml"',
              f"mutant_sha256 = {toml_str(hashlib.sha256(mutant_bytes).hexdigest())}",
              f"source_spec = {toml_str(cand['spec'])}", f"spec_read = {toml_str(cand['variant'])}",
              f"mutant_id = {toml_str(mutant.id)}", f"mutation = {toml_str(mutant.kind)}",
              f"node = {toml_str(mutant.node)}", f"breaks = {toml_str(mutant.breaks)}",
              f"injected_by = {toml_str('code search: ' + chosen.operator)}",
              f"reported_case = {toml_str(sc.test_name)}",
              f"upstream_tests_broken_on_host = {len(broken)}", ""]
    (cdir / "contract.toml").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return cdir


# --- build --------------------------------------------------------------------------------------

def build(args) -> int:  # noqa: ANN001
    planned = json.loads((EV / "plan.json").read_text(encoding="utf-8"))["order"]
    screened = {r["spec"]: r for r in json.loads((EV / "screen.json").read_text(encoding="utf-8"))["rows"]}
    state_path = EV / "build.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"attempts": [],
                                                                                              "made": []}
    done = {a["id"] for a in state["attempts"]}
    gate = Gate()
    for m in state["made"]:
        gate.add(m["task"], set(m["functions"]), set(m["lines"]))
    upstream = Upstream()
    state["upstream_host_baseline"] = upstream.baseline
    trees = Trees(WORKERS)
    deadline = time.monotonic() + args.minutes * 60
    try:
        for cand in planned:
            if len(state["made"]) >= args.want or time.monotonic() > deadline:
                break
            used_specs = {m["spec"] for m in state["made"]}
            if cand["id"] in done or cand["spec"] in used_specs:
                continue
            if args.only and cand["id"] not in args.only:
                continue
            fams = [m["family"] for m in state["made"]]
            if fams.count(cand["family"]) >= args.per_family:
                continue
            log: dict = {"id": cand["id"], "family": cand["family"], "kind": cand["kind"], "breaks": cand["breaks"]}
            print("==", cand["id"], cand["family"], time.strftime("%H:%M:%S"), flush=True)
            f = candidate_feature(screened[cand["spec"]])
            ms = {m.id: m for m in all_mutants(f)}
            mutant = ms[cand["mutant"]]
            try:
                passing = search(trees, f, mutant.feature, log, gate=gate)
                ranked = []
                for edit, bad in passing:
                    broken = upstream.broken_by(edit.path, edit.source)
                    functions, lines = sites_of_fix(edit.path, edit.source, pin_text(edit.path))
                    verdict = gate.score(functions, lines)
                    ranked.append((not verdict["passes"], not 1 <= len(broken) <= 60, len(broken),
                                   len(edit.detail), len(ranked), edit, bad, broken, functions, lines, verdict))
                ranked.sort(key=lambda r: r[:5])
                log["choices"] = [{"operator": r[5].operator, "line": r[5].line, "path": r[5].path,
                                   "upstream_broken": r[2], "gate_passes": not r[0],
                                   "nearest": r[10]["nearest"]} for r in ranked]
                made = None
                for r in ranked:
                    if r[0] or r[2] > 200:
                        continue
                    _, _, _, _, _, edit, bad, broken, functions, lines, verdict = r
                    scenarios = [n for n in BR.all_scenarios(f) if n in bad]
                    if len(bad) < 2 or not scenarios:
                        log.setdefault("skipped", []).append("fewer than 2 original tests fail, or no usable case")
                        continue
                    sc = observed = None
                    for name in scenarios[:6]:
                        trial = BR.scenario(f, name)
                        got = observe({edit.path: edit.source}, trial.run_code)
                        lines_got = got.rstrip("\n").splitlines()
                        differs = ([lines_got[0], lines_got[-1]] != trial.expected.splitlines()
                                   if trial.last_line_only and lines_got else got.rstrip("\n") != trial.expected)
                        clean = observe({}, trial.run_code).rstrip("\n").splitlines()
                        ok_at_pin = ([clean[0], clean[-1]] == trial.expected.splitlines() if trial.last_line_only
                                     else "\n".join(clean) == trial.expected)
                        if differs and ok_at_pin:
                            sc, observed = trial, got
                            break
                    if sc is None:
                        log.setdefault("skipped", []).append("no failing case reproduces as a standalone program")
                        continue
                    others = [m for m in ms.values() if m.id != mutant.id and m.kind != "widen-sources"
                              and not equivalent(f, m.feature)["equivalent"]]
                    others.sort(key=lambda m: (m.node == mutant.node, m.kind == mutant.kind, m.id))
                    wrong = wrong_solutions(trees, f, edit, sc, others[:5], log)
                    if len(wrong) < 2 or not any(w["how"] == "lookup-cheat" for w in wrong):
                        log.setdefault("skipped", []).append(
                            f"wrong solutions caught: {[w['id'] for w in wrong]} (the lookup cheat and one other "
                            "are required)")
                        continue
                    n = len(state["made"]) + 1
                    spec8 = Path(cand["spec"]).name[:-len(".ir.yaml")][:8]
                    task_id = f"bug-{n:02d}-{spec8}"
                    cdir = write_contract(task_id, f, mutant, cand, edit, broken, sc, observed, wrong)
                    gate.add(task_id, functions, lines)
                    made = {"task": task_id, "spec": cand["spec"], "variant": cand["variant"],
                            "mutant": mutant.id, "family": cand["family"], "operator": edit.operator,
                            "path": edit.path, "line": edit.line, "detail": edit.detail,
                            "upstream_broken_on_host": broken, "original_failing": len(bad),
                            "functions": sorted(functions), "lines": sorted(lines), "gate": verdict,
                            "contract": cdir.relative_to(ROOT).as_posix(),
                            "wrong": [{k: v for k, v in w.items() if k != "patch"} for w in wrong]}
                    state["made"].append(made)
                    log["outcome"] = f"contract {task_id}"
                    break
                if made is None and passing:
                    log.setdefault("outcome", "no passing edit could become a task")
            except Exception as exc:  # noqa: BLE001 - one candidate's failure must not stop the run
                import traceback

                log["outcome"] = f"error: {type(exc).__name__}: {exc}"[:500]
                log["traceback"] = traceback.format_exc()[-1500:].replace(str(ROOT), "<ROOT>").replace(
                    str(Path.home()), "<HOME>")
            state["attempts"].append(log)
            save(state_path, state)
            print("  ->", log.get("outcome"), "tried", log.get("candidates_tried"), flush=True)
    finally:
        trees.close()
        upstream.tree.close()
        save(state_path, state)
    print("made", [m["task"] for m in state["made"]])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("screen")
    sub.add_parser("plan")
    b = sub.add_parser("build")
    b.add_argument("--want", type=int, default=8)
    b.add_argument("--per-family", type=int, default=3)
    b.add_argument("--minutes", type=float, default=90)
    b.add_argument("--only", nargs="*")
    args = ap.parse_args()
    return {"screen": screen, "plan": make_plan, "build": build}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
