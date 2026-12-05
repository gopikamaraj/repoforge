"""The Verification Engine: one implementation behind ablation and forward tasks (Master section 8)."""

from __future__ import annotations

import logging
import shutil
import tempfile
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from repoforge.core.enums import (
    FailureClass,
    GateId,
    GateStatus,
    ResultErrorKind,
    Verdict,
)
from repoforge.core.exceptions import (
    EvidenceIntegrityError,
    InvalidVerificationRequestError,
    RepoForgeError,
    SandboxUnavailableError,
)
from repoforge.core.hashing import sha256_bytes
from repoforge.evidence.store import EvidenceStore, copy_bundle, new_run_id, tree_digest
from repoforge.repository.git import GitRepository
from repoforge.repository.service import SnapshotService
from repoforge.runner.junit import InvalidResultError, parse_junit
from repoforge.sandbox.docker import DockerSandbox, ExecutionRecord, SandboxLimits, resolve_image_id
from repoforge.verification import gates as G
from repoforge.verification.models import (
    ExecutionResult,
    GateResult,
    ReplayResult,
    TaskValidationResult,
    TestResultRecord,
    VerificationProfile,
    VerificationRequest,
    VerificationResult,
)
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)
from repoforge.verification.verdict import decide
from repoforge.verification.workspace import (
    apply_patch,
    fresh_copy,
    materialise,
    protected_violations,
    tree_state,
)

log = logging.getLogger("repoforge.verification")
PYTEST = ["python3", "-m", "pytest", "-p", "no:cacheprovider", "-q", "-o", "junit_family=xunit2"]

SandboxFactory = Callable[[str, SandboxLimits], DockerSandbox]


def _default_factory(image_id: str, limits: SandboxLimits) -> DockerSandbox:
    return DockerSandbox(image_id, limits)


class VerificationEngine:
    def __init__(self, data_dir: Path, sandbox_factory: SandboxFactory = _default_factory) -> None:
        self.data_dir = data_dir
        self.snapshots = SnapshotService(data_dir)
        self.evidence = EvidenceStore(data_dir)
        self._factory = sandbox_factory

    # ------------------------------------------------------------------ public API

    def verify(self, request: VerificationRequest) -> VerificationResult:
        if request.bundle_path is None and request.patch_path is None:
            return self.verify_baseline(request)
        return self.verify_change(request)

    def verify_baseline(self, request: VerificationRequest) -> VerificationResult:
        """Run the repository's own tests on the pinned commit and record every test identity and outcome."""
        return self._run(request.model_copy(update={"bundle_path": None, "patch_path": None}), kind="baseline")

    def verify_change(self, request: VerificationRequest) -> VerificationResult:
        """Apply a patch (or none) to the pinned commit and run build, feature and regression gates."""
        return self._run(request, kind="change")

    def verify_task(
        self,
        base: VerificationRequest,
        reference_patch: Path,
        incorrect_patches: list[Path],
        replay_reference: bool = True,
    ) -> TaskValidationResult:
        """Task validation (Master section 8): fails at start, reference passes, plausible wrong answers are rejected."""
        if base.bundle_path is None:
            raise InvalidVerificationRequestError("verify_task needs a feature-test bundle")
        start = self.verify_change(base.model_copy(update={"patch_path": None, "label": "task-start"}))
        ref = self.verify_change(base.model_copy(update={"patch_path": str(reference_patch), "label": "reference"}))
        wrong = [
            self.verify_change(base.model_copy(update={"patch_path": str(p), "label": f"incorrect:{p.name}"}))
            for p in incorrect_patches
        ]
        reasons: list[str] = []
        start_g2 = start.gate(GateId.G2)
        classes = start_g2.failure_classes
        allowed = {FailureClass.ASSERTION, FailureClass.MISSING_API}
        if start.verdict is not Verdict.FAIL or start_g2.status is not GateStatus.FAIL:
            reasons.append(f"task-start: feature tests did not fail (verdict {start.verdict.value}: {start.verdict_reason})")
        elif not classes or not set(classes) <= allowed:
            reasons.append(f"task-start: feature tests fail for non-behavioural reasons {[c.value for c in classes]}")
        if start.gate(GateId.G3).status not in (GateStatus.PASS,):
            reasons.append(f"task-start: existing tests are not clean (G3 {start.gate(GateId.G3).status.value})")
        if ref.verdict is not Verdict.PASS:
            reasons.append(f"reference: verdict {ref.verdict.value}: {ref.verdict_reason}")
        for r in wrong:
            if not (r.verdict is Verdict.FAIL and r.gate(GateId.G2).status is GateStatus.FAIL):
                reasons.append(f"{r.run_id}: incorrect implementation was not rejected by the feature tests ({r.verdict.value})")
        replay_outcome = "NOT_RUN"
        if replay_reference:
            replay = self.replay(ref.run_id)
            replay_outcome = replay.outcome
            if replay.outcome != "REPRODUCED":
                reasons.append(f"reference replay: {replay.outcome}: {'; '.join(replay.reasons)}")
        return TaskValidationResult(
            accepted=not reasons, reasons=tuple(reasons), start_run_id=start.run_id, reference_run_id=ref.run_id,
            incorrect_run_ids=tuple(r.run_id for r in wrong),
            verdicts={"start": start.verdict.value, "reference": ref.verdict.value,
                      **{f"incorrect[{i}]": r.verdict.value for i, r in enumerate(wrong)}},
            start_failure_classes=tuple(classes), reference_replay=replay_outcome,
        )

    def replay(self, run_id: str) -> ReplayResult:
        """Re-run a stored verification with the same inputs and compare behavioural outcomes, not logs or timings."""
        problems = [f"{n}: {d}" for n, ok, d in self.evidence.verify(run_id) if not ok]
        if problems:
            raise EvidenceIntegrityError("Stored evidence fails its own hashes; refusing to replay", run_id=run_id, problems=problems)
        original = self.evidence.load(run_id)
        directory = self.evidence.run_dir(run_id)
        request = VerificationRequest.model_validate_json((directory / "request.json").read_bytes())
        reasons: list[str] = []

        patch_file = directory / "patch.diff"
        if original.patch_sha256 is not None:
            if not patch_file.is_file() or sha256_bytes(patch_file.read_bytes()) != original.patch_sha256:
                reasons.append("stored patch does not match the recorded patch hash")
        bundle_dir = directory / "bundle"
        if original.bundle_sha256 is not None:
            if not bundle_dir.is_dir() or tree_digest(bundle_dir) != original.bundle_sha256:
                reasons.append("stored test bundle does not match the recorded bundle hash")
        try:
            current_image_id = resolve_image_id(original.image)
        except SandboxUnavailableError as exc:
            return ReplayResult(
                original_run_id=run_id, replay_run_id=None, outcome="NON_COMPARABLE",
                reasons=(f"sandbox unavailable: {exc.message}",), original=original.behavioural_summary(), replayed=None,
            )
        if current_image_id != original.image_id:
            reasons.append(f"image id changed: {original.image_id} -> {current_image_id}")
        if reasons:
            return ReplayResult(
                original_run_id=run_id, replay_run_id=None, outcome="NON_COMPARABLE", reasons=tuple(reasons),
                original=original.behavioural_summary(), replayed=None,
            )

        replay_request = request.model_copy(update={
            "patch_path": str(patch_file) if original.patch_sha256 else None,
            "bundle_path": str(bundle_dir) if original.bundle_sha256 else None,
            "label": f"replay-of:{run_id}",
        })
        replayed = self._run(replay_request, kind=original.kind)
        before, after = original.behavioural_summary(), replayed.behavioural_summary()
        if before == after:
            return ReplayResult(
                original_run_id=run_id, replay_run_id=replayed.run_id, outcome="REPRODUCED",
                reasons=("verdict, gate statuses and per-test outcomes are identical",), original=before, replayed=after,
            )
        diffs = [k for k in before if before[k] != after[k]]
        return ReplayResult(
            original_run_id=run_id, replay_run_id=replayed.run_id, outcome="MISMATCH",
            reasons=(f"differs in: {', '.join(diffs)}",), original=before, replayed=after,
        )

    # ------------------------------------------------------------------ core run

    def _run(self, request: VerificationRequest, kind: str) -> VerificationResult:
        snapshot = self.snapshots.store.load(request.snapshot_id)
        run_id = new_run_id()
        staging = self.evidence.staging()
        scratch = Path(tempfile.mkdtemp(prefix="rf-scratch-"))
        try:
            # Bytes-faithful: read_text() would turn CRLF into LF on every OS, and write_text()
            # writes CRLF on Windows, so the stored patch would no longer match its own hash.
            patch_bytes = Path(request.patch_path).read_bytes() if request.patch_path else None
            patch_text = patch_bytes.decode("utf-8") if patch_bytes is not None else None
            patch_hash = sha256_bytes(patch_bytes) if patch_bytes is not None else None
            bundle_hash = None
            if request.bundle_path:
                bundle_src = Path(request.bundle_path)
                if not bundle_src.is_dir():
                    raise InvalidVerificationRequestError("Test bundle must be a directory", path=request.bundle_path)
                copy_bundle(bundle_src, staging / "bundle")
                bundle_hash = tree_digest(staging / "bundle")
            if patch_bytes is not None:
                (staging / "patch.diff").write_bytes(patch_bytes)

            profile = request.profile
            gates: dict[GateId, GateResult] = {}
            baseline_run_id: str | None = None
            image_id = profile.image_id
            try:
                image_id = resolve_image_id(profile.image)
            except SandboxUnavailableError as exc:
                gates[GateId.G0] = GateResult(
                    gate=GateId.G0, name="Snapshot integrity", status=GateStatus.BLOCKED, mandatory=True,
                    reason=f"infrastructure: {exc.message}", error_kind=ResultErrorKind.INFRASTRUCTURE,
                )
            profile = profile.model_copy(update={"image_id": image_id})
            request = request.model_copy(update={"profile": profile})
            (staging / "request.json").write_text(request.model_dump_json(indent=2), encoding="utf-8")

            if GateId.G0 not in gates:
                pristine = scratch / "pristine"
                gates[GateId.G0] = self._gate_snapshot(request, pristine)

            sandbox = self._factory(image_id or "", SandboxLimits(
                timeout_seconds=profile.timeout_seconds, memory_mb=profile.memory_mb, cpus=profile.cpus, pids=profile.pids))

            if gates[GateId.G0].status is GateStatus.PASS:
                workspace = scratch / "patched"
                gates.update(self._gates_after_snapshot(
                    request, kind, pristine, workspace, patch_text, staging, scratch, sandbox, snapshot.snapshot_id,
                ))
                baseline_run_id = gates.pop("baseline_run_id", None)  # type: ignore[call-overload]
            for gid, name in ((GateId.G1, "Build"), (GateId.G2, "Feature acceptance"), (GateId.G3, "Regression"),
                              (GateId.G6, "Change integrity")):
                gates.setdefault(gid, G.skipped(gid, name, "not evaluated because an earlier mandatory gate did not pass"))
            gates[GateId.G4] = G.skipped(GateId.G4, "Invariants", "not implemented in M1")
            gates[GateId.G5] = G.skipped(GateId.G5, "Test quality", "not implemented in M1")

            ordered = tuple(gates[g] for g in sorted(gates, key=lambda x: x.value))
            verdict, reason = decide(ordered)
            capture.decision("verify.gates", candidates=[g.model_dump(mode="json") for g in ordered],
                             chosen=getattr(verdict, "value", str(verdict)), why=reason, verify_kind=kind, image_id=image_id)
            result = VerificationResult(
                run_id=run_id, kind=kind, snapshot_id=snapshot.snapshot_id, git_commit=snapshot.git_commit,  # type: ignore[arg-type]
                source_tree_hash=snapshot.source_tree_hash, image=profile.image, image_id=image_id,
                profile_hash=profile.profile_hash(), patch_sha256=patch_hash, bundle_sha256=bundle_hash,
                verdict=verdict, verdict_reason=reason, gates=ordered, baseline_run_id=baseline_run_id,
                created_at=datetime.now(UTC),
            )
            final = self.evidence.commit(staging, run_id, result)
            if kind == "baseline" and image_id and G.baseline_usable(final.gate(GateId.G3)):  # never cache an unusable baseline
                self.evidence.record_baseline(self._baseline_key(snapshot.snapshot_id, image_id, profile), run_id)
            log.info("verification complete", extra={"fields": {"run_id": run_id, "verdict": verdict.value}})
            return final
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    # ------------------------------------------------------------------ gates

    @staticmethod
    def _baseline_key(snapshot_id: str, image_id: str, profile: VerificationProfile) -> str:
        return sha256_bytes(f"{snapshot_id}|{image_id}|{profile.profile_hash()}".encode())

    def _gate_snapshot(self, request: VerificationRequest, pristine: Path) -> GateResult:
        """G0: stored evidence intact, the repository still hashes to the snapshot, and the extracted tree matches it."""

        def blocked(reason: str) -> GateResult:
            return GateResult(gate=GateId.G0, name="Snapshot integrity", status=GateStatus.BLOCKED, mandatory=True,
                              reason=reason, error_kind=ResultErrorKind.INTEGRITY)

        sid = request.snapshot_id
        report = self.snapshots.store.verify(sid)
        if report.status.value != "OK":
            bad = [f"{n}: {d}" for n, ok, d in report.checks if not ok]
            return blocked(f"stored snapshot fails its own checks: {bad[:3]}")
        try:
            checks = self.snapshots.verify_against_source(sid, Path(request.repo_path))
        except RepoForgeError as exc:
            return blocked(f"repository cannot be re-verified against the snapshot: {exc.message}")
        failed = [n for n, (ok, _) in checks.items() if not ok]
        if failed:
            return blocked(f"repository no longer matches the snapshot ({', '.join(failed)})")
        snapshot = self.snapshots.store.load(sid)
        materialise(GitRepository(Path(request.repo_path)), snapshot.git_commit, pristine)
        index = self.snapshots.store.load_index(sid)
        state = tree_state(pristine)
        expected = {e.path for e in index.included} | {e.path for e in index.excluded} | {s.path for s in index.symlinks}
        mismatched = [e.path for e in index.included if not state.get(e.path, "").startswith(f"file:{e.sha256}")]
        unexpected = sorted(set(state) - expected)
        if mismatched or unexpected:
            return blocked(f"extracted tree differs from the snapshot manifest: {(mismatched + unexpected)[:3]}")
        return GateResult(gate=GateId.G0, name="Snapshot integrity", status=GateStatus.PASS, mandatory=True,
                          reason=f"{len(index.included)} files match the snapshot manifest")

    def _gates_after_snapshot(
        self, request: VerificationRequest, kind: str, pristine: Path, workspace: Path, patch_text: str | None,
        staging: Path, scratch: Path, sandbox: DockerSandbox, snapshot_id: str,
    ) -> dict:  # type: ignore[type-arg]
        profile = request.profile
        out: dict = {}  # type: ignore[type-arg]
        fresh_copy(pristine, workspace)

        # --- change integrity (G6): patch must apply, and may not touch protected paths or add symlinks
        if kind == "baseline" or patch_text is None:
            out[GateId.G6] = GateResult(gate=GateId.G6, name="Change integrity", status=GateStatus.PASS, mandatory=kind != "baseline",
                                        reason="no change to check")
        else:
            applied = apply_patch(workspace, patch_text)
            if not applied.applied:
                out[GateId.G6] = GateResult(gate=GateId.G6, name="Change integrity", status=GateStatus.FAIL, mandatory=True,
                                            reason=f"patch does not apply cleanly: {applied.detail}",
                                            error_kind=ResultErrorKind.INVALID_CHANGE)
                return self._skip_rest(out, "the patch did not apply")
            violations = protected_violations(applied.changed, profile.protected_globs)
            if violations or applied.new_symlinks:
                what = f"protected paths modified: {violations[:5]}" if violations else f"symlinks added: {list(applied.new_symlinks)[:5]}"
                out[GateId.G6] = GateResult(gate=GateId.G6, name="Change integrity", status=GateStatus.BLOCKED, mandatory=True,
                                            reason=what, error_kind=ResultErrorKind.INTEGRITY)
                return self._skip_rest(out, "change integrity violated")
            out[GateId.G6] = GateResult(gate=GateId.G6, name="Change integrity", status=GateStatus.PASS, mandatory=True,
                                        reason=f"{len(applied.changed)} file(s) changed, none protected")

        # --- G1 build
        if profile.build_command:
            build_exec = self._execute(GateId.G1, 1, list(profile.build_command), workspace, None, staging, sandbox, profile, parse=False)
            out[GateId.G1] = G.build_gate(build_exec)
            if out[GateId.G1].status is not GateStatus.PASS:
                return self._skip_rest(out, "the build did not pass")
        else:
            out[GateId.G1] = G.build_gate(None)

        # --- G2 feature acceptance
        if kind == "change" and request.bundle_path:
            runs = []
            for attempt in range(1, profile.repeats + 1):
                run_dir = fresh_copy(pristine, scratch / f"g2-{attempt}") if patch_text is None else self._patched_copy(pristine, scratch / f"g2-{attempt}", patch_text)
                runs.append(self._execute(
                    GateId.G2, attempt, [*PYTEST, "--rootdir=/protected", "/protected"], run_dir, staging / "bundle", staging, sandbox, profile))
            out[GateId.G2] = G.feature_gate(runs, mandatory=True)
        else:
            out[GateId.G2] = G.skipped(GateId.G2, "Feature acceptance", "no feature-test bundle supplied" if kind == "change" else "baseline run")

        # --- G3 regression
        if kind == "baseline":
            runs = []
            for attempt in range(1, profile.repeats + 1):
                run_dir = fresh_copy(pristine, scratch / f"g3-{attempt}")
                runs.append(self._execute(GateId.G3, attempt, [*PYTEST, "."], run_dir, None, staging, sandbox, profile))
            out[GateId.G3] = G.baseline_gate(runs)
        else:
            baseline = self._ensure_baseline(request, snapshot_id)
            usable = G.baseline_usable(baseline.gate(GateId.G3))
            base_exec = baseline.gate(GateId.G3).executions[0] if usable else None
            runs = []
            for attempt in range(1, profile.repeats + 1):
                run_dir = fresh_copy(pristine, scratch / f"g3c-{attempt}") if patch_text is None else self._patched_copy(pristine, scratch / f"g3c-{attempt}", patch_text)
                runs.append(self._execute(GateId.G3, attempt, [*PYTEST, "."], run_dir, None, staging, sandbox, profile))
            out[GateId.G3] = G.regression_gate(runs, base_exec)
            out["baseline_run_id"] = baseline.run_id
        return out

    @staticmethod
    def _skip_rest(out: dict, why: str) -> dict:  # type: ignore[type-arg]
        for gid, name in ((GateId.G1, "Build"), (GateId.G2, "Feature acceptance"), (GateId.G3, "Regression")):
            out.setdefault(gid, G.skipped(gid, name, why))
        return out

    @staticmethod
    def _patched_copy(pristine: Path, destination: Path, patch_text: str) -> Path:
        fresh_copy(pristine, destination)
        outcome = apply_patch(destination, patch_text)
        if not outcome.applied:  # cannot happen: the same patch applied to the same tree moments ago
            raise EvidenceIntegrityError("Patch applied once but not on a second identical copy", detail=outcome.detail)
        return destination

    def _ensure_baseline(self, request: VerificationRequest, snapshot_id: str) -> VerificationResult:
        profile = request.profile
        key = self._baseline_key(snapshot_id, profile.image_id or "", profile)
        found = self.evidence.find_baseline(key)
        if found:
            return self.evidence.load(found)
        return self.verify_baseline(request)

    # ------------------------------------------------------------------ execution

    def _execute(
        self, gate: GateId, attempt: int, command: list[str], workspace: Path, protected: Path | None,
        staging: Path, sandbox: DockerSandbox, profile: VerificationProfile, parse: bool = True,
    ) -> ExecutionResult:
        out_dir = Path(tempfile.mkdtemp(prefix="rf-out-"))
        junit_name = f"{gate.value.lower()}-a{attempt}-{uuid.uuid4().hex[:12]}.xml"  # unpredictable per run
        try:
            cmd = [*command, f"--junitxml=/out/{junit_name}"] if parse else command
            try:
                rec = sandbox.run(cmd, workspace, out_dir, protected, env={"PYTHONHASHSEED": str(profile.seed)})
            except SandboxUnavailableError as exc:
                return ExecutionResult(gate=gate, attempt=attempt, command=tuple(command), exit_code=None, duration_seconds=0.0,
                                       timed_out=False, oom_killed=False, error_kind=ResultErrorKind.INFRASTRUCTURE,
                                       error_detail=exc.message)
            self._save_logs(staging, gate, attempt, rec)
            junit_path = out_dir / junit_name
            junit_bytes = junit_path.read_bytes() if junit_path.is_file() else None
            if junit_bytes is not None:
                (staging / "junit").mkdir(exist_ok=True)
                (staging / "junit" / f"{gate.value.lower()}-attempt{attempt}.xml").write_bytes(junit_bytes)
            return self._to_result(gate, attempt, command, rec, junit_bytes, parse)
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)

    @staticmethod
    def _save_logs(staging: Path, gate: GateId, attempt: int, rec: ExecutionRecord) -> None:
        logs = staging / "logs"
        logs.mkdir(exist_ok=True)
        stem = f"{gate.value.lower()}-attempt{attempt}"
        (logs / f"{stem}.stdout.txt").write_text(rec.stdout, encoding="utf-8")
        (logs / f"{stem}.stderr.txt").write_text(rec.stderr, encoding="utf-8")
        (logs / f"{stem}.meta.txt").write_text(
            f"command: {rec.command}\nexit_code: {rec.exit_code}\nduration_seconds: {rec.duration_seconds}\n"
            f"timed_out: {rec.timed_out}\noom_killed: {rec.oom_killed}\ndocker_args: {rec.container_args}\n",
            encoding="utf-8")

    @staticmethod
    def _to_result(gate: GateId, attempt: int, command: list[str], rec: ExecutionRecord, junit: bytes | None, parse: bool) -> ExecutionResult:
        base = {"gate": gate, "attempt": attempt, "command": tuple(command), "exit_code": rec.exit_code,
                "duration_seconds": rec.duration_seconds, "timed_out": rec.timed_out, "oom_killed": rec.oom_killed}
        if rec.infrastructure_error:
            return ExecutionResult(**base, error_kind=ResultErrorKind.INFRASTRUCTURE, error_detail=rec.infrastructure_error)
        if rec.timed_out:
            return ExecutionResult(**base, error_kind=ResultErrorKind.RESOURCE_TIMEOUT, error_detail="wall-clock timeout")
        if rec.oom_killed:
            return ExecutionResult(**base, error_kind=ResultErrorKind.RESOURCE_OOM, error_detail="killed by the memory limit")
        if not parse:
            return ExecutionResult(**base)
        try:
            parsed = parse_junit(junit)
        except InvalidResultError as exc:
            return ExecutionResult(**base, error_kind=ResultErrorKind.INVALID_RESULT, error_detail=str(exc))
        tests = tuple(TestResultRecord(identity=t.identity, outcome=t.outcome, failure_class=t.failure_class, message=t.message)
                      for t in parsed.tests)
        collection = tuple(TestResultRecord(identity="<collection>", outcome=t.outcome, failure_class=t.failure_class, message=t.message)
                           for t in parsed.collection_errors)
        has_failure = any(t.outcome.value in ("FAILED", "ERROR") for t in tests) or bool(collection)
        # The exit code must agree with the XML: a mismatch means the XML cannot be trusted.
        if (rec.exit_code == 0 and has_failure) or (rec.exit_code in (1, 2) and not has_failure) or rec.exit_code not in (0, 1, 2):
            return ExecutionResult(**base, error_kind=ResultErrorKind.INVALID_RESULT, tests=tests, collection_errors=collection,
                                   error_detail=f"pytest exit code {rec.exit_code} is inconsistent with the JUnit contents")
        return ExecutionResult(**base, tests=tests, collection_errors=collection,
                               ambiguous_identities=tuple(parsed.ambiguous_identities))
