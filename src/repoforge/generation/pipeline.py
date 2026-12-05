"""One generation attempt: brief -> drafts -> local checks -> contract -> ``task build`` -> ``task validate``.

Models only draft. Every acceptance decision is made by code: the static checks, the local runs,
and finally the unchanged Step 2 validator (Harbor oracle, nop, wrong patches, oracle repeat).

Repair budget (STEP3 §4.6): at most one repair call per role, each fed the exact error code saw.
Weak-test feedback (§4.7) is separate: if a drafted wrong patch passes every test, the test writer
is told the *rule* that patch broke (never its code), once, and everything is re-checked.

Best-of-N (local-model improvements): when a role's chain starts with a local (free) backend, its
first draft is drafted up to N times (candidate 1 greedy, the others sampled) and every candidate
goes through the same cheap local checks the pipeline applies anyway:

| Role | Candidate checks | Ranked by |
|---|---|---|
| spec | schema, brief constraints, novelty, contamination, instruction leaks | number of problems |
| tests | static checks, then a nop run in Docker (collects, guards pass, new tests fail cleanly) | static problems, nop problems |
| implement | edits apply and compile, then the reference against its own tests in Docker | apply/import failure, failing tests |
| adversary | each wrong patch applies, compiles and imports, differs from the reference, fails by assertion or survives | valid patches, then caught |

The best candidate is kept; drafting stops early at a candidate with no problem left. The usual
single repair round then gets the exact error of the kept candidate. Every candidate's check result
is recorded in ``attempt.json`` (``candidates``).
"""

from __future__ import annotations

import ast
import dataclasses
import json
import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from repoforge.contracts.loader import load_contract
from repoforge.contracts.models import RepoRef
from repoforge.core.exceptions import RepoForgeError
from repoforge.core.hashing import sha256_bytes
from repoforge.drafting.base import DraftingError, EndpointError, DraftRequest
from repoforge.drafting.chain import Drafter
from repoforge.generation import checks, novelty
from repoforge.generation.edits import (EditError, Tree, _span, apply_edits, apply_patch, changed_symbols, checkout,
                                        ensure_exports, git, reset, symbol_source, top_symbols, unified_diff)
from repoforge.generation.examples import style_examples, worked_examples
from repoforge.generation.localcheck import LocalChecker, RunOutcome, failure_digest
from repoforge.generation.roles import (SpecDraft, adversary_request, implement_request, required_cases,
                                        spec_request, suite_request)
from repoforge.generation.study import area_excerpt, show

NOP_OK = {"MISSING_API", "ASSERTION"}
WHOLE_FILE_LINES = 400  # files up to this size are shown whole
WHOLE_FILE_CHARS = 50000  # a bare-path touch point on a larger file must name its symbols


class AttemptRejected(Exception):
    def __init__(self, stage: str, reason: str) -> None:
        super().__init__(f"{stage}: {reason}")
        self.stage = stage
        self.reason = reason


@dataclass
class AttemptResult:
    attempt_id: str
    brief: dict[str, Any]
    verdict: str = "REJECTED"
    stage: str = ""
    reasons: list[str] = field(default_factory=list)
    task_id: str | None = None
    repairs: dict[str, int] = field(default_factory=dict)
    weak_test_feedback: list[str] = field(default_factory=list)
    stage_seconds: dict[str, float] = field(default_factory=dict)
    wrong_drafted: int = 0
    wrong_caught: int = 0
    wrong_dropped: list[str] = field(default_factory=list)
    auto_exports: list[str] = field(default_factory=list)
    disputed_tests_removed: list[str] = field(default_factory=list)
    upstream_later: list[dict[str, Any]] = field(default_factory=list)
    local_runs: list[dict[str, Any]] = field(default_factory=list)
    candidates: list[dict[str, Any]] = field(default_factory=list)  # best-of-N: every candidate's check result
    best_of: dict[str, int] = field(default_factory=dict)  # role -> candidates per first draft
    contract_dir: str | None = None
    package_dir: str | None = None
    validation: dict[str, Any] | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def cost_usd(self) -> float:
        return round(sum(c.get("cost_usd") or 0.0 for c in self.calls), 6)


@dataclass
class Verdict:
    """A candidate's local-check result. Lower ``rank`` is better; ``ok`` means no problem left."""

    ok: bool
    rank: tuple[int, ...]
    note: str
    value: Any = None


def _outline(text: str) -> str:
    """Top-level functions/classes and methods of a module with their first lines (signatures)."""
    lines = text.split("\n")
    out = []
    for n in ast.parse(text).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append(f"{n.lineno:5}: {lines[n.lineno - 1].strip()}")
            if isinstance(n, ast.ClassDef):
                out += [f"{m.lineno:5}:     {lines[m.lineno - 1].strip()}" for m in n.body
                        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return "\n".join(out)


def gather_source(clone: Path, commit: str, touch_points: list[str], init_path: str, max_chars: int = 90000) -> str:
    """Exact source the implementer may read: whole files where they are small (or named without a
    symbol and short enough), otherwise the module header, an outline of every symbol, and the
    complete source of each named symbol."""
    wanted: dict[str, list[str]] = {}
    for tp in [*touch_points, init_path]:
        path, _, sym = tp.partition("::")
        wanted.setdefault(path, [])
        if sym and sym not in wanted[path]:
            wanted[path].append(sym)
    chunks: list[str] = []
    for path, syms in wanted.items():
        text = show(clone, commit, path)
        lines = text.split("\n")
        if len(lines) <= WHOLE_FILE_LINES or (not syms and len(text) <= WHOLE_FILE_CHARS):
            chunks.append(f"### {path} (whole file, {len(lines)} lines)\n```python\n{text}\n```")
            continue
        tree = ast.parse(text)
        first_def = next((n.lineno for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))), 40)
        head = "\n".join(lines[: min(first_def - 1, 60)])
        parts = [f"### {path} (excerpts; the file has {len(lines)} lines)", f"# --- module header ---\n{head}",
                 "# --- outline (line: signature) ---\n" + "\n".join(f"# {ln}" for ln in _outline(text).split("\n"))]
        for sym in syms:
            try:
                a, b, _ = _span(tree, sym)
            except EditError:
                parts.append(f"# --- {sym}: not found in {path} ---")
                continue
            parts.append(f"# --- {sym} (lines {a}-{b}, complete) ---\n" + "\n".join(lines[a - 1 : b]))
        chunks.append(parts[0] + "\n```python\n" + "\n\n".join(parts[1:]) + "\n```")
    out = "\n\n".join(chunks)
    return out if len(out) <= max_chars else out[: max_chars - 60] + "\n... (source truncated to fit the context)\n"


def import_error_excerpt(output: str) -> str:
    """The traceback lines that point into the package (not the test module) plus the final error."""
    lines = output.splitlines()
    keep = [ln for ln in lines if "/app/src/" in ln or ln.startswith("E   ") and "test_feature" not in ln]
    tail = [ln for ln in lines if ln.strip() and not ln.startswith(("=", "_"))][-3:]
    return "\n".join((keep[-14:] or []) + tail)[-2000:]


def render_instruction(spec: SpecDraft, repo: RepoRef, adapter: Any, task_type: str) -> str:
    project = repo.url.removeprefix("https://github.com/")
    what = {"feature": "feature", "change": "change", "bugfix": "fix"}[task_type]
    rules = "\n".join(f"- **{r.id}.** {r.text.strip()}" for r in spec.rules)
    return (
        f"# {spec.title.strip()}\n\n"
        f"The repository in `/app` is [{project}]({repo.url}) at release {repo.tag}, installed in editable mode. "
        f"Implement the {what} below in {adapter.module}'s source code (`/app/{adapter.source_root}/{adapter.module}`).\n\n"
        f"## Goal\n\n{spec.goal.strip()}\n\n"
        f"## Public API\n\n{spec.api_sketch.strip()}\n\n"
        f"## Rules\n\n{rules}\n\n"
        "## Constraints\n\n"
        f"- Keep all existing behaviour and {adapter.module}'s existing test suite passing.\n"
        "- Do not add new dependencies.\n"
    )


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=True)


def contract_toml(spec: SpecDraft, repo: RepoRef, brief: dict[str, Any], wrong: list[dict[str, Any]],
                  has_guards: bool, provenance: str) -> str:
    cell = brief["cell"]
    kinds = []
    for r in spec.rules:
        if r.kind not in kinds:
            kinds.append(r.kind)
    lines = [
        f"# Generated by RepoForge (Step 3): {provenance}",
        "# Drafted by models, checked by code, accepted only by verifier evidence. Do not edit by hand.",
        'schema_version = "repoforge-contract/1"',
        'instruction = "instruction.md"',
        'reference_patch = "reference.diff"',
        'feature_tests = "test_feature.py"',
        "",
        "[repo]",
        f"url = {_toml_str(repo.url)}",
        f"tag = {_toml_str(repo.tag)}",
        f"commit = {_toml_str(repo.commit)}",
        f"adapter = {_toml_str(repo.adapter)}",
        "",
        "[task]",
        f"id = {_toml_str(spec.task_id)}",
        f"title = {_toml_str(spec.title.strip())}",
        f"type = {_toml_str(cell['task_type'])}",
        f"description = {_toml_str(spec.description.strip())}",
        f"difficulty = {_toml_str(spec.difficulty)}",
        f"expert_time_estimate_min = {spec.expert_time_estimate_min}",
        f"junior_time_estimate_min = {max(spec.junior_time_estimate_min, spec.expert_time_estimate_min)}",
        f"keywords = [{', '.join(_toml_str(k) for k in spec.keywords)}]",
    ]
    if has_guards:
        lines.append(f"guard_note = {_toml_str(spec.guard_note.strip())}")
    lines += [
        "",
        "[task.variation]",
        f"area = {_toml_str(cell['area'])}",
        f"rule_kinds = [{', '.join(_toml_str(k) for k in kinds)}]",
        f"api_surface = {_toml_str(cell['api_surface'])}",
        "",
        "[task.public_prior_attempt]",
        "# Novelty and contamination checked by code (repoforge.generation.novelty): no new name exists at",
        "# the pin, and none appears in upstream history after it.",
        'kind = "none"',
        "urls = []",
    ]
    for w in wrong:
        lines += ["", "[[wrong_patches]]", f"id = {_toml_str(w['id'])}", f"path = {_toml_str(w['path'])}",
                  f"breaks = {_toml_str(w['breaks'])}",
                  f"expect_failing = [{', '.join(_toml_str(t) for t in w['expect_failing'])}]"]
    return "\n".join(lines) + "\n"


def _taken_names(roots: list[Path]) -> set[str]:
    """New public names of contracts that already exist (generated ones record them)."""
    from repoforge.packaging.factory import find_contracts

    names: set[str] = set()
    for root in roots:
        for cdir in find_contracts(root) if root.is_dir() else []:
            gen = cdir / "generation.json"
            if gen.is_file():
                names |= {n.strip() for n in json.loads(gen.read_text(encoding="utf-8")).get("new_public_names", [])}
    return names


class Generator:
    def __init__(self, *, adapter: Any, repo: RepoRef, clone: Path, study: dict[str, Any], drafter: Drafter,
                 work: Path, contracts_out: Path, tasks_out: Path, evidence: Path, data_dir: Path,
                 existing_ids: set[str], validate: bool = True, best_of: int = 1, sample_temperature: float = 0.7,
                 contract_roots: list[Path] | None = None) -> None:
        self.adapter = adapter
        self.repo = repo
        self.clone = clone
        self.study = study
        self.drafter = drafter
        self.work = work
        self.contracts_out = contracts_out
        self.tasks_out = tasks_out
        self.evidence = evidence
        self.data_dir = data_dir
        self.existing_ids = set(existing_ids)
        self.validate = validate
        self.checker = LocalChecker(adapter, repo, work / "localcheck")
        self.init_path = f"{adapter.source_root}/{adapter.module}/__init__.py"
        self.editable = (f"{adapter.source_root}/{adapter.module}",)
        # best-of-N only where drafting is free and local: the role's chain starts with ollama (or a replay)
        self.best_of = best_of
        self.best_of_roles = {r: (best_of if getattr(drafter.backends_for(r)[0], "local", False) else 1)
                              for r in ("spec", "tests", "implement", "adversary")}
        self.sample_temperature = sample_temperature
        self.contract_roots = list(contract_roots or [])
        self._trees: dict[bytes, Tree] = {}  # patch -> the tree it was computed from
        self._exports_added: dict[bytes, list[str]] = {}
        self._run_cache: dict[str, RunOutcome] = {}
        self._file_chars: dict[str, int] = {}

    # -- helpers ---------------------------------------------------------------------------

    def _call(self, res: AttemptResult, req: Any, *, repair: bool = False) -> Any:
        if repair:
            res.repairs[req.role] = res.repairs.get(req.role, 0) + 1
        try:
            out = self.drafter.call(res.attempt_id, req)
        except EndpointError:
            raise  # not this attempt's fault: stop the run
        except DraftingError as exc:
            raise AttemptRejected(req.role, f"{exc.code}: {exc.message} {exc.details}") from None
        return out.parsed

    def _best(self, res: AttemptResult, build: Callable[[], DraftRequest],
              evaluate: Callable[[Any], Verdict]) -> tuple[Any, Verdict]:
        """Draft up to ``best_of`` candidates, check each, keep the best; stop at the first with no problem."""
        best: tuple[Any, Verdict, int] | None = None
        first = build()
        for k in range(self.best_of_roles.get(first.role, 1)):
            req = build() if k else first
            if k:
                req = dataclasses.replace(req, candidate=k, temperature=self.sample_temperature)
            try:
                parsed = self._call(res, req)
            except AttemptRejected as exc:
                if best is None:
                    raise
                res.candidates.append({"role": req.role, "candidate": k, "ok": False, "rank": None,
                                       "note": f"drafting failed: {exc.reason[:200]}", "chosen": False})
                break
            v = evaluate(parsed)
            res.candidates.append({"role": req.role, "candidate": k, "ok": v.ok, "rank": list(v.rank),
                                   "note": v.note[:400], "chosen": False})
            if best is None or v.rank < best[1].rank:
                best = (parsed, v, len(res.candidates) - 1)
            if v.ok:
                break
        assert best is not None
        res.candidates[best[2]]["chosen"] = True
        return best[0], best[1]

    def _tree_after(self, base: Path, patch: bytes) -> Tree:
        """The pin plus ``patch``, in memory."""
        if not patch.strip():
            return Tree(base)
        if patch in self._trees:
            return self._trees[patch].copy()
        # a patch this generator did not compute (e.g. from a replay): apply it with git, read, restore
        reset(base)
        apply_patch(base, patch)
        names = git(base, "diff", "--name-only", "HEAD").decode().split()
        names += git(base, "ls-files", "--others", "--exclude-standard").decode().split()
        changed = {n: (base / n).read_bytes().decode("utf-8") for n in names if (base / n).is_file()}
        reset(base)
        return Tree(base, changed)

    def _patch_from_edits(self, base: Path, edits: list[Any], on_top: bytes = b"",
                          exports: list[str] | None = None) -> bytes:
        tree = self._tree_after(base, on_top)
        apply_edits(tree, edits, self.editable)
        added = ensure_exports(tree, self.editable[0], exports) if exports else []
        patch = unified_diff(tree)
        self._trees[patch] = tree
        self._exports_added[patch] = added
        return patch

    def _local(self, res: AttemptResult, label: str, patch: bytes, tests: str | None) -> RunOutcome:
        """Run tests against a patch in the agent image; identical (patch, tests) pairs run once."""
        key = sha256_bytes(patch) + sha256_bytes((tests or "").encode())
        if key in self._run_cache:
            return self._run_cache[key]
        t0 = time.monotonic()
        out = self.checker.run(f"{res.attempt_id}-{label}", patch, tests)
        res.local_runs.append(out.summary())
        res.stage_seconds["local_runs"] = round(res.stage_seconds.get("local_runs", 0.0) + time.monotonic() - t0, 1)
        self._run_cache[key] = out
        return out

    def _timed(self, res: AttemptResult, stage: str, t0: float) -> None:
        res.stage_seconds[stage] = round(res.stage_seconds.get(stage, 0.0) + time.monotonic() - t0, 1)

    def _chars(self, path: str) -> int:
        if path not in self._file_chars:
            try:
                self._file_chars[path] = len(show(self.clone, self.repo.commit, path))
            except Exception:  # noqa: BLE001 - unknown paths are reported by check_spec
                self._file_chars[path] = 0
        return self._file_chars[path]

    # -- one attempt -------------------------------------------------------------------------

    def attempt(self, brief: dict[str, Any], attempt_id: str) -> AttemptResult:
        res = AttemptResult(attempt_id=attempt_id, brief=brief, best_of=dict(self.best_of_roles))
        adir = self.drafter.run_dir / attempt_id
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "brief.json").write_text(json.dumps(brief, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                                         newline="\n")
        n_calls = len(self.drafter.calls)
        base = self.work / attempt_id / "checkout"
        try:
            checkout(self.clone, self.repo.commit, base)
            self._run(res, brief, base, adir)
        except AttemptRejected as exc:
            res.verdict, res.stage = "REJECTED", exc.stage
            res.reasons.append(f"{exc.stage}: {exc.reason}")
        except (EditError, RepoForgeError) as exc:
            res.verdict, res.stage = "REJECTED", res.stage or "internal"
            res.reasons.append(f"{type(exc).__name__}: {exc}")
        finally:
            res.calls = self.drafter.calls[n_calls:]
            shutil.rmtree(self.work / attempt_id, ignore_errors=True)
            (adir / "attempt.json").write_text(json.dumps(asdict(res), indent=2, sort_keys=True, default=str) + "\n",
                                               encoding="utf-8", newline="\n")
        return res

    def _run(self, res: AttemptResult, brief: dict[str, Any], base: Path, adir: Path) -> None:
        cell = brief["cell"]
        task_type = cell["task_type"]

        # 1. spec writer
        res.stage = "spec"
        t0 = time.monotonic()
        excerpt = area_excerpt(self.study, cell["area"])
        self._public_api = excerpt
        examples = worked_examples(self.contract_roots, self.drafter.run_dir.parent, brief)
        self._style = style_examples(self.clone, self.repo.commit, self.adapter, cell["area"])

        def check_spec_draft(draft: SpecDraft) -> Verdict:
            problems, nov = self._spec_problems(draft, brief)
            return Verdict(not problems, (len(problems),), "; ".join(problems[:3]) or "ok", (problems, nov))

        spec, v = self._best(res, lambda: spec_request(brief, excerpt, worked_examples=examples), check_spec_draft)
        problems, nov = v.value
        if problems:
            spec = self._call(res, spec_request(brief, excerpt, feedback=self._feedback(problems),
                                                worked_examples=examples), repair=True)
            problems, nov = self._spec_problems(spec, brief)
        res.upstream_later = nov.upstream_later
        if problems:
            raise AttemptRejected("spec", "; ".join(problems[:6]))
        res.task_id = spec.task_id
        self._new_names = list(spec.new_public_names)
        self._export_names = [n.split(".", 1)[1] for n in spec.new_public_names
                              if novelty._EXPORT.match(n.strip())]
        instruction = render_instruction(spec, self.repo, self.adapter, task_type)
        contract_view = {"title": spec.title, "task_type": task_type, "instruction": instruction,
                         "rules": [r.model_dump() for r in spec.rules], "api_sketch": spec.api_sketch}
        (adir / "spec.json").write_text(spec.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
        self._timed(res, "spec", t0)

        # 2-3. required cases, test writer
        res.stage = "tests"
        t0 = time.monotonic()
        cases = required_cases(spec, task_type)
        rule_ids = [r.id for r in spec.rules]
        tests = self._draft_tests(res, contract_view, cases, rule_ids, feedback=None)
        self._timed(res, "tests", t0)

        # 4. implementer
        res.stage = "implement"
        t0 = time.monotonic()
        source = gather_source(self.clone, self.repo.commit, spec.touch_points, self.init_path)
        ref_patch = self._draft_reference(res, contract_view, source, base, feedback=None, tests=tests)
        self._timed(res, "implement", t0)

        # 5. local runs: nop and reference, with repairs
        res.stage = "local"
        tests, ref_patch = self._settle(res, contract_view, cases, rule_ids, source, base, tests, ref_patch, task_type)
        res.auto_exports = self._exports_added.get(ref_patch, [])

        # 6. adversary + weak-test feedback
        res.stage = "adversary"
        t0 = time.monotonic()
        wrong = self._draft_wrong(res, contract_view, ref_patch, base, tests, spec)
        res.wrong_drafted = len(wrong)
        self._timed(res, "adversary", t0)
        caught, survivors, dropped = self._catch(res, wrong, tests, spec)
        res.wrong_dropped += dropped
        if survivors and not res.weak_test_feedback:
            res.stage = "weak-tests"
            fb = ["Plausible implementations that each violate one rule pass ALL of your tests, so the tests are too "
                  "weak for these rules. Add or sharpen tests that pin them exactly (the violating code is not shown):"]
            for w in survivors:
                rule_text = next(r.text for r in spec.rules if r.id == w["breaks_rule"])
                fb.append(f"- {w['breaks_rule']}: {rule_text}")
                res.weak_test_feedback.append(w["breaks_rule"])
            t0 = time.monotonic()
            tests = self._draft_tests(res, contract_view, cases, rule_ids, feedback="\n".join(fb), weak=True)
            self._timed(res, "tests", t0)
            tests, ref_patch = self._settle(res, contract_view, cases, rule_ids, source, base, tests, ref_patch,
                                            task_type)
            res.auto_exports = self._exports_added.get(ref_patch, [])
            caught, survivors, dropped = self._catch(res, wrong, tests, spec)
            res.wrong_dropped += [d for d in dropped if d not in res.wrong_dropped]
        for w in survivors:
            res.wrong_dropped.append(f"{w['id']} ({w['breaks_rule']}): passes every feature test")
        res.wrong_caught = len(caught)
        if len(caught) < 2:
            raise AttemptRejected("adversary", f"only {len(caught)} drafted wrong patch(es) are caught by the tests "
                                               f"(need 2); dropped: {res.wrong_dropped}")

        # 7. contract on disk, schema-checked by the normal loader
        res.stage = "contract"
        guards = bool(self._last_nop_passing)
        cdir = self.contracts_out / spec.task_id
        if cdir.exists():
            raise AttemptRejected("contract", f"{cdir} already exists")
        (cdir / "wrong").mkdir(parents=True)
        (cdir / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
        (cdir / "reference.diff").write_bytes(ref_patch)
        (cdir / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
        for w in caught:
            (cdir / w["path"]).write_bytes(w["patch"])
        prov = f"run {self.drafter.run_id}, attempt {res.attempt_id}, chain {','.join(self.drafter.chain_names)}"
        (cdir / "contract.toml").write_text(contract_toml(spec, self.repo, brief, caught, guards, prov),
                                            encoding="utf-8", newline="\n")
        (cdir / "generation.json").write_text(json.dumps(
            {"run_id": self.drafter.run_id, "attempt_id": res.attempt_id, "brief": brief,
             "new_public_names": spec.new_public_names, "touch_points": spec.touch_points,
             "wrong_patches": [{k: v for k, v in w.items() if k != "patch"} for w in caught],
             "wrong_dropped": res.wrong_dropped, "novelty": {"identifiers": nov.identifiers,
                                                             "upstream_later": nov.upstream_later}},
            indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        res.contract_dir = cdir.as_posix()
        try:
            load_contract(cdir)
        except RepoForgeError as exc:
            raise AttemptRejected("contract", f"generated contract does not load: {exc.message} {exc.details}") from None

        # 8. the normal factory: build, then validate through Harbor
        from repoforge.packaging.builder import build_package
        from repoforge.packaging.validate import validate_package

        res.stage = "build"
        t0 = time.monotonic()
        try:
            built = build_package(cdir, self.tasks_out, self.data_dir, clone=self.clone)
        except RepoForgeError as exc:
            self._timed(res, "build", t0)
            raise AttemptRejected("build", f"{exc.code}: {exc.message} {json.dumps(exc.details, default=str)[:800]}") from None
        self._timed(res, "build", t0)
        res.package_dir = built.package_dir.as_posix()
        if not self.validate:
            res.verdict, res.stage = "BUILT", "build"
            return
        res.stage = "validate"
        t0 = time.monotonic()
        report = validate_package(built.package_dir, self.evidence, self.data_dir)
        self._timed(res, "validate", t0)
        res.validation = {k: report[k] for k in ("verdict", "reasons", "evidence_dir", "validation_id",
                                                  "total_wall_seconds")}
        res.validation["runs"] = [{"label": r["label"], "reward": r["reward"].get("reward"),
                                   "checks": r["checks"], "infrastructure": r["infrastructure"]} for r in report["runs"]]
        res.verdict = report["verdict"]
        res.reasons += report["reasons"]

    # -- stages ------------------------------------------------------------------------------

    @staticmethod
    def _feedback(problems: list[str]) -> str:
        return "Your previous answer was rejected by automatic checks. Fix every problem:\n" + "\n".join(
            f"- {p}" for p in problems)

    _taken: set[str] | None = None

    def _spec_problems(self, spec: SpecDraft, brief: dict[str, Any]) -> tuple[list[str], novelty.NoveltyResult]:
        problems = checks.check_spec(spec, brief, self.existing_ids, self.study)
        nov = novelty.check(spec.new_public_names, self.study, self.clone, self.adapter.upstream_ref) if (
            spec.new_public_names or brief["cell"]["api_surface"] != "changed-behaviour") else novelty.NoveltyResult()
        if brief["cell"]["api_surface"] == "changed-behaviour" and not spec.new_public_names:
            nov.problems = []
        problems += nov.problems
        problems += [f"upstream_later: {u['identifier']!r} appears in upstream history after the pin "
                     f"({u['commits'][0]}); the real project already added or tried this, so choose a different "
                     "feature" for u in nov.upstream_later]
        problems += checks.owner_problems(spec.new_public_names, self.adapter.module,
                                          checks.pin_import_names(self.study))
        if self._taken is None:
            self._taken = _taken_names(self.contract_roots)
        problems += [f"{n!r} is already the new API of an existing task; choose a different feature"
                     for n in spec.new_public_names if n.strip() in self._taken]
        for tp in spec.touch_points:
            path = tp.split("::", 1)[0]
            if "::" not in tp and self._chars(path) > WHOLE_FILE_CHARS:
                problems.append(f"touch point {tp!r} names a whole file of {self._chars(path)} characters; name the "
                                "functions, classes or methods to read or change as 'path::Symbol' or "
                                "'path::Class.method'")
        instr = render_instruction(spec, self.repo, self.adapter, brief["cell"]["task_type"])
        problems += checks.instruction_leaks(instr)
        return problems, nov

    def _suite(self, contract_view: dict[str, Any], cases: list[Any], feedback: str | None) -> DraftRequest:
        return suite_request(contract_view, cases, feedback=feedback, notes=self.adapter.test_writer_notes,
                             public_api=self._public_api, style_examples=self._style)

    def _nop_problems(self, nop: RunOutcome, tests: str) -> list[str]:
        """What a nop run (feature missing) says about a test module, before any reference exists."""
        problems: list[str] = []
        if nop.collection_errors or not nop.tests:
            problems.append("the test module fails to collect or run: " + "; ".join(nop.collection_errors[:3]))
            return problems
        guards = checks.guard_tests(tests)
        bad_guard = sorted(g for g in guards if g in nop.failing())
        if bad_guard:
            problems.append(f"guard tests fail on the unchanged repository: {bad_guard}")
        odd = sorted(n for n, t in nop.failing().items() if t[1] not in NOP_OK and n not in guards)
        if odd:
            problems.append(f"tests that crash instead of failing cleanly on the unchanged repository: {odd[:6]}")
        if not nop.failing():
            problems.append("every test passes on the unchanged repository")
        return problems

    def _draft_tests(self, res: AttemptResult, contract_view: dict[str, Any], cases: list[Any], rule_ids: list[str],
                     feedback: str | None, weak: bool = False) -> str:
        if feedback is None or weak:
            def check_suite(draft: Any) -> Verdict:
                problems, tests = self._test_problems(draft.test_source, cases, rule_ids)
                if problems:
                    return Verdict(False, (1, len(problems)), "; ".join(problems[:3]), (problems, tests))
                nop_problems = self._nop_problems(self._local(res, "nop", b"", tests), tests)
                return Verdict(not nop_problems, (0, len(nop_problems)), "; ".join(nop_problems)[:400] or "ok",
                               ([], tests))

            _, v = self._best(res, lambda: self._suite(contract_view, cases, feedback), check_suite)
            problems, tests = v.value
        else:
            draft = self._call(res, self._suite(contract_view, cases, feedback), repair=True)
            problems, tests = self._test_problems(draft.test_source, cases, rule_ids)
        if problems:
            if res.repairs.get("tests", 0) >= 1:
                raise AttemptRejected("tests", "; ".join(problems[:6]))
            draft = self._call(res, self._suite(contract_view, cases, self._feedback(problems)), repair=True)
            problems, tests = self._test_problems(draft.test_source, cases, rule_ids)
            if problems:
                raise AttemptRejected("tests", "; ".join(problems[:6]))
        return tests

    def _test_problems(self, source: str, cases: list[Any], rule_ids: list[str]) -> tuple[list[str], str]:
        try:
            tests = checks.normalise_tests(source)
        except SyntaxError as exc:
            return [f"the test module does not parse: {exc.msg} at line {exc.lineno}"], source
        return checks.check_tests(tests, cases, rule_ids, self.adapter.module, self.adapter.test_import_roots,
                                  checks.pin_import_names(self.study), self._new_names), tests

    def _draft_reference(self, res: AttemptResult, contract_view: dict[str, Any], source: str, base: Path,
                         feedback: str | None, tests: str | None = None) -> bytes:
        if feedback is None:
            def check_impl(draft: Any) -> Verdict:
                try:
                    patch = self._patch_from_edits(base, draft.edits, exports=self._export_names)
                except EditError as exc:
                    return Verdict(False, (3, 0), f"edits do not apply: {exc}"[:400], (None, str(exc)))
                if tests is None:
                    return Verdict(True, (0, 0), "applies and compiles", (patch, None))
                ref = self._local(res, "reference", patch, tests)
                nop = self._local(res, "nop", b"", tests)
                if not ref.applied:
                    return Verdict(False, (3, 0), f"patch does not apply in the image: {ref.apply_error[:200]}",
                                   (patch, None))
                broken = bool(ref.collection_errors and not nop.collection_errors and nop.tests)
                if broken:
                    return Verdict(False, (2, 0), "the package no longer imports", (patch, None))
                fails = sorted(ref.failing())
                return Verdict(not fails and not ref.collection_errors, (1 if ref.collection_errors else 0, len(fails)),
                               f"fails {len(fails)} of its own tests: {fails[:5]}" if fails else "passes its tests",
                               (patch, None))

            _, v = self._best(res, lambda: implement_request(contract_view, source), check_impl)
            patch, error = v.value
            if patch is not None:
                return patch
            if res.repairs.get("implement", 0) >= 1:
                raise AttemptRejected("implement", f"edits do not apply: {error}")
            return self._draft_reference(res, contract_view, source, base, tests=tests,
                                         feedback=self._feedback([f"the edits could not be applied: {error}"]))
        draft = self._call(res, implement_request(contract_view, source, feedback=feedback), repair=True)
        try:
            return self._patch_from_edits(base, draft.edits, exports=self._export_names)
        except EditError as exc:
            raise AttemptRejected("implement", f"edits do not apply: {exc}") from None

    _baseline_pass: set[str] | None = None

    def _regression_lost(self, res: AttemptResult, ref_patch: bytes) -> dict[str, Any]:
        """Repository tests that pass at the pin but not with the reference (baseline computed once per run)."""
        t0 = time.monotonic()
        if self._baseline_pass is None:
            base = self.checker.regression("baseline", b"")
            if base.collection_errors or not base.tests:
                raise AttemptRejected("local", f"baseline regression run failed: {base.collection_errors[:2]}")
            self._baseline_pass = base.passing()
        run = self.checker.regression(f"{res.attempt_id}-regression", ref_patch)
        res.local_runs.append({**run.summary(), "not_passed": sorted(run.failing())[:30]})
        self._timed(res, "local_runs", t0)
        return {n: run.tests.get(n, ("MISSING", None, "missing from the report")) for n in sorted(self._baseline_pass)
                if run.tests.get(n, ("MISSING",))[0] != "PASSED"}

    _last_nop_passing: set[str] = set()
    _export_names: list[str] = []
    _new_names: list[str] = []
    _public_api: str | None = None
    _style: str | None = None

    def _settle(self, res: AttemptResult, contract_view: dict[str, Any], cases: list[Any], rule_ids: list[str],
                source: str, base: Path, tests: str, ref_patch: bytes, task_type: str) -> tuple[str, bytes]:
        """Run nop and reference locally; repair the implementer, then the test writer, at most once each."""
        while True:
            nop = self._local(res, "nop", b"", tests)
            ref = self._local(res, "reference", ref_patch, tests)
            if not ref.applied:
                raise AttemptRejected("local", f"reference patch does not apply in the image: {ref.apply_error[:400]}")
            if ref.collection_errors and not nop.collection_errors and nop.tests:
                # the module collects without the patch, so the patch broke the import of the package
                err = import_error_excerpt(ref.output_tail)
                if res.repairs.get("implement", 0) == 0:
                    ref_patch = self._draft_reference(res, contract_view, source, base, feedback=self._feedback(
                        [f"with your edits the package no longer imports:\n{err}"]))
                    continue
                raise AttemptRejected("local", f"the reference patch breaks the package import: {err[-600:]}")
            problems_tests: list[str] = []
            if nop.collection_errors or ref.collection_errors or not ref.tests:
                problems_tests.append("the test module fails to collect or run: "
                                      + "; ".join((nop.collection_errors + ref.collection_errors)[:3]))
            guards = checks.guard_tests(tests)
            bad_guard = sorted(g for g in guards if g in nop.failing())
            if bad_guard:
                problems_tests.append(f"guard tests must pass on the unchanged repository but fail there: {bad_guard}"
                                      + "\n" + failure_digest(nop, include_source_lines=True))
            odd = {n: t for n, t in nop.failing().items() if t[1] not in NOP_OK and n not in guards}
            if odd:
                problems_tests.append(
                    "on the unchanged repository (feature missing) these tests fail with an error that is neither an "
                    "assertion nor a missing name/keyword (they should fail cleanly): "
                    + "; ".join(f"{n}: {t[2][:200]}" for n, t in list(odd.items())[:6]))
            if nop.tests and not nop.failing():
                problems_tests.append("every test passes on the unchanged repository: nothing tests the new behaviour")
            ref_fail = ref.failing()
            if not problems_tests and not ref_fail:
                lost = self._regression_lost(res, ref_patch)
                if lost:
                    digest = "\n".join(f"{n}: {t[2][:240]}" for n, t in sorted(lost.items())[:12])
                    if res.repairs.get("implement", 0) == 0:
                        ref_patch = self._draft_reference(res, contract_view, source, base, feedback=self._feedback(
                            [f"your change breaks {len(lost)} existing test(s) of the repository, which must keep "
                             f"passing (keep existing behaviour unchanged):\n{digest}"]))
                        continue
                    raise AttemptRejected("local", f"the reference breaks {len(lost)} existing test(s): "
                                                   + ", ".join(sorted(lost)[:8]))
                self._last_nop_passing = nop.passing()
                return tests, ref_patch
            if ref_fail and not problems_tests and res.repairs.get("implement", 0) == 0:
                fb = self._feedback(["the reference implementation fails these checks of the contract (test names and "
                                     "failure messages; the tests themselves are not shown):\n"
                                     + failure_digest(ref)])
                ref_patch = self._draft_reference(res, contract_view, source, base, feedback=fb)
                continue
            if res.repairs.get("tests", 0) == 0:
                fb_items = problems_tests or [
                    "these tests fail against an implementation written independently from the contract. Re-read the "
                    "contract and fix any test that expects something the contract does not say:\n"
                    + failure_digest(ref, include_source_lines=True)]
                tests = self._draft_tests(res, contract_view, cases, rule_ids, feedback=self._feedback(fb_items))
                continue
            collect_ok = not (nop.collection_errors or ref.collection_errors or not ref.tests)
            disputed = set(ref_fail) | set(bad_guard) | set(odd)
            if collect_ok and disputed and not res.disputed_tests_removed and (nop.failing().keys() - disputed):
                # Both repairs used. Disputed tests: those the independently written reference still fails
                # (over-specification or a reference bug), guards that fail on the unchanged repository, and
                # tests that crash there instead of failing cleanly. Remove them only if every required
                # (rule, kind) pair stays covered; the validator and the wrong patches still decide afterwards.
                pruned = checks.remove_tests(tests, disputed)
                left = checks.check_tests(pruned, cases, rule_ids, self.adapter.module, self.adapter.test_import_roots,
                                          checks.pin_import_names(self.study), self._new_names)
                if not left:
                    res.disputed_tests_removed = sorted(disputed)
                    tests = pruned
                    continue
            reason = "; ".join(problems_tests) if problems_tests else (
                "reference fails its own tests after repairs: " + ", ".join(sorted(ref_fail)[:8]))
            raise AttemptRejected("local", reason[:1500])

    def _changed_source(self, base: Path, ref_patch: bytes, max_chars: int = 40000) -> str:
        """Exact source, after the reference patch, of every symbol the reference changed (for the adversary)."""
        tree = self._tree_after(base, ref_patch)
        chunks = []
        for rel, syms in changed_symbols(tree).items():
            text = tree.read(rel)
            parts = []
            for sym in syms:
                try:
                    parts.append(f"# --- {sym} (complete, after the reference patch) ---\n{symbol_source(text, sym)}")
                except (EditError, StopIteration):
                    continue
            if parts:
                chunks.append(f"### {rel}\n```python\n" + "\n\n".join(parts) + "\n```")
            names = ", ".join(top_symbols(text)[:60])
            chunks.append(f"(symbols in {rel} include: {names})")
        out = "\n\n".join(chunks)
        return out if len(out) <= max_chars else out[: max_chars - 60] + "\n... (source truncated to fit the context)\n"

    def _draft_wrong(self, res: AttemptResult, contract_view: dict[str, Any], ref_patch: bytes, base: Path,
                     tests: str, spec: SpecDraft) -> list[dict[str, Any]]:
        ref_text = ref_patch.decode("utf-8", "replace")
        source = self._changed_source(base, ref_patch)

        def check_wrong(draft: Any) -> Verdict:
            out, errors = self._wrong_patches(draft, ref_patch, base)
            caught, survivors, dropped = self._catch(res, out, tests, spec)
            valid = len(caught) + len(survivors)
            note = f"{valid} valid ({len(caught)} caught, {len(survivors)} pass every test); problems: " + (
                "; ".join(errors + dropped)[:300] or "none")
            return Verdict(valid == len(draft.wrong_patches) and not errors, (-valid, -len(caught), len(errors)), note,
                           (out, errors))

        _, v = self._best(res, lambda: adversary_request(contract_view, ref_text, source=source), check_wrong)
        out, errors = v.value
        if errors and res.repairs.get("adversary", 0) == 0:
            draft = self._call(res, adversary_request(contract_view, ref_text, feedback=self._feedback(errors),
                                                      source=source), repair=True)
            out, errors = self._wrong_patches(draft, ref_patch, base)
        for e in errors:
            res.wrong_dropped.append(e)
        return out

    def _wrong_patches(self, draft: Any, ref_patch: bytes, base: Path) -> tuple[list[dict[str, Any]], list[str]]:
        out, errors, seen = [], [], set()
        for w in draft.wrong_patches:
            try:
                patch = self._patch_from_edits(base, w.edits, on_top=ref_patch)
            except EditError as exc:
                errors.append(f"wrong patch {w.id}: {exc}")
                continue
            if patch == ref_patch or not patch.strip():
                errors.append(f"wrong patch {w.id}: identical to the reference (it changes nothing)")
                continue
            if w.id in seen:
                errors.append(f"wrong patch {w.id}: duplicate id")
                continue
            seen.add(w.id)
            out.append({"id": f"w{len(out) + 1}-{w.id}"[:60].rstrip("-"), "breaks_rule": w.breaks_rule,
                        "breaks": f"{w.breaks_rule}: {w.mistake.strip()}", "patch": patch})
        return out, errors

    def _catch(self, res: AttemptResult, wrong: list[dict[str, Any]], tests: str,
               spec: SpecDraft) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
        """(caught, survivors, dropped) for each wrong patch against the tests. No side effects on ``res``
        beyond the run log."""
        caught, survivors, dropped = [], [], []
        for w in wrong:
            run = self._local(res, f"wrong-{w['id'][:20]}", w["patch"], tests)
            if not run.applied or run.collection_errors:
                dropped.append(f"{w['id']}: does not apply or breaks collection")
                continue
            assertion = sorted(n for n, t in run.failing().items() if t[1] == "ASSERTION")
            if not run.failing():
                survivors.append(w)
                continue
            if not assertion:
                dropped.append(f"{w['id']}: fails only by crashing, not by an assertion")
                continue
            on_rule = sorted(set(assertion) & checks.rule_tests(tests, w["breaks_rule"]))
            expect = (on_rule or assertion)[:6]
            caught.append({**w, "path": f"wrong/{w['id']}.diff", "expect_failing": expect,
                           "expect_failing_on_declared_rule": bool(on_rule)})
        return caught, survivors, dropped
