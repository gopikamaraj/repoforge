"""Variety Stage 3: tasks on the second repository, compiled from the same IR files. No model.

    python scripts/research/var_zod.py image                 # the pinned agent image + the baseline test counts
    python scripts/research/var_zod.py study                 # the public API at the pin + novelty of the new names
    python scripts/research/var_zod.py task <spec.ir.yaml> ... # reference, tests, wrong patches, contract

``task``: the zod bindings compile the spec's rules into a new zod API (a hand-written, human-authored binding); the
reference is accepted only if every interpreter-derived vitest test passes with it (and, in the Harbor matrix, zod's
suite); each spec mutant is compiled through the same bindings and kept as a wrong solution only if a test fails by
assertion. Records: docs/research/variety/evidence/03/. Contracts: contracts/zod/.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from var_gate import IDENT  # noqa: E402

from repoforge.adapters import get_adapter  # noqa: E402
from repoforge.adapters.zod import bindings as B  # noqa: E402
from repoforge.adapters.zod import tests_render as T  # noqa: E402
from repoforge.contracts.models import RepoRef  # noqa: E402
from repoforge.generation.checks import instruction_leaks  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.packaging.variation import _changed_lines  # noqa: E402
from repoforge.runner.junit import parse_junit  # noqa: E402
from repoforge.synth.mutants import equivalent, mutants  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "zod-full"
PIN = "b500a2ee95134f81d74da7911d7378dd2853d042"
TAG = "v4.6.7"
URL = "https://github.com/colinhacks/zod"
IMAGE = "research-var-zod-env:4.6.7"
EV = ROOT / "docs" / "research" / "variety" / "evidence" / "03"
CONTRACTS = ROOT / "contracts" / "zod"
WORK = ROOT / "workspace" / "variety" / "zod"
RULE_KIND = {"conflict": "cross-parameter", "require_together": "cross-parameter", "accumulate": "boundary",
             "validate": "boundary", "format_error": "error-format", "parse": "parsing",
             "resolve_precedence": "source-precedence", "record_state": "state", "transform": "parsing"}
ADAPTER = get_adapter("zod")
REPO = RepoRef(url=URL, tag=TAG, commit=PIN, adapter="zod")
NORMALIZE = ROOT / "src" / "repoforge" / "adapters" / "zod" / "assets" / "normalize_junit.py"
TSAPI = ROOT / "src" / "repoforge" / "adapters" / "zod" / "assets" / "tsapi.cjs"


def save(path: Path, data) -> None:  # noqa: ANN001
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def git(cwd: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(cwd), "-c", "core.autocrlf=false", *args], check=True,
                          capture_output=True).stdout


def pin_text(rel: str) -> str:
    try:
        return git(CLONE, "show", f"{PIN}:{rel}").decode("utf-8")
    except subprocess.CalledProcessError:
        return ""


def docker(*args: str, timeout: int = 1200) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, timeout=timeout)


def run_in_image(name: str, mount: Path, script: str, *, network: str = "none", timeout: int = 1200
                 ) -> subprocess.CompletedProcess:
    return docker("run", "--rm", "--name", f"research-var-{name}", "--network", network, "--user", "root", "-v",
                  f"{mount.resolve()}:/work", IMAGE, "sh", "-c", script, timeout=timeout)


VITEST = "node_modules/.bin/vitest run --maxWorkers=2 --reporter=junit"  # as the verifier's test.sh runs it
FEATURE = f"{VITEST} --config vitest.repoforge-feature.config.mjs"
FEATURE_CONFIG = ROOT / "src" / "repoforge" / "adapters" / "zod" / "assets" / "vitest.feature.config.mjs"


def image(_argv) -> int:  # noqa: ANN001
    ctx = WORK / "image"
    shutil.rmtree(ctx, ignore_errors=True)
    ctx.mkdir(parents=True)
    (ctx / "Dockerfile").write_text(ADAPTER.environment_dockerfile(REPO), encoding="utf-8", newline="\n")
    for rel, data in ADAPTER.build_files(REPO).items():
        if rel.startswith("environment/"):
            (ctx / rel.split("/", 1)[1]).write_bytes(data)
    started = time.monotonic()
    proc = docker("build", "--progress=plain", "-t", IMAGE, str(ctx), timeout=1800)
    (WORK / "image-build.log").write_bytes(proc.stdout + proc.stderr)
    if proc.returncode != 0:
        print((proc.stdout + proc.stderr).decode("utf-8", "replace")[-4000:])
        return 1
    build_s = round(time.monotonic() - started, 1)
    out = WORK / "baseline"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    started = time.monotonic()
    proc = run_in_image("zod-baseline", out,
                        f"cd /app && node --version && pnpm --version && {VITEST} --project zod --project @zod/mini "
                        "--outputFile=/work/junit.xml; echo EXIT $?; git status --porcelain", timeout=1800)
    text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
    junit = out / "junit.xml"
    counts: dict = {}
    files = 0
    if junit.is_file():
        normal = out / "junit-normalized.xml"
        subprocess.run([sys.executable, "-I", str(NORMALIZE), str(junit), str(normal)], check=True)
        parsed = parse_junit(normal.read_bytes())
        for t in parsed.tests:
            counts[t.outcome.value] = counts.get(t.outcome.value, 0) + 1
        files = len({t.identity.rsplit("::", 1)[0] for t in parsed.tests})
    inspect = docker("image", "inspect", IMAGE, "--format", "{{.Id}} {{.Size}}").stdout.decode().split()
    record = {"repo": URL, "tag": TAG, "commit": PIN, "base_image": ADAPTER.base_image, "pnpm": ADAPTER.pnpm_version,
              "image_id": inspect[0] if inspect else None, "image_bytes": int(inspect[1]) if inspect else None,
              "build_seconds": build_s, "baseline_seconds": round(time.monotonic() - started, 1),
              "baseline_command": f"{VITEST} --project zod --project @zod/mini", "baseline_counts": counts,
              "baseline_files": files, "output_tail": text.splitlines()[-12:],
              "not_run": "vitest's typecheck projects and the integration/resolution/treeshake packages"}
    save(EV / "baseline.json", record)
    print(json.dumps(record, indent=1))
    return 0


def study(_argv) -> int:  # noqa: ANN001
    out = WORK / "study"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(TSAPI, out / "tsapi.cjs")
    proc = run_in_image("zod-study", out, "node /work/tsapi.cjs study /app > /work/study.json")
    if proc.returncode != 0:
        print((proc.stdout + proc.stderr).decode("utf-8", "replace")[-3000:])
        return 1
    api = json.loads((out / "study.json").read_text(encoding="utf-8"))
    names = sorted({s.name for s in B.SURFACES.values()})
    head = git(CLONE, "rev-parse", "origin/main").decode().strip()
    novelty = {}
    for name in names:
        at_pin = subprocess.run(["git", "-C", str(CLONE), "grep", "-n", "-w", "-F", name, PIN, "--", "packages/zod/src",
                                 "packages/mini/src"], capture_output=True).stdout.decode("utf-8", "replace")
        later = git(CLONE, "log", "--format=%H %cs %s", "-G", rf"\b{name}\b", f"{PIN}..origin/main", "--",
                    "packages/zod/src", "packages/mini/src").decode("utf-8", "replace")
        members = sorted(k for k, v in api["interfaces"].items() if name in v)
        novelty[name] = {"exported_at_pin": name in api["exports"], "interface_members_at_pin": members,
                         "word_matches_at_pin": at_pin.splitlines()[:10], "later_upstream_commits": later.splitlines(),
                         "novel": name not in api["exports"] and not members and not at_pin and not later}
    record = {"pin": PIN, "upstream_head_checked": head,
              "commits_after_pin": int(git(CLONE, "rev-list", "--count", f"{PIN}..origin/main").decode()),
              "typescript": api["typescript"], "exports": len(api["exports"]),
              "interfaces": {k: len(v) for k, v in api["interfaces"].items()}, "novelty": novelty}
    save(EV / "study-api.json", api)
    save(EV / "study.json", record)
    print(json.dumps({"exports": record["exports"], "interfaces": len(api["interfaces"]),
                      "novel": {k: v["novel"] for k, v in novelty.items()}}, indent=1))
    return 0


def diff(old: dict[str, str], new: dict[str, str]) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "-q")
        for rel, text in old.items():
            if text:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(text, encoding="utf-8", newline="\n")
        git(root, "add", "-A", "-f")
        for rel, text in new.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8", newline="\n")
            if not old.get(rel):
                git(root, "add", "-N", "-f", rel)
        return git(root, "diff", "--no-color", "--abbrev=7").decode("utf-8")


def reference_for(feature) -> tuple[dict[str, str], dict[str, str]]:  # noqa: ANN001
    pristine = {p: pin_text(p) for p in (B.SCHEMAS, B.EXTERNAL)}
    files = B.compile_feature(feature, pristine)
    return {p: pin_text(p) for p in files}, files


def run_patches(name: str, tests: str, patches: dict[str, str | None]) -> dict[str, dict]:
    """The feature tests against the pin with each patch applied in turn (one container)."""
    work = WORK / "runs" / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    (work / "feature.test.ts").write_text(tests, encoding="utf-8", newline="\n")
    shutil.copy(FEATURE_CONFIG, work / "feature.config.mjs")
    script = ["cd /app", "git config --global --add safe.directory /app",
              "mkdir -p packages/zod/src/repoforge-feature",
              "cp /work/feature.test.ts packages/zod/src/repoforge-feature/feature.test.ts",
              "cp /work/feature.config.mjs vitest.repoforge-feature.config.mjs"]
    for key, patch in patches.items():
        if patch is None:
            apply = "true"
        else:
            (work / f"{key}.diff").write_text(patch, encoding="utf-8", newline="\n")
            apply = f"git apply --whitespace=nowarn /work/{key}.diff"
        script.append(f"if {apply}; then {FEATURE} --outputFile=/work/{key}.xml > /work/{key}.log 2>&1; "
                      f"echo {key} $?; else echo {key} PATCH-FAILED; fi")
        script.append("git checkout -q -- packages && git clean -qfd -e repoforge-feature packages/zod/src")
    proc = run_in_image(f"zod-{name[:30]}", work, "\n".join(script), timeout=1800)
    (work / "console.txt").write_bytes(proc.stdout + proc.stderr)
    out = {}
    for key in patches:
        junit = work / f"{key}.xml"
        if not junit.is_file():
            out[key] = {"ran": False, "log": (work / f"{key}.log").read_text(encoding="utf-8", errors="replace")[-2000:]
                        if (work / f"{key}.log").is_file() else proc.stdout.decode("utf-8", "replace")[-1000:]}
            continue
        parsed = parse_junit(junit.read_bytes())
        results = {t.identity.rsplit("::", 1)[-1]: (t.outcome.value, t.failure_class.value if t.failure_class else None,
                                                    t.message[:200]) for t in parsed.tests}
        out[key] = {"ran": True, "tests": len(results),
                    "failing": sorted(k for k, v in results.items() if v[0] != "PASSED"),
                    "classes": sorted({str(v[1]) for v in results.values() if v[0] != "PASSED"}),
                    "first_messages": [v[2] for v in results.values() if v[0] != "PASSED"][:3]}
    return out


def typecheck(name: str, patch: str) -> dict:
    """``tsc --noEmit`` over the zod package's sources with the reference applied (the suite's type tests need it)."""
    work = WORK / "types" / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    (work / "ref.diff").write_text(patch, encoding="utf-8", newline="\n")
    proc = run_in_image(f"zod-tsc-{name[:24]}", work,
                        "cd /app && git config --global --add safe.directory /app && git apply /work/ref.diff && "
                        "cd packages/zod && ../../node_modules/.bin/tsc --noEmit -p tsconfig.test.json", timeout=900)
    return {"exit": proc.returncode, "output": proc.stdout.decode("utf-8", "replace")[-3000:]}


def sites(old: dict[str, str], new: dict[str, str], patch: str) -> dict:
    """Function and changed-line sites of a reference patch, functions found by the TypeScript compiler API."""
    changed = _changed_lines(patch)
    work = WORK / "sites"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    shutil.copy(TSAPI, work / "tsapi.cjs")
    request = {"repo": "/app", "files": {rel: {"old": old.get(rel, ""), "new": new.get(rel, ""),
                                               "old_lines": sorted(removed), "new_lines": sorted(added)}
                                         for rel, (removed, added) in changed.items()}}
    (work / "request.json").write_text(json.dumps(request), encoding="utf-8")
    proc = run_in_image("zod-sites", work, "node /work/tsapi.cjs sites /work/request.json > /work/sites.json")
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout + proc.stderr).decode("utf-8", "replace")[-2000:])
    where = json.loads((work / "sites.json").read_text(encoding="utf-8"))
    functions: set[str] = set()
    lines: set[str] = set()
    added_defs: set[str] = set()
    for rel, (removed, added) in changed.items():
        known = set(IDENT.findall(old.get(rel, "")))
        new_lines = new.get(rel, "").splitlines()
        fresh = {i for n in added for i in IDENT.findall(new_lines[n - 1])} - known
        for sign, side, source, nums in (("-", "old", old.get(rel, ""), removed), ("+", "new", new.get(rel, ""), added)):
            text_lines = source.splitlines()
            for n in sorted(nums):
                fn = where[rel][side][str(n)]
                functions.add(f"{rel}::{fn}")
                text = " ".join(text_lines[n - 1].split())
                if not text or text.startswith(("//", "/*", "*")):
                    continue
                text = IDENT.sub(lambda m: "<new>" if m.group(0) in fresh else m.group(0), text)
                lines.add(f"{rel}::{fn}::{sign}::{text}")
        if not old.get(rel):
            added_defs |= {f"{rel}::{where[rel]['new'][str(n)]}" for n in added
                           if where[rel]["new"][str(n)] != "<module>"}
    return {"functions": sorted(functions), "lines": sorted(lines), "added": sorted(added_defs)}


def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def toml_list(xs) -> str:  # noqa: ANN001
    return "[" + ", ".join(toml_str(x) for x in xs) + "]"


def task(argv: list[str]) -> int:
    failures = 0
    for spec_arg in argv:
        spec = (ROOT / spec_arg).resolve()
        f = load_feature(spec)
        record: dict = {"spec": spec.relative_to(ROOT).as_posix(),
                        "spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest(), "feature": f.id}
        started = time.monotonic()
        try:
            surface = B.SURFACES[f.id]
            old, new = reference_for(f)
            reference = diff(old, new)
            tests = T.render_module(f)
            cases, counts = T.zod_cases(f)
            instruction = T.render_instruction(f)
            leaks = instruction_leaks(instruction)
            record.update(surface=surface.__dict__, cases=counts, tests=len(cases),
                          guards=sum(c.plain for c in cases), instruction_leaks=leaks)
            patches: dict[str, str | None] = {"pin": None, "reference": reference}
            meta = {}
            seen = {reference}
            for m in mutants(f):
                entry = {"id": m.id, "kind": m.kind, "node": m.node, "breaks": m.breaks}
                if equivalent(f, m.feature)["equivalent"]:
                    entry["outcome"] = "equivalent (filtered)"
                else:
                    try:
                        m_old, m_new = reference_for(m.feature)
                        patch = diff(m_old, m_new)
                        if patch in seen:
                            entry["outcome"] = "identical code to the reference or an earlier mutant"
                        else:
                            seen.add(patch)
                            patches[m.id] = patch
                            entry["outcome"] = "compiled"
                    except B.Unsupported as exc:
                        entry["outcome"] = f"no binding: {exc}"
                meta[m.id] = entry
            results = run_patches(f.id, tests, patches)
            record["pin_run"] = results["pin"]
            record["reference_run"] = results["reference"]
            ref = results["reference"]
            if not ref.get("ran") or ref["failing"] or ref["tests"] != len(cases):
                raise RuntimeError(f"the reference does not pass the interpreter-derived tests: {json.dumps(ref)[:3000]}")
            pin_run = results["pin"]
            if not pin_run.get("ran") or any(c not in ("ASSERTION", "MISSING_API") for c in pin_run["classes"]):
                raise RuntimeError(f"at the pin the tests must fail by assertion: {json.dumps(pin_run)[:2000]}")
            kept = []
            for mid, entry in meta.items():
                if entry["outcome"] != "compiled":
                    continue
                r = results[mid]
                entry["run"] = r
                if r.get("ran") and r["failing"] and set(r["classes"]) <= {"ASSERTION"}:
                    entry["outcome"] = "killed"
                    kept.append({**entry, "patch": patches[mid], "failing": r["failing"]})
                else:
                    entry["outcome"] = "survived" if r.get("ran") and not r["failing"] else "rejected (not an assertion)"
            record["mutants"] = list(meta.values())
            chosen: list[dict] = []
            for m in kept:
                if m["kind"] not in {c["kind"] for c in chosen}:
                    chosen.append(m)
            for m in kept:
                if len(chosen) < 4 and m not in chosen:
                    chosen.append(m)
            chosen = chosen[:4]
            if len(chosen) < 2:
                raise RuntimeError(f"fewer than 2 wrong solutions are caught: {[m['id'] for m in kept]}")
            if leaks:
                raise RuntimeError(f"instruction leaks: {leaks}")
            record["typecheck"] = typecheck(f.id, reference)
            if record["typecheck"]["exit"] != 0:
                raise RuntimeError("the reference does not type check: " + record["typecheck"]["output"][-2500:])
            where = sites(old, new, reference)
            record["sites"] = where["functions"]
            write_contract(f, spec, reference, tests, instruction, chosen, where, record)
            record["outcome"] = "contract"
        except Exception as exc:  # noqa: BLE001
            failures += 1
            record["outcome"] = f"error: {type(exc).__name__}: {exc}"[:4000].replace(str(ROOT), "<ROOT>")
        record["seconds"] = round(time.monotonic() - started, 1)
        save(EV / "tasks" / f"{f.id}.json", record)
        print(f.id, record["outcome"][:3000], record["seconds"], "s",
              {m["id"]: m["outcome"] for m in record.get("mutants", [])}, flush=True)
    return 1 if failures else 0


def write_contract(f, spec: Path, reference: str, tests: str, instruction: str, chosen: list[dict], where: dict,  # noqa: ANN001
                   record: dict) -> None:
    surface = B.SURFACES[f.id]
    cdir = CONTRACTS / f.id
    if cdir.exists():
        shutil.rmtree(cdir)
    (cdir / "wrong").mkdir(parents=True)
    spec_bytes = spec.read_bytes()  # the shared file, byte for byte
    for rel, data in {"instruction.md": instruction.encode(), "reference.diff": reference.encode(),
                      "feature.test.ts": tests.encode(), "spec.ir.yaml": spec_bytes}.items():
        (cdir / rel).write_bytes(data)
    kinds = sorted({RULE_KIND[o.op] for o in f.ops if o.op in RULE_KIND
                    and not (surface.param and getattr(o, "param", None) not in (None, surface.param))
                    and o.op != "resolve_precedence"})
    title = f"Add {T.api_signature(f, surface).split('(')[0]} to zod"
    description = (f"New zod API {T.api_signature(f, surface)}, compiled from the feature specification "
                   f"'{f.id}'.")
    lines = [
        "# Generated by scripts/research/var_zod.py from spec.ir.yaml (the zod bindings). Do not edit: change the",
        "# spec or the generators and re-run.",
        'schema_version = "repoforge-contract/1"', 'instruction = "instruction.md"',
        'reference_patch = "reference.diff"', 'feature_tests = "feature.test.ts"', "",
        "[repo]", f"url = {toml_str(URL)}", f"tag = {toml_str(TAG)}", f"commit = {toml_str(PIN)}",
        'adapter = "zod"', "",
        "[task]", f"id = {toml_str(f.id)}", f"title = {toml_str(title)}", f"type = {toml_str(f.kind)}",
        f"description = {toml_str(description)}", 'difficulty = "medium"', "expert_time_estimate_min = 30",
        "junior_time_estimate_min = 120", 'keywords = ["zod", "typescript", "validation", "feature", "ir-generated"]']
    if record["guards"]:
        lines.append('guard_note = "Guard tests parse the same inputs with a schema that does not use the new API and '
                     'check that zod behaves exactly as before."')
    lines += ["", "[task.variation]", f'area = "{"types" if surface.host == "factory" else "core-parsing"}"',
              f"rule_kinds = {toml_list(kinds)}",
              f'api_surface = "{"new-function" if surface.host == "factory" else "new-parameter"}"', "",
              "[task.public_prior_attempt]", "# Novelty checked: evidence/03/study.json.", 'kind = "none"',
              "urls = []", ""]
    for m in chosen:
        path = f"wrong/{m['id']}.diff"
        (cdir / path).write_text(m["patch"], encoding="utf-8", newline="\n")
        named = [t for t in m["failing"] if not t.startswith(("differential", "boundary"))] or m["failing"]
        lines += ["[[wrong_patches]]", f"id = {toml_str(m['id'])}", f"path = {toml_str(path)}",
                  f"breaks = {toml_str('Spec mutant (' + m['kind'] + ', node ' + m['node'] + '): ' + m['breaks'])}",
                  f"expect_failing = {toml_list(named[:3])}", ""]
    lines += ["[resources]", "cpus = 2", "memory_mb = 4096", "agent_timeout_sec = 1800",
              "verifier_timeout_sec = 900", "build_timeout_sec = 1200", "",
              "[extensions.repoforge_ir]", 'path = "spec.ir.yaml"',
              f"sha256 = {toml_str(hashlib.sha256(spec_bytes).hexdigest())}",
              f"spec_provenance = {toml_str(f.provenance)}", 'reference_provenance = "deterministic"',
              'binding_provenance = "human-authored"', 'tests_provenance = "deterministic"',
              'instruction_provenance = "deterministic"', 'wrong_patches_provenance = ["deterministic"]',
              "determinism_ratio = 1.0", f"shared_spec = {toml_str(spec.relative_to(ROOT).as_posix())}", "",
              "[extensions.repoforge_sites]",
              '# functions found with the TypeScript compiler API in the pinned image (assets/tsapi.cjs)',
              f"functions = {toml_list(where['functions'])}", f"added = {toml_list(where['added'])}",
              f"lines = {toml_list(where['lines'])}", ""]
    (cdir / "contract.toml").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    record["contract"] = cdir.relative_to(ROOT).as_posix()
    record["wrong_patches"] = [m["id"] for m in chosen]


def main() -> int:
    commands = {"image": image, "study": study, "task": task}
    return commands[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    raise SystemExit(main())
