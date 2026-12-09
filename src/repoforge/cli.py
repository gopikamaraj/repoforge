"""RepoForge command-line interface (Typer).

Only commands backed by working functionality are registered (M0: repo snapshot, repo inspect; M1: verify baseline/run/task/replay/show).
"""

from __future__ import annotations

import functools
import json
import shlex
import sys
from pathlib import Path
from typing import Annotated, Any

import typer

from repoforge.config import DATA_DIR_ENV, configure_logging, resolve_data_dir
from repoforge.core.exceptions import EXIT_INTEGRITY, EXIT_NOT_FOUND, RepoForgeError
from repoforge.repository.models import RepositorySnapshot
from repoforge.evidence.store import EvidenceStore
from repoforge.repository.service import SnapshotService
from repoforge.repository.tree_hash import DEFAULT_POLICY, load_policy
from repoforge.verification.engine import VerificationEngine
from repoforge.verification.models import VerificationProfile, VerificationRequest, VerificationResult

app = typer.Typer(no_args_is_help=True, add_completion=False, help="RepoForge: evidence-driven coding-task factory.")
repo_app = typer.Typer(no_args_is_help=True, help="Repository snapshots.")
app.add_typer(repo_app, name="repo")
verify_app = typer.Typer(no_args_is_help=True, help="Verification engine (sandboxed test execution, gates, verdicts, replay).")
app.add_typer(verify_app, name="verify")


def _service(ctx: typer.Context) -> SnapshotService:
    return SnapshotService(ctx.obj["data_dir"])


def _fail(exc: RepoForgeError, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(exc.to_dict(), indent=2, default=str), err=True)
    else:
        typer.echo(f"error [{exc.code}]: {exc.message}", err=True)
        for key, value in exc.details.items():
            if isinstance(value, list):
                typer.echo(f"  {key}:", err=True)
                for item in value:
                    typer.echo(f"    - {item}", err=True)
            elif value is not None:
                typer.echo(f"  {key}: {value}", err=True)
    raise typer.Exit(code=exc.exit_code)


def _summary_lines(s: RepositorySnapshot) -> list[str]:
    env = s.environment
    pythons = ", ".join(f"{v.value} ({v.source})" for v in env.python_version_sources) or "not declared"
    image = env.docker_image
    image_line = (
        f"{image.reference} -> {image.digest} [{image.digest_kind}]" if image.digest else image.resolution.value
    )
    return [
        f"  snapshot_id       {s.snapshot_id}",
        f"  repository_id     {s.repository_id} (basis: {s.repository_id_basis})",
        f"  repository_url    {s.repository_url or '-'}",
        f"  git_commit        {s.git_commit}",
        f"  git_tree          {s.git_tree}",
        f"  git_branch        {s.git_branch or '- (detached or not HEAD)'}",
        f"  shallow           {s.is_shallow}",
        f"  source_tree_hash  {s.hash_algorithm}:{s.source_tree_hash}",
        f"  hash_policy       {s.hash_policy.version} ({s.hash_policy.sha256[:16]}...)",
        f"  files             {s.included_file_count} included, {s.excluded_file_count} excluded, "
        f"{s.symlink_count} symlinks, {s.total_included_bytes} bytes",
        f"  language          {s.language}",
        f"  framework         {s.framework or '-'}",
        f"  python (declared) {pythons}",
        f"  dependencies      {env.dependency_reproducibility.value}: {env.dependency_reproducibility_reason}",
        f"  manifests         {', '.join(m.path for m in env.dependency_manifests) or '-'}",
        f"  lock_hash         {s.dependency_lock_hash or '-'}",
        f"  environment_image {image_line}",
        f"  build_command     {s.build_command or '- (not set)'}",
        f"  test_command      {s.test_command or '- (not set)'}",
        f"  created_at        {s.created_at.isoformat()}",
    ]


@app.callback()
def main_callback(
    ctx: typer.Context,
    data_dir: Annotated[
        Path | None, typer.Option("--data-dir", envvar=DATA_DIR_ENV, help="Where snapshots are stored.")
    ] = None,
    log_level: Annotated[str, typer.Option("--log-level", help="DEBUG, INFO, WARNING, ERROR.")] = "WARNING",
) -> None:
    configure_logging(log_level)
    ctx.obj = {"data_dir": resolve_data_dir(data_dir)}


@repo_app.command("snapshot")
def snapshot_cmd(
    ctx: typer.Context,
    path: Annotated[Path, typer.Option("--path", help="Path to a Git working tree.")],
    commit: Annotated[str, typer.Option("--commit", help="Revision to pin (default HEAD).")] = "HEAD",
    image: Annotated[
        str | None, typer.Option("--image", help="Docker image to pin; resolved to an immutable digest.")
    ] = None,
    build_command: Annotated[str | None, typer.Option("--build-command")] = None,
    test_command: Annotated[str | None, typer.Option("--test-command")] = None,
    hash_policy: Annotated[
        Path | None, typer.Option("--hash-policy", help="JSON hash policy (default: repoforge-tree-v1).")
    ] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Print the snapshot as JSON.")] = False,
) -> None:
    """Pin a commit and record its deterministic source-tree hash and environment."""
    try:
        policy = load_policy(hash_policy) if hash_policy else DEFAULT_POLICY
        outcome = _service(ctx).create(
            path, revision=commit, image=image,
            build_command=build_command, test_command=test_command, policy=policy,
        )
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    if as_json:
        payload: dict[str, Any] = {
            "reused": outcome.reused,
            "path": str(outcome.path),
            "warnings": list(outcome.warnings),
            "snapshot": outcome.snapshot.model_dump(mode="json"),
        }
        typer.echo(json.dumps(payload, indent=2))
        return
    verb = "Snapshot already existed (identical identity); reused" if outcome.reused else "Snapshot created"
    typer.echo(f"{verb}: {outcome.snapshot.snapshot_id}")
    for line in _summary_lines(outcome.snapshot):
        typer.echo(line)
    typer.echo(f"  stored_at         {outcome.path}")
    for warning in outcome.warnings:
        typer.echo(f"  warning: {warning}")


@repo_app.command("inspect")
def inspect_cmd(
    ctx: typer.Context,
    snapshot_id: Annotated[str, typer.Argument(help="Snapshot id, e.g. snap_0123456789abcdef0123.")],
    files: Annotated[bool, typer.Option("--files", help="List included, excluded and symlink entries.")] = False,
    verify_source: Annotated[
        Path | None, typer.Option("--verify-source", help="Recompute the tree hash from this clone and compare.")
    ] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Show a snapshot and verify its stored evidence. Exit code 4 on any integrity failure."""
    service = _service(ctx)
    try:
        snapshot, report = service.inspect(snapshot_id)
        source_result: dict[str, Any] | None = None
        if verify_source is not None:
            checks = service.verify_against_source(snapshot_id, verify_source)
            source_result = {
                "path": str(verify_source.resolve()),
                "match": all(ok for ok, _ in checks.values()),
                "checks": {name: {"ok": ok, "detail": detail} for name, (ok, detail) in checks.items()},
            }
            for name, (ok, detail) in checks.items():
                report.add(f"source:{name}", ok, detail)
        index = service.store.load_index(snapshot_id) if files else None
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return

    if as_json:
        payload: dict[str, Any] = {
            "snapshot": snapshot.model_dump(mode="json"),
            "integrity": report.as_dict(),
        }
        if source_result is not None:
            payload["source_verification"] = source_result
        if index is not None:
            payload["files"] = index.model_dump(mode="json")
        typer.echo(json.dumps(payload, indent=2))
    else:
        typer.echo(f"Snapshot {snapshot.snapshot_id}")
        for line in _summary_lines(snapshot):
            typer.echo(line)
        typer.echo(f"  integrity         {report.status.value}")
        for name, ok, detail in report.checks:
            typer.echo(f"    [{'ok' if ok else 'FAIL'}] {name}{(': ' + detail) if detail else ''}")
        if index is not None:
            typer.echo("  included:")
            for e in index.included:
                typer.echo(f"    {e.mode} {e.size:>9} {e.sha256[:16]}  {e.path}")
            typer.echo("  excluded:")
            for x in index.excluded:
                typer.echo(f"    {x.mode} {x.size:>9} [{x.rule_id}]  {x.path}")
            typer.echo("  symlinks:")
            for link in index.symlinks:
                typer.echo(f"    {link.path} -> {link.target} (resolves to '{link.resolved}')")
            for warning in index.warnings:
                typer.echo(f"  warning: {warning}")
    if report.status.value != "OK":
        raise typer.Exit(code=EXIT_INTEGRITY)


# --- verify (M1) ------------------------------------------------------------

def _engine(ctx: typer.Context) -> VerificationEngine:
    return VerificationEngine(ctx.obj["data_dir"])


def _profile(image: str, timeout: int, repeats: int, build: str | None, seed: int, memory: int) -> VerificationProfile:
    return VerificationProfile(
        image=image, timeout_seconds=timeout, repeats=repeats, seed=seed, memory_mb=memory,
        build_command=tuple(shlex.split(build)) if build else None,
    )


def _print_result(result: VerificationResult, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(result.model_dump(mode="json"), indent=2))
        return
    typer.echo(f"{result.run_id}  {result.kind}  verdict: {result.verdict.value}")
    typer.echo(f"  reason     {result.verdict_reason}")
    typer.echo(f"  snapshot   {result.snapshot_id}  commit {result.git_commit[:12]}  tree {result.source_tree_hash[:16]}")
    typer.echo(f"  image      {result.image}  {result.image_id}")
    typer.echo(f"  patch      {result.patch_sha256 or '-'}   bundle {result.bundle_sha256 or '-'}")
    for g in result.gates:
        flag = "*" if g.mandatory else " "
        typer.echo(f"  {g.gate.value}{flag} {g.status.value:<10} {g.name}: {g.reason}")
        for r in g.regressions:
            typer.echo(f"       {r.regression_class.value if r.regression_class else ''} {r.identity} {r.message}")
    typer.echo("  (* = mandatory gate)")


def _exit_for(result: VerificationResult) -> None:
    # 0 only for PASS; 1 FAIL; 3 UNVERIFIED/FLAKY; 6 BLOCKED (infrastructure or integrity).
    code = {"PASS": 0, "FAIL": 1, "UNVERIFIED": 3, "FLAKY": 3, "BLOCKED": 6}[result.verdict.value]
    if code:
        raise typer.Exit(code=code)


_SNAP = Annotated[str, typer.Option("--snapshot", help="Snapshot id to verify.")]
_REPO = Annotated[Path, typer.Option("--repo", help="Git repository holding the snapshot's commit.")]
_IMAGE = Annotated[str, typer.Option("--image", help="Local Docker image to run in; its immutable ID is recorded.")]
_TIMEOUT = Annotated[int, typer.Option("--timeout", help="Seconds per sandboxed command.")]
_REPEATS = Annotated[int, typer.Option("--repeats", help="Runs per gate; differing outcomes give FLAKY.")]
_BUILD = Annotated[str | None, typer.Option("--build-command", help="Build command run inside the sandbox.")]
_SEED = Annotated[int, typer.Option("--seed")]
_MEM = Annotated[int, typer.Option("--memory-mb")]
_JSON = Annotated[bool, typer.Option("--json")]


@verify_app.command("baseline")
def verify_baseline_cmd(
    ctx: typer.Context, snapshot: _SNAP, repo: _REPO, image: _IMAGE, timeout: _TIMEOUT = 120, repeats: _REPEATS = 2,
    build_command: _BUILD = None, seed: _SEED = 0, memory_mb: _MEM = 512, as_json: _JSON = False,
) -> None:
    """Run the repository's own tests on the pinned commit and record every test identity and outcome."""
    try:
        req = VerificationRequest(snapshot_id=snapshot, repo_path=str(repo), profile=_profile(image, timeout, repeats, build_command, seed, memory_mb))
        result = _engine(ctx).verify_baseline(req)
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    _print_result(result, as_json)
    _exit_for(result)


@verify_app.command("run")
def verify_run_cmd(
    ctx: typer.Context, snapshot: _SNAP, repo: _REPO, image: _IMAGE,
    tests: Annotated[Path | None, typer.Option("--tests", help="Directory of protected feature tests (mounted read-only).")] = None,
    patch: Annotated[Path | None, typer.Option("--patch", help="Unified diff to apply to the pinned commit.")] = None,
    timeout: _TIMEOUT = 120, repeats: _REPEATS = 2, build_command: _BUILD = None, seed: _SEED = 0, memory_mb: _MEM = 512,
    as_json: _JSON = False,
) -> None:
    """Apply a patch to the pinned commit and run build, feature and regression gates. Exit 0 only for PASS."""
    try:
        req = VerificationRequest(
            snapshot_id=snapshot, repo_path=str(repo), bundle_path=str(tests) if tests else None,
            patch_path=str(patch) if patch else None, profile=_profile(image, timeout, repeats, build_command, seed, memory_mb),
        )
        result = _engine(ctx).verify(req)
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    _print_result(result, as_json)
    _exit_for(result)


@verify_app.command("task")
def verify_task_cmd(
    ctx: typer.Context, snapshot: _SNAP, repo: _REPO, image: _IMAGE,
    tests: Annotated[Path, typer.Option("--tests", help="Directory of protected feature tests.")],
    reference: Annotated[Path, typer.Option("--reference", help="Reference patch that must PASS.")],
    incorrect: Annotated[list[Path] | None, typer.Option("--incorrect", help="Plausible wrong patch that must be rejected (repeatable).")] = None,
    timeout: _TIMEOUT = 120, repeats: _REPEATS = 2, build_command: _BUILD = None, seed: _SEED = 0, memory_mb: _MEM = 512,
    as_json: _JSON = False,
) -> None:
    """Validate a task: tests fail at start, the reference passes and replays, incorrect patches are rejected."""
    try:
        req = VerificationRequest(snapshot_id=snapshot, repo_path=str(repo), bundle_path=str(tests),
                                  profile=_profile(image, timeout, repeats, build_command, seed, memory_mb))
        out = _engine(ctx).verify_task(req, reference, list(incorrect or []))
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    if as_json:
        typer.echo(json.dumps(out.model_dump(mode="json"), indent=2))
    else:
        typer.echo(f"task {'ACCEPTED' if out.accepted else 'REJECTED'}")
        for name, verdict in out.verdicts.items():
            typer.echo(f"  {name:<14} {verdict}")
        typer.echo(f"  start runs     {out.start_run_id}  failure classes: {[c.value for c in out.start_failure_classes]}")
        typer.echo(f"  reference      {out.reference_run_id}  replay: {out.reference_replay}")
        for r in out.reasons:
            typer.echo(f"  reason: {r}")
    if not out.accepted:
        raise typer.Exit(code=1)


@verify_app.command("replay")
def verify_replay_cmd(ctx: typer.Context, run_id: Annotated[str, typer.Argument()], as_json: _JSON = False) -> None:
    """Re-run a stored verification and compare verdict, gate statuses and per-test outcomes (not logs or timings)."""
    try:
        out = _engine(ctx).replay(run_id)
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    if as_json:
        typer.echo(json.dumps(out.model_dump(mode="json"), indent=2))
    else:
        typer.echo(f"{out.outcome}  original {out.original_run_id}  replay {out.replay_run_id or '-'}")
        for r in out.reasons:
            typer.echo(f"  {r}")
    if out.outcome != "REPRODUCED":
        raise typer.Exit(code=1 if out.outcome == "MISMATCH" else 3)


@verify_app.command("show")
def verify_show_cmd(
    ctx: typer.Context, run_id: Annotated[str, typer.Argument()],
    check: Annotated[bool, typer.Option("--check", help="Recompute every evidence hash. Exit 4 on any failure.")] = True,
    as_json: _JSON = False,
) -> None:
    """Show a stored verification run and verify its evidence hashes."""
    store = EvidenceStore(ctx.obj["data_dir"])
    try:
        result = store.load(run_id)
        checks = store.verify(run_id) if check else []
    except RepoForgeError as exc:
        _fail(exc, as_json)
        return
    if as_json:
        typer.echo(json.dumps({"result": result.model_dump(mode="json"),
                               "evidence": [{"check": n, "ok": ok, "detail": d} for n, ok, d in checks]}, indent=2))
    else:
        _print_result(result, False)
        bad = [c for c in checks if not c[1]]
        typer.echo(f"  evidence   {len(checks)} checks, {len(bad)} failed" if check else "  evidence   not checked")
        for n, _, d in bad:
            typer.echo(f"    [FAIL] {n}: {d}")
    if any(not ok for _, ok, _ in checks):
        raise typer.Exit(code=EXIT_INTEGRITY)


# --- Step 2: the factory (contracts -> Harbor packages -> validation) ------------------------

task_app = typer.Typer(no_args_is_help=True, help="Build and validate Harbor task packages from feature contracts.")
app.add_typer(task_app, name="task")
factory_app = typer.Typer(no_args_is_help=True, help="Run the whole factory over a directory of contracts.")
app.add_typer(factory_app, name="factory")


def _fail_any(exc: RepoForgeError, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(exc.to_dict(), indent=2, default=str))
    else:
        typer.echo(f"error [{exc.code}]: {exc.message}", err=True)
        for k, v in exc.details.items():
            typer.echo(f"  {k}: {v}", err=True)
    raise typer.Exit(code=exc.exit_code)


@task_app.command("build")
def task_build_cmd(
    ctx: typer.Context,
    contract: Annotated[Path, typer.Argument(help="Contract directory (holds contract.toml).")],
    out: Annotated[Path, typer.Option("--out", help="Directory that receives the package.")] = Path("tasks"),
    clone: Annotated[Path | None, typer.Option("--clone", help="Local clone to snapshot at the pin (M0).")] = None,
    as_json: _JSON = False,
) -> None:
    """Render the package from the contract, calibrate it in Docker, write the id lists and build record."""
    from repoforge.packaging.builder import build_package
    try:
        result = build_package(contract, out, ctx.obj["data_dir"], clone=clone)
    except RepoForgeError as exc:
        _fail_any(exc, as_json)
        return
    cal = result.record["calibration"]
    if as_json:
        typer.echo(json.dumps({"package": result.package_dir.as_posix(), **result.record}, indent=2, default=str))
        return
    typer.echo(f"Built {result.package_dir.as_posix()}  (build {result.record['build_id']})")
    typer.echo(f"  contract   {result.record['contract_sha256']}")
    typer.echo(f"  snapshot   {result.record['snapshot_id'] or '-'}")
    typer.echo(f"  baseline   {cal['baseline_regression']['passed']} regression tests passing, 0 failing; "
               f"{len(cal['baseline_feature_passing'])} feature tests pass without the change")
    typer.echo(f"  reference  {cal['reference_feature_passed']} feature tests passing")


@task_app.command("validate")
def task_validate_cmd(
    ctx: typer.Context,
    package: Annotated[Path, typer.Argument(help="Package directory built by `repoforge task build`.")],
    evidence: Annotated[Path, typer.Option("--evidence-dir", help="Where validation evidence is written.")] = Path(
        "repoforge-data/validations"),
    as_json: _JSON = False,
) -> None:
    """Run oracle, nop, every wrong patch and an oracle repeat through `harbor run`. Exit 0 only if ACCEPTED."""
    from repoforge.packaging.validate import validate_package
    try:
        report = validate_package(package, evidence, ctx.obj["data_dir"])
    except RepoForgeError as exc:
        _fail_any(exc, as_json)
        return
    if as_json:
        typer.echo(json.dumps(report, indent=2, default=str))
    else:
        from repoforge.packaging.validate import summary_markdown
        typer.echo(summary_markdown(report))
        typer.echo(f"evidence: {report['evidence_dir']}")
    raise typer.Exit(code={"ACCEPTED": 0, "REJECTED": 1}.get(report["verdict"], 3))


@factory_app.command("run")
def factory_run_cmd(
    ctx: typer.Context,
    contracts: Annotated[Path | None, typer.Option("--contracts",
                                                   help="Directory whose sub-directories are contracts.")] = None,
    out: Annotated[Path, typer.Option("--out")] = Path("tasks"),
    evidence: Annotated[Path, typer.Option("--evidence-dir")] = Path("repoforge-data/validations"),
    report_path: Annotated[Path, typer.Option("--report", help="Markdown report to write.")] = Path(
        "repoforge-data/factory-report.md"),
    clone: Annotated[Path | None, typer.Option("--clone", help="Local clone to snapshot at the pin (M0).")] = None,
    repo: Annotated[str | None, typer.Option("--repo", help="Run the whole factory from this repository's pin.")] = None,
    ideas: Annotated[int, typer.Option("--ideas", help="With --repo: ideas to propose.")] = 30,
    replay: Annotated[str | None, typer.Option("--replay", help="Rebuild this run from its logs, no model.")] = None,
    run_id: Annotated[str, typer.Option("--run-id")] = "run",
    no_model: Annotated[bool, typer.Option("--no-model",
                                           help="With --repo: code makes every choice; no model call.")] = False,
    chooser: Annotated[str | None, typer.Option("--chooser", help="With --repo: auto (local model, then a cloud key, "
                                                "then code), model, heuristic or cloud.")] = None,
    allow_cloud: Annotated[bool, typer.Option("--allow-cloud", help="With --chooser: permit a keyed cloud "
                                              "model.")] = False,
    validate: Annotated[str, typer.Option("--validate", help="With --repo: full (default; Harbor's whole matrix) or "
                                          "quick (local pytest, then one official nop and oracle run; marked quick "
                                          "in the report).")] = "full",
    provider: Annotated[str | None, typer.Option("--provider", help="With --chooser cloud (or auto): anthropic or "
                                                 "gemini. Default: the first with a key (ANTHROPIC_API_KEY, "
                                                 "GEMINI_API_KEY).")] = None,
    source: Annotated[str, typer.Option("--source", help="intent, enumerator or freeform.")] = "intent",
    build_k: Annotated[int, typer.Option("--build", help="Intents the portfolio may choose.")] = 8,
    through: Annotated[str, typer.Option("--through", help="build or portfolio.")] = "build",
    minutes: Annotated[float | None, typer.Option("--minutes", help="Start no new step after this many.")] = None,
    gap: Annotated[str | None, typer.Option("--gap", help="With --repo and a chooser: offer only this gap "
                                            "(a capability id), when the repo model has it open.")] = None,
) -> None:
    """Build and validate every contract under --contracts; or, with --repo, run the factory from a repository pin."""
    if repo or replay:
        import json as _json

        from repoforge.intent import factory as F
        from repoforge.intent import setb

        if no_model and (allow_cloud or provider or chooser not in (None, "heuristic")):
            raise typer.BadParameter("--no-model is the heuristic chooser alone")
        # v1.9: an existing factory run continues with its saved settings, with or without the chooser flags (block 2
        # of the page builds a page-made spec with `factory run --repo <repo> --run-id ui-...`)
        gated = ((replay and (setb.run_dir(replay) / "run.json").exists())
                 or (not replay and (chooser or no_model or (run_id and (setb.run_dir(run_id) / "run.json").exists()))))
        if gated:
            if source != "intent":
                raise typer.BadParameter("--chooser and --no-model take no --source")
            if replay:
                repo = _json.loads((setb.run_dir(replay) / "run.json").read_text(encoding="utf-8"))["repo"]
            rid = replay or run_id
            if no_model:
                import os

                os.environ.pop("REPOFORGE_ENV_FILE", None)
            try:
                done = setb.run(repo, ideas, rid, chooser="heuristic" if no_model else chooser or "heuristic",
                                allow_cloud=allow_cloud, replay=bool(replay),
                                through="verify" if through == "portfolio" else through, minutes=minutes,
                                provider=provider, validate=validate, gap=gap)
            except RepoForgeError as exc:
                _fail_any(exc, False)
            typer.echo(_json.dumps(done, indent=1))
            if replay and done["complete"]:
                checked = setb.compare(rid)
                typer.echo(_json.dumps({"replay": checked}, indent=1))
                raise typer.Exit(code=0 if checked["identical"] else 1)
            return

        if replay and not repo:
            repo = _json.loads((F.run_dir(replay) / "run.json").read_text(encoding="utf-8"))["repo"]
        rid = replay or run_id
        try:
            summary = F.run(repo, ideas, rid, replay=bool(replay), source=source, build_k=build_k, through=through,
                            minutes=minutes)  # v1.9: no_model is always false here, and F.run takes no such argument
        except RepoForgeError as exc:
            _fail_any(exc, False)
        typer.echo(_json.dumps(summary, indent=1))
        if replay and summary["complete"]:
            checked = F.compare(summary["repo"], rid)
            typer.echo(_json.dumps({"replay": checked}, indent=1))
            raise typer.Exit(code=0 if checked["identical"] else 1)
        return
    if contracts is None:
        raise typer.BadParameter("give --contracts <dir>, or --repo <name> / --replay <run-id>")
    from repoforge.packaging.factory import run_factory
    rows = run_factory(contracts, out, evidence, ctx.obj["data_dir"], report_path, clone=clone)
    typer.echo(report_path.read_text(encoding="utf-8"))
    raise typer.Exit(code=0 if rows and all(r["verdict"] == "ACCEPTED" for r in rows) else 1)


variation_app = typer.Typer(no_args_is_help=True, help="Measure variation across contracts.")
app.add_typer(variation_app, name="variation")


@variation_app.command("report")
def variation_report_cmd(
    contracts: Annotated[Path, typer.Option("--contracts", help="Directory whose sub-directories are contracts.")],
    clone: Annotated[Path, typer.Option("--clone", help="Local clone of the repository (holds the pinned commit).")],
    out: Annotated[Path, typer.Option("--out", help="Markdown report to write.")] = Path(
        "repoforge-data/variation.md"),
) -> None:
    """Measure touched files/functions, test API and pairwise overlap for every contract."""
    from repoforge.packaging.variation import variation_report
    try:
        variation_report(contracts, clone, out)
    except RepoForgeError as exc:
        _fail_any(exc, False)
    typer.echo(out.read_text(encoding="utf-8"))


# --- Step 3: drafting configuration ---------------------------------------------------------

@variation_app.command("cards")
def variation_cards_cmd(
    sets: Annotated[list[Path] | None, typer.Option("--set", help="Task set file(s); default: tasks/set.json and, "
                    "if present, tasks/variety/set.json.")] = None,
    clones: Annotated[list[str] | None, typer.Option("--clone", help="adapter=path of a local clone holding the "
                      "pinned commit (repeatable); default: <adapter>=workspace/<adapter>-full.")] = None,
    out: Annotated[Path, typer.Option("--out", help="Markdown report to write.")] = Path(
        "docs/variation/VARIATION_CARDS.md"),
    json_out: Annotated[Path | None, typer.Option("--json-out", help="Also write the cards as JSON.")] = Path(
        "docs/variation/cards.json"),
) -> None:
    """One behaviour-level variation card per task, the family x type x repository grid and the IR-structure
    distance (descriptive; the strict code-site gate stays binding)."""
    from repoforge.adapters import ADAPTERS
    from repoforge.packaging.cards import distance_summary, write_cards
    root = Path.cwd()
    paths = sets or [p for p in (Path("tasks/set.json"), Path("tasks/variety/set.json")) if p.is_file()]
    given = dict(c.split("=", 1) for c in clones or [])
    where = {name: Path(given.get(name, f"workspace/{name}-full")) for name in ADAPTERS}
    try:
        cards = write_cards(paths, root, where, out, json_out)
    except RepoForgeError as exc:
        _fail_any(exc, False)
        return
    typer.echo(f"{len(cards)} cards -> {out.as_posix()}")
    typer.echo(json.dumps(distance_summary(cards), indent=1))


config_app = typer.Typer(no_args_is_help=True, help="Drafting configuration (.env, backends, models).")
app.add_typer(config_app, name="config")

_DRAFTER = Annotated[str | None, typer.Option(
    "--drafter", help="Backends in fallback order, e.g. 'ollama,gemini'. Overrides REPOFORGE_DRAFTER.")]
_MODEL_OLLAMA = Annotated[str | None, typer.Option("--model-ollama", help="Overrides REPOFORGE_OLLAMA_MODEL.")]
_MODEL_GEMINI = Annotated[str | None, typer.Option("--model-gemini", help="Overrides REPOFORGE_GEMINI_MODEL.")]
_MODEL_ANTHROPIC = Annotated[str | None, typer.Option(
    "--model-anthropic", help="Overrides REPOFORGE_ANTHROPIC_MODEL.")]
_BUDGET = Annotated[float | None, typer.Option(
    "--budget", help="Paid-backend cap in USD for the run. Overrides REPOFORGE_BUDGET_TOTAL_USD.")]
_BUDGET_ATTEMPT = Annotated[float | None, typer.Option(
    "--budget-per-attempt", help="Paid-backend cap in USD per task attempt. Overrides REPOFORGE_BUDGET_PER_ATTEMPT_USD.")]
_ENV_FILE = Annotated[Path | None, typer.Option("--env-file", help="Settings file (git-ignored). Default: "
                                              "REPOFORGE_ENV_FILE, else .env in the repository root.")]


@config_app.command("check")
def config_check_cmd(
    drafter: _DRAFTER = None,
    model_ollama: _MODEL_OLLAMA = None,
    model_gemini: _MODEL_GEMINI = None,
    model_anthropic: _MODEL_ANTHROPIC = None,
    budget: _BUDGET = None,
    budget_per_attempt: _BUDGET_ATTEMPT = None,
    env_file: _ENV_FILE = None,
    offline: Annotated[bool, typer.Option("--offline", help="Do not contact any backend.")] = False,
    as_json: _JSON = False,
) -> None:
    """Show each backend's configuration, reachability and model, and the chain that will be used.

    Calls only free metadata endpoints (no generation). Never prints secret values. Exit 0 only if
    every backend in the chain is ready.
    """
    from repoforge.drafting.check import as_json as check_json
    from repoforge.drafting.check import chain_ready, check, render
    from repoforge.drafting.settings import load_settings
    try:
        loaded = load_settings({"drafter": drafter, "model_ollama": model_ollama, "model_gemini": model_gemini,
                                "model_anthropic": model_anthropic, "budget": budget,
                                "budget_per_attempt": budget_per_attempt}, env_file=env_file)
    except RepoForgeError as exc:
        _fail_any(exc, as_json)
        return
    statuses = check(loaded, network=not offline)
    if as_json:
        typer.echo(json.dumps(check_json(loaded, statuses), indent=2, default=str))
    else:
        typer.echo(render(loaded, statuses, network=not offline), nl=False)
    raise typer.Exit(code=0 if chain_ready(statuses, loaded.settings.chain) else 1)


@config_app.command("unload")
def config_unload_cmd(
    model: Annotated[list[str] | None, typer.Option("--model", help="Model to unload (repeatable); default: "
                                                    "REPOFORGE_OLLAMA_MODEL and REPOFORGE_OLLAMA_MODEL2.")] = None,
    env_file: _ENV_FILE = None,
) -> None:
    """Unload our Ollama models from both servers (keep_alive 0), e.g. after an abandoned run. The GPU
    server is shared. Prints server labels and model names only, never URLs."""
    from repoforge.drafting.backends import OllamaBackend
    from repoforge.drafting.settings import load_settings

    s = load_settings({}, env_file=env_file).settings
    done = OllamaBackend(s).unload(model or None)
    typer.echo(json.dumps(done, indent=2))


@config_app.command("smoke")
def config_smoke_cmd(
    backend: Annotated[str, typer.Option("--backend", help="ollama | gemini | anthropic")],
    long: Annotated[bool, typer.Option("--long", help="Also run one long generation (~2000 output tokens).")] = False,
    tunnel: Annotated[bool, typer.Option("--tunnel", help="Also stream one generation lasting > 100 s.")] = False,
    out: Annotated[Path, typer.Option("--out", help="Where call records are written.")] = Path("drafts"),
    allow_paid: Annotated[bool, typer.Option("--allow-paid", help="Required for gemini/anthropic (paid).")] = False,
    model_ollama: _MODEL_OLLAMA = None,
    model_gemini: _MODEL_GEMINI = None,
    model_anthropic: _MODEL_ANTHROPIC = None,
    env_file: _ENV_FILE = None,
) -> None:
    """One tiny JSON-schema call on one backend (no fallback); --long adds a ~2000-token generation."""
    from repoforge.drafting.settings import load_settings
    from repoforge.drafting.smoke import run_smoke
    try:
        loaded = load_settings({"model_ollama": model_ollama, "model_gemini": model_gemini,
                                "model_anthropic": model_anthropic}, env_file=env_file)
        result = run_smoke(loaded, backend, out, long=long, tunnel=tunnel, allow_paid=allow_paid)
    except RepoForgeError as exc:
        _fail_any(exc, False)
        return
    typer.echo(json.dumps(result, indent=2, default=str))
    raise typer.Exit(code=0 if all(c.get("ok") for c in result["calls"]) else 1)


# --- Step 3: repo study and factory generate -------------------------------------------------

def _pin_from(contracts: Path, adapter: str) -> Any:
    """The repository pin shared by the adapter's existing contracts (they must agree)."""
    import tomllib

    from repoforge.contracts.models import RepoRef
    from repoforge.core.exceptions import ContractError
    from repoforge.packaging.factory import find_contracts
    pins = set()
    for d in find_contracts(contracts):
        r = tomllib.loads((d / "contract.toml").read_text(encoding="utf-8"))["repo"]
        if r["adapter"] == adapter:
            pins.add((r["url"], r["tag"], r["commit"]))
    if len(pins) != 1:
        raise ContractError("Cannot determine one repository pin from the existing contracts", pins=sorted(pins),
                            contracts=str(contracts))
    url, tag, commit = pins.pop()
    return RepoRef(url=url, tag=tag, commit=commit, adapter=adapter)


@repo_app.command("study")
def repo_study_cmd(
    clone: Annotated[Path, typer.Option("--clone", help="Local clone that holds the pinned commit.")],
    adapter: Annotated[str, typer.Option("--adapter", help="Repository adapter name, e.g. the one in adapters/.")],
    contracts: Annotated[Path | None, typer.Option("--contracts", help="Contracts that define the pin.")] = None,
    out: Annotated[Path, typer.Option("--out")] = Path("docs/evidence/step3/study.json"),
) -> None:
    """Write study.json: public API, docstrings, test-to-module map and areas at the pin (no model)."""
    from repoforge.adapters import get_adapter
    from repoforge.generation.study import study, write_study
    try:
        ad = get_adapter(adapter)
        pin = _pin_from(contracts or Path("contracts") / adapter, adapter)
        data = study(clone, pin.commit, ad)
    except RepoForgeError as exc:
        _fail_any(exc, False)
        return
    digest = write_study(data, out)
    n_cls = sum(len(m["classes"]) for m in data["api"].values())
    n_fn = sum(len(m["functions"]) for m in data["api"].values())
    typer.echo(f"study {out.as_posix()} sha256 {digest[:16]}: {len(data['api'])} modules, {n_cls} classes, "
               f"{n_fn} functions, {len(data['exports'])} exports, {len(data['tests'])} test files, "
               f"{len(data['areas'])} areas, at {pin.commit[:12]}")


@repo_app.command("inventory")
def repo_inventory_cmd(
    checkout: Annotated[Path, typer.Option("--checkout", help="Git checkout of the repository at the pin.")],
    package: Annotated[str, typer.Option("--package", help="Top-level import name.")],
    coverage_json: Annotated[Path | None, typer.Option("--coverage-json", help="coverage.py JSON report.")] = None,
    out: Annotated[Path, typer.Option("--out")] = Path("inventory.json"),
) -> None:
    """Research track (Phase 0 RQ6): per-export evidence and a status (implemented/partial/absent/untested)."""
    import json as _json

    from repoforge.synth.inventory import collect, to_json
    clusters = collect(checkout, package, coverage_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_json.dumps(to_json(clusters), indent=1), encoding="utf-8", newline="\n")
    counts: dict[str, int] = {}
    for c in clusters:
        counts[c.status] = counts.get(c.status, 0) + 1
    typer.echo(f"inventory {out.as_posix()}: {len(clusters)} clusters, {counts}")


@factory_app.command("plan")
def factory_plan_cmd(
    adapter: Annotated[str, typer.Option("--adapter", help="Repository adapter name, e.g. the one in adapters/.")],
    count: Annotated[int, typer.Option("--count", help="Briefs to plan.")] = 10,
    seed: Annotated[int, typer.Option("--seed", help="Planner seed (the tie-break).")] = 0,
    task_types: Annotated[str, typer.Option("--task-types")] = "feature,change",
    contracts: Annotated[Path | None, typer.Option("--contracts", help="Existing contracts (default contracts/<adapter>).")] = None,
    out: Annotated[Path, typer.Option("--out")] = Path("plan.json"),
) -> None:
    """The planner alone: the briefs `factory generate` would plan (least-covered cells, seeded tie-break)."""
    from repoforge.adapters import get_adapter
    from repoforge.generation import planner
    from repoforge.generation.generate import existing_contracts

    ad = get_adapter(adapter)
    covered, listing, _ids = existing_contracts([contracts or Path("contracts") / adapter])
    briefs = planner.plan(count, seed=seed, areas={a: list(f) for a, f in ad.areas.items()}, covered=covered,
                          existing=listing, task_types=tuple(t.strip() for t in task_types.split(",") if t.strip()))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(briefs, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for b in briefs:
        c = b["cell"]
        typer.echo(f"{b['index']:3d} {c['task_type']}/{c['area']}/{c['rule_kind']}/{c['api_surface']}/{c['rule_count']}"
                   f"  score {b['coverage_score']} ({b['tied_cells']} tied)")


def _specgen(count: int, seed: int, ranker: str, max_attempts: int, call_budget: int, no_validate: bool, cells: str,
             from_world: Path | None, run_class: Any) -> None:
    """``factory generate --repo``: the specgen flow, or its world-gap variant."""
    if from_world is not None:
        from repoforge.world.worldrun import WorldRun

        run_class = functools.partial(WorldRun, gaps_file=from_world)
    r = run_class(count=count, seed=seed, ranker=ranker, max_attempts=max_attempts, call_budget=call_budget,
                  validate=not no_validate, cells=cells)
    summary = r.run()
    typer.echo(json.dumps(summary, indent=1))
    budget_spent = ranker == "model" and summary.get("model_calls", 0) >= call_budget
    if summary.get("attempts") == 0 and count > 0 and max_attempts > 0 and not budget_spent:
        funnel = summary.get("funnel") or {}
        world = funnel.get("world")
        filtered = (world or funnel).get("filtered" if world else "filters") or {}
        seen = (f"{world['mapped']} mapped gap(s), {world['shapes']} shape(s)" if world
                else f"{funnel.get('enumerated', 0)} enumerated shape(s)")
        why = ", ".join(f"{k} {v}" for k, v in sorted(filtered.items()) if k != "passed all")
        typer.echo(f"No new candidates: {seen}" + (f"; filtered out: {why}" if why else "")
                   + ". Nothing was generated."
                   + (" There was nothing to choose, so --ranker model was not needed and no model was called."
                      if ranker == "model" else ""), err=True)
        raise typer.Exit(EXIT_NOT_FOUND)


@factory_app.command("generate")
def factory_generate_cmd(
    ctx: typer.Context,
    clone: Annotated[Path | None, typer.Option("--clone", help="Local clone with the pin and upstream history.")] = None,
    adapter: Annotated[str | None, typer.Option("--adapter", help="Repository adapter name, e.g. the one in adapters/.")] = None,
    repo: Annotated[str | None, typer.Option("--repo", help="Specgen (no human-written spec): the adapter whose pinned "
                                             "repository to generate from; the other flows need --clone and --adapter.")] = None,
    from_world: Annotated[Path | None, typer.Option("--from-world", help="Specgen: take shapes from the world "
                                                    "engine's accepted gap mappings (world/gaps/<target>.json) "
                                                    "instead of the enumerator's grid.")] = None,
    cells: Annotated[str, typer.Option("--cells", help="Specgen: grid cells to use (auto: the planner's order; spread: multi-rule cells first, then the planner's order).")] = "auto",
    ranker: Annotated[str, typer.Option("--ranker", help="Specgen: who chooses among code-listed options: model, "
                                        "heuristic or random.")] = "model",
    call_budget: Annotated[int, typer.Option("--call-budget", help="Specgen: model calls for the whole run.")] = 600,
    count: Annotated[int, typer.Option("--count", help="Stop after this many ACCEPTED tasks.")] = 4,
    max_attempts: Annotated[int, typer.Option("--max-attempts")] = 10,
    seed: Annotated[int, typer.Option("--seed", help="Planner and model seed.")] = 0,
    task_types: Annotated[str, typer.Option("--task-types", help="Task types the planner may choose.")] = "feature,change",
    contracts: Annotated[Path | None, typer.Option("--contracts", help="Existing contracts (default contracts/<adapter>).")] = None,
    out: Annotated[Path, typer.Option("--out", help="Where accepted packages go.")] = Path("tasks/generated"),
    evidence: Annotated[Path, typer.Option("--evidence-dir")] = Path("runs/factory/validations"),
    drafts: Annotated[Path, typer.Option("--drafts", help="Where model call records go.")] = Path("drafts"),
    report_path: Annotated[Path, typer.Option("--report")] = Path("runs/factory/factory-report.md"),
    replay_from: Annotated[Path | None, typer.Option("--replay-from", help="drafts/<run-id> to replay.")] = None,
    no_validate: Annotated[bool, typer.Option("--no-validate", help="Stop after task build (no Harbor runs).")] = False,
    plan_from: Annotated[Path | None, typer.Option("--plan-from", help="Reuse the briefs of an earlier run's "
                                                                       "plan.json (same cells, for comparisons).")] = None,
    best_of: Annotated[int | None, typer.Option("--best-of", help="Candidates per first draft when the first backend "
                                                                  "is local (default REPOFORGE_LOCAL_BEST_OF).")] = None,
    flow: Annotated[str, typer.Option("--flow", help="direct (one call per role) or local (small checked steps, "
                                                     "ollama only; STEP3B).")] = "direct",
    progress: Annotated[Path, typer.Option("--progress", help="Local flow: progress log appended after every "
                                                              "attempt.")] = Path("runs/factory/progress.md"),
    idea_candidates: Annotated[int, typer.Option("--idea-candidates", help="Local flow: ideas drafted per cell (B).")] = 8,
    tuning: Annotated[str, typer.Option("--tuning", help="Local flow (STEP3C): none = Step 3b behaviour; cases = "
                                        "structured cases + case repair; all = also reference and call changes.")] = "none",
    reference_best_of: Annotated[int | None, typer.Option("--reference-best-of", help="Local flow: D candidates "
                                                          "(default from --tuning: 3, or 6 for 'all').")] = None,
    drafter: _DRAFTER = None,
    model_ollama: _MODEL_OLLAMA = None,
    model_gemini: _MODEL_GEMINI = None,
    model_anthropic: _MODEL_ANTHROPIC = None,
    budget: _BUDGET = None,
    budget_per_attempt: _BUDGET_ATTEMPT = None,
    env_file: _ENV_FILE = None,
) -> None:
    """Plan -> draft (spec, tests, reference, wrong patches) -> local checks -> task build -> task validate.

    With ``--repo``: the specgen flow (code enumerates specs, a ranker only chooses among code-listed options)."""
    if env_file is not None:
        from repoforge.drafting.settings import use_env_file

        use_env_file(env_file)
    if repo is not None:
        if replay_from is not None:
            raise typer.BadParameter("specgen (--repo) has no --replay-from: use 'repoforge specgen replay <session>'"
                                     " (no model)", param_hint="--replay-from")
        from repoforge.specgen.run import Run

        try:
            _specgen(count, seed, ranker, max_attempts, call_budget, no_validate, cells, from_world, Run)
        except RepoForgeError as exc:
            _fail_any(exc, False)
        return
    if clone is None or adapter is None:
        raise typer.BadParameter("--clone and --adapter are required unless --repo is given")
    if replay_from is not None:  # a replay selects its own drafter: no configured backend may be built or called
        if drafter not in (None, "replay"):
            raise typer.BadParameter("--replay-from replays recorded responses; it cannot use another drafter",
                                     param_hint="--drafter")
        drafter = "replay"
    import uuid
    from datetime import UTC, datetime

    from repoforge.adapters import get_adapter
    from repoforge.drafting.backends import make_backend
    from repoforge.drafting.chain import Budget, Drafter
    from repoforge.drafting.redact import Redactor
    from repoforge.drafting.settings import ROLES, DraftingConfigError, load_settings
    from repoforge.repository.line_endings import require_lf_checkout
    from repoforge.generation.generate import run_generate
    from repoforge.generation.study import study, write_study
    try:
        loaded = load_settings({"drafter": drafter, "model_ollama": model_ollama, "model_gemini": model_gemini,
                                "model_anthropic": model_anthropic, "budget": budget,
                                "budget_per_attempt": budget_per_attempt}, env_file=env_file)
        s = loaded.settings
        if replay_from is not None:  # per-role chains from the settings do not apply to a replay either
            s = s.model_copy(update={f"repoforge_drafter_{r}": None for r in ROLES})
        if flow not in ("direct", "local"):
            raise DraftingConfigError("--flow must be 'direct' or 'local'", flow=flow)
        if flow == "local":
            from repoforge.drafting.local_flow.run import require_local
            from repoforge.drafting.local_flow.tuning import tuning_for

            require_local(s)  # before any backend is built: no paid or remote backend in the local flow
            try:
                tuning_for(tuning)
            except ValueError as exc:
                raise typer.BadParameter(str(exc), param_hint="--tuning") from None
        ad = get_adapter(adapter)
        croot = contracts or Path("contracts") / adapter
        pin = _pin_from(croot, adapter)
        require_lf_checkout(clone)
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-generate-" + uuid.uuid4().hex[:6]
        built: dict[str, Any] = {}

        def backend(name: str) -> Any:  # one instance per backend name, shared by the roles that use it
            if name not in built:
                built[name] = make_backend(name, s, replay_from=replay_from)
            return built[name]

        backends = [backend(n) for n in s.chain]
        role_backends = ({} if replay_from is not None else
                         {r: [backend(n) for n in c] for r, c in s.role_chains.items() if c != s.chain})
        d = Drafter(backends, drafts, run_id, seed=seed, redactor=Redactor(s.secret_values()),
                    budget=Budget.from_ledger(s.repoforge_budget_total_usd, s.repoforge_budget_per_attempt_usd, drafts,
                                              run_id), role_backends=role_backends,
                    tries_per_backend=1 if flow == "local" else 2)
        from repoforge.drafting.local_flow.run import require_endpoint

        require_endpoint(d)
        data = study(clone, pin.commit, ad)
        if flow == "local":
            from repoforge.drafting.local_flow.run import run_local
            from repoforge.drafting.local_flow.tuning import tuning_for

            write_study(data, d.run_dir / "study.json")
            code_model = s.repoforge_local_code_model
            typer.echo(f"run {run_id}: LOCAL flow, chain {', '.join(d.chain_names)}; model "
                       f"{s.repoforge_ollama_model}; code model {code_model or s.repoforge_ollama_model}; Ollama num_ctx "
                       f"{s.repoforge_ollama_num_ctx}; pin {pin.tag} {pin.commit[:12]}")
            local_results = run_local(adapter_name=adapter, repo=pin, clone=clone, study=data, drafter=d, count=count,
                                      max_attempts=max_attempts, seed=seed, contracts_root=croot, tasks_out=out,
                                      evidence=evidence, data_dir=ctx.obj["data_dir"], report_path=report_path,
                                      progress_path=progress,
                                      task_types=tuple(t.strip() for t in task_types.split(",") if t.strip()),
                                      validate=not no_validate, plan_from=plan_from, code_model=code_model,
                                      idea_candidates=idea_candidates,
                                      tuning=tuning_for(tuning, reference_best_of=reference_best_of))
            typer.echo(report_path.read_text(encoding="utf-8"))
            raise typer.Exit(code=0 if sum(r.verdict == "ACCEPTED" for r in local_results) >= count else 1)
        write_study(data, d.run_dir / "study.json")
        n_best = best_of if best_of is not None else s.repoforge_local_best_of
        temperature = s.repoforge_local_sample_temperature
        if replay_from is not None and (replay_from / "settings.json").is_file():
            # a replay must draft exactly as the recorded run did
            recorded = json.loads((replay_from / "settings.json").read_text(encoding="utf-8"))
            n_best, temperature = recorded["best_of"], recorded["sample_temperature"]
        elif replay_from is not None:
            n_best = 1  # runs recorded before best-of-N drafted one candidate
        typer.echo(f"run {run_id}: chain {', '.join(d.chain_names)}; paid backends "
                   f"{'ALLOWED' if s.repoforge_allow_paid_backends else 'off'}, paid budget "
                   f"${s.repoforge_budget_total_usd:g} total (${d.budget.spent_before:.4f} already in the ledger) / "
                   f"${s.repoforge_budget_per_attempt_usd:g} per attempt; best-of-{n_best} for roles that start "
                   f"local; Ollama num_ctx {s.repoforge_ollama_num_ctx}; pin {pin.tag} {pin.commit[:12]}")
        results = run_generate(adapter_name=adapter, repo=pin, clone=clone, study=data, drafter=d, count=count,
                               max_attempts=max_attempts, seed=seed, contracts_root=croot, tasks_out=out,
                               evidence=evidence, data_dir=ctx.obj["data_dir"], report_path=report_path,
                               task_types=tuple(t.strip() for t in task_types.split(",") if t.strip()),
                               validate=not no_validate, best_of=n_best, sample_temperature=temperature,
                               plan_from=plan_from)
    except RepoForgeError as exc:
        _fail_any(exc, False)
        return
    typer.echo(report_path.read_text(encoding="utf-8"))
    raise typer.Exit(code=0 if sum(r.verdict == "ACCEPTED" for r in results) >= count else 1)


@factory_app.command("roles")
def factory_roles_cmd(
    runs: Annotated[list[str], typer.Argument(help="LABEL=drafts/<run-id>[,drafts/<run-id>...] groups to compare.")],
    out: Annotated[Path | None, typer.Option("--out", help="Also write the table to this Markdown file.")] = None,
) -> None:
    """Per-role local-check pass rate and ACCEPTED rate for one or more groups of generate runs."""
    from repoforge.drafting.local_flow.run import load_step_logs, step_table
    from repoforge.generation.generate import load_attempts, role_table_markdown

    groups: dict[str, list[dict[str, Any]]] = {}
    local: dict[str, list[dict[str, Any]]] = {}
    for spec in runs:
        label, _, dirs = spec.partition("=")
        if not dirs:
            label, dirs = Path(spec).name, spec
        logs = [e for d in dirs.split(",") for e in load_step_logs(Path(d))]
        if logs:
            local[label] = logs  # a local-flow run: per-step table (STEP3B §3)
        else:
            groups[label] = [rec for d in dirs.split(",") for rec in load_attempts(Path(d))]
    parts = ["\n".join(role_table_markdown(groups))] if groups else []
    parts += [f"### {label} (local flow, per step)\n\n" + "\n".join(step_table(logs)) for label, logs in local.items()]
    text = "\n\n".join(parts) + "\n"
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(text)


trace_app = typer.Typer(no_args_is_help=True, help="Trace past and live runs (events, artefacts, index).")
from repoforge.instance.cli import instance_app  # noqa: E402

app.add_typer(instance_app, name="instance")
from repoforge.pairs.cli import export_app, score_cmd  # noqa: E402

app.add_typer(export_app, name="export")
app.command("score")(score_cmd)
app.add_typer(trace_app, name="trace")
from repoforge.stepper.cli_sessions import sessions_app  # noqa: E402

app.add_typer(sessions_app, name="sessions")
advisor_app = typer.Typer(no_args_is_help=True, help="Phase 4 advisor: model-ranked, code-checked edits.")
app.add_typer(advisor_app, name="advisor")
from repoforge.lean.cli import lean_app  # noqa: E402

app.add_typer(lean_app, name="lean")
specgen_app = typer.Typer(no_args_is_help=True, help="Automatic spec generation: replay a generated spec.")
app.add_typer(specgen_app, name="specgen")
from repoforge.world.cli import world_app  # noqa: E402

app.add_typer(world_app, name="world")
from repoforge.promote.cli import promote_app  # noqa: E402

app.add_typer(promote_app, name="promote")
from repoforge.catalogue.cli import ops_app  # noqa: E402

app.add_typer(ops_app, name="ops")


@specgen_app.command("replay")
def specgen_replay(
    sid: str = typer.Argument(..., help="A session that ran a generated spec (or a path to a generated spec)."),
    sessions_dir: Path = typer.Option(None, help="Sessions root (default <repo>/.repoforge/sessions)."),
) -> None:
    """Rebuild the session's spec from its decision log with no model and compare it byte for byte."""
    from repoforge.specgen.replay import replay_session, replay_spec

    p = Path(sid)
    res = replay_spec(p) if p.suffix == ".yaml" and p.is_file() else replay_session(sid, sessions_dir)
    typer.echo(json.dumps(res, indent=1))
    if not res.get("identical"):
        raise typer.Exit(1)


@advisor_app.command("replay")
def advisor_replay(
    sid: str = typer.Argument(..., help="A captured session that ran the advisor."),
    sessions_dir: Path = typer.Option(None, help="Sessions root (default REPOFORGE_SESSIONS_DIR or "
                                                 "<repo>/.repoforge/sessions)."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Rebuild every accepted advisor patch of a session from its decision log, with no model; compare byte for byte."""
    from repoforge.advisor.logreplay import replay_session

    rows = replay_session(sid, sessions_dir)
    if as_json:
        typer.echo(json.dumps(rows, indent=1))
    else:
        for r in rows:
            typer.echo(f"{r.get('feature')}  {r.get('ranker')}  {r['result']}"
                       + (f"  {r.get('candidate')}  {str(r.get('patch_sha256'))[:12]}" if r.get("candidate") else ""))
    if any(r.get("accepted") and not r.get("identical") for r in rows):
        raise typer.Exit(1)


@trace_app.command("import")
def trace_import(
    flow: Annotated[str | None, typer.Option("--flow", help="step1|step2|step3|localflow|localflow-tuned|phase0..3|wave1")] = None,
    root: Annotated[Path | None, typer.Option("--root", help="Worktree holding the flow's files (read only).")] = None,
    run_id: Annotated[str | None, typer.Option("--run-id", help="Import only this run.")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Every flow, from docs/trace/INVENTORY.md.")] = False,
    base: Annotated[Path | None, typer.Option("--base", help="Folder holding the worktrees (default: parent of cwd).")] = None,
    trace_dir: Annotated[Path | None, typer.Option("--trace-dir", help="Trace root (default .repoforge/traces).")] = None,
) -> None:
    """Backfill trace events from what past runs left on disk, then rebuild the index."""
    from repoforge.trace import importers, index

    base = base or Path.cwd().resolve().parent
    if all_:
        results = importers.import_all(base, trace_dir, log=typer.echo)
    elif flow and root:
        results = importers.import_flow(flow, root, trace_dir, run_id=run_id, base=base, log=typer.echo)
    else:
        raise typer.BadParameter("give --all, or --flow with --root")
    typer.echo(importers.report(results))
    typer.echo(f"index: {index.rebuild(trace_dir)}")


@trace_app.command("index")
def trace_index(
    trace_dir: Annotated[Path | None, typer.Option("--trace-dir", help="Trace root (default .repoforge/traces).")] = None,
) -> None:
    """Rebuild the sqlite index from the JSONL event files."""
    from repoforge.trace import index

    typer.echo(index.rebuild(trace_dir))


@trace_app.command("findings")
def trace_findings(
    trace_dir: Annotated[Path | None, typer.Option("--trace-dir", help="Trace root (default .repoforge/traces).")] = None,
    flow: Annotated[str | None, typer.Option("--flow", help="Comma-separated flows (default: all).")] = None,
    out: Annotated[Path | None, typer.Option("--out", help="Also write the Markdown here.")] = None,
) -> None:
    """Print first findings from the index as Markdown (failure reasons, templates, caps, code vs model, unlocks)."""
    from repoforge.trace.findings import findings, summary_numbers

    text = findings(trace_dir, flow.split(",") if flow else None)
    text = "```\n" + json.dumps(summary_numbers(trace_dir), indent=1) + "\n```\n\n" + text
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(text)


ui_app = typer.Typer(help="The RepoForge UI: Code Factory, Research, and the developer tools.", invoke_without_command=True,
                     no_args_is_help=False)
app.add_typer(ui_app, name="ui")


@ui_app.callback()
def ui(
    ctx: typer.Context,
    port: Annotated[int, typer.Option("--port", help="Port on 127.0.0.1.")] = 8765,
    trace_dir: Annotated[Path | None, typer.Option("--trace-dir", help="Trace root (default .repoforge/traces).")] = None,
    rebuild: Annotated[bool, typer.Option("--rebuild/--no-rebuild", help="Rebuild the index from JSONL first.")] = True,
    sessions_dir: Annotated[Path | None, typer.Option("--sessions-dir", help="Debug sessions (default "
                                                      ".repoforge/sessions).")] = None,
    env_file: Annotated[Path | None, typer.Option("--env-file", help="Drafting settings for live model calls in "
                                                  "debug sessions (default: REPOFORGE_ENV_FILE, else .env in "
                                                  "the repository root).")] = None,
) -> None:
    """Serve the UI at http://127.0.0.1:<port>/ (Code Factory, Research; Developer menu: trace and step debugger)."""
    if ctx.invoked_subcommand is not None:
        return
    from repoforge.ui.server import serve

    serve(port=port, trace_dir=trace_dir, rebuild=rebuild, sessions_dir=sessions_dir, env_file=env_file,
          data_dir=ctx.obj["data_dir"])


@ui_app.command("export")
def ui_export(
    out: Annotated[Path, typer.Option("--out", help="Output folder (replaced).")] = Path("docs/site"),
    no_secrets_check: Annotated[bool, typer.Option("--no-secrets-check-page", help="Do not bake the Submission "
                                                   "tab's tracked-files scan (the export's own scan always runs).")] = False,
) -> None:
    """Write a static snapshot of the Code Factory and Research pages (no server needed; recorded runs only)."""
    from repoforge.ui.export import ExportError, export

    try:
        res = export(out, include_secrets_check=not no_secrets_check)
    except ExportError as exc:
        typer.echo(f"export failed: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(json.dumps(res, indent=1))


from repoforge.intent.cli import register as _register_intent  # noqa: E402  (intent synthesis)

_register_intent(app, repo_app)


def main() -> None:
    from repoforge.stepper.entry import cli_main

    try:
        # every pipeline command runs as a captured session (repoforge.stepper.entry); ui/trace/sessions do not
        cli_main(sys.argv[1:], lambda argv: app(args=argv))
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
