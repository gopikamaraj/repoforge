"""Fast local checks for drafts (STEP3 §4.6): run drafted feature tests against a drafted patch.

This is a **drafting aid, not a verdict**. It runs the adapter's agent-environment image (the same
Dockerfile ``task build`` renders), applies a patch to /app with ``git apply``, and runs one test
module under the repository's own pytest configuration, with networking off. The repair loop uses
it to find patches that do not apply, tests that do not collect, and references that fail their own
tests before paying for a full build. Acceptance still comes only from ``task build`` +
``task validate`` (Harbor runs), exactly as for hand-written contracts.
"""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.contracts.models import RepoRef
from repoforge.core.hashing import sha256_bytes
from repoforge.packaging import docker_ops
from repoforge.runner.junit import InvalidResultError, parse_junit
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)

FEATURE_FILE = "test_feature.py"


@dataclass
class RunOutcome:
    label: str
    applied: bool
    apply_error: str = ""
    tests: dict[str, tuple[str, str | None, str]] = field(default_factory=dict)  # name -> (outcome, class, msg)
    collection_errors: list[str] = field(default_factory=list)
    exit_code: int | None = None
    output_tail: str = ""
    seconds: float = 0.0

    def failing(self) -> dict[str, tuple[str, str | None, str]]:
        return {n: t for n, t in self.tests.items() if t[0] != "PASSED"}

    def passing(self) -> set[str]:
        return {n for n, t in self.tests.items() if t[0] == "PASSED"}

    def summary(self) -> dict[str, Any]:
        return {"label": self.label, "applied": self.applied, "apply_error": self.apply_error[-400:],
                "passed": len(self.passing()), "not_passed": sorted(self.failing()),
                "collection_errors": self.collection_errors, "exit_code": self.exit_code,
                "seconds": round(self.seconds, 1),
                "output_excerpt": self.output_tail[-1500:] if self.collection_errors else ""}


class LocalChecker:
    def __init__(self, adapter: Any, repo: RepoRef, work: Path) -> None:
        self.adapter = adapter
        self.repo = repo
        self.work = Path(work)
        self.image: str | None = None

    def ensure_image(self) -> str:
        if self.image:
            return self.image
        dockerfile = self.adapter.environment_dockerfile(self.repo)
        ctx = self.work / "image-context"
        ctx.mkdir(parents=True, exist_ok=True)
        (ctx / "Dockerfile").write_text(dockerfile, encoding="utf-8", newline="\n")
        tag = f"repoforge-gen/{self.adapter.name}-env:{sha256_bytes(dockerfile.encode())[:12]}"
        docker_ops.build(ctx, tag, timeout=1800)
        self.image = tag
        return tag

    def regression(self, label: str, patch: bytes, *, timeout: float = 1800) -> RunOutcome:
        """The repository's own suite (adapter.regression_target) with ``patch`` applied; ids are classname::name."""
        return self.run(label, patch, None, timeout=timeout)

    def run(self, label: str, patch: bytes, test_source: str | None, *, timeout: float = 900) -> RunOutcome:
        import time

        image = self.ensure_image()
        box = self.work / "runs" / f"{label}-{uuid.uuid4().hex[:8]}"
        (box / "in").mkdir(parents=True)
        (box / "out").mkdir(parents=True)
        (box / "in" / "patch.diff").write_bytes(patch)
        if test_source is not None:
            (box / "in" / FEATURE_FILE).write_text(test_source, encoding="utf-8", newline="\n")
            target, extra = f"/in/{FEATURE_FILE}", "-rA"
        else:
            target, extra = self.adapter.regression_target, "-rfE"
        cfg = f"/app/{self.adapter.pytest_config}"
        script = (
            "cd /app && if [ -s /in/patch.diff ]; then git apply --whitespace=nowarn /in/patch.diff "
            "2>/out/apply.txt || { echo APPLY_FAILED; exit 97; }; fi; "
            f'python -m pytest -c "{cfg}" --rootdir /app -p no:cacheprovider -q {extra} '
            f"--junitxml=/out/junit.xml {target}; echo $? > /out/rc"
        )
        full_ids = test_source is None
        t0 = time.monotonic()
        proc = docker_ops.run("run", "--rm", "--network", "none", "-v", f"{(box / 'in').resolve()}:/in:ro",
                              "-v", f"{(box / 'out').resolve()}:/out", image, "sh", "-c", script,
                              timeout=timeout, check=False)
        out = RunOutcome(label=label, applied=proc.returncode != 97, seconds=time.monotonic() - t0)
        text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        out.output_tail = text[-6000:]
        if not out.applied:
            apply_txt = box / "out" / "apply.txt"
            out.apply_error = apply_txt.read_text(encoding="utf-8", errors="replace") if apply_txt.is_file() else text[-800:]
            return out
        rc = box / "out" / "rc"
        out.exit_code = int(rc.read_text().strip()) if rc.is_file() else None
        junit = box / "out" / "junit.xml"
        if junit.is_file():
            try:
                parsed = parse_junit(junit.read_bytes())
                for t in parsed.tests:
                    name = t.identity if full_ids else t.identity.rsplit("::", 1)[-1]
                    out.tests[name] = (t.outcome.value, t.failure_class.value if t.failure_class else None, t.message)
                out.collection_errors = [t.message or "collection error" for t in parsed.collection_errors]
            except InvalidResultError as exc:
                out.collection_errors.append(f"unreadable JUnit: {exc}")
        else:
            out.collection_errors.append("no JUnit report (pytest did not run)")
        capture.tests({k: v[0] for k, v in out.tests.items()}, source="junit", label=label, applied=out.applied,
                      exit_code=out.exit_code, collection_errors=out.collection_errors)
        shutil.rmtree(box, ignore_errors=True)
        return out


def failure_digest(outcome: RunOutcome, *, limit: int = 12, include_source_lines: bool = False) -> str:
    """Failing test names with their failure messages, for a repair prompt.

    pytest's ``E`` lines quote test source, so they are added only for the test writer
    (``include_source_lines``); the implementer gets names and messages, never test code."""
    lines = [f"{n}: {t[0]} ({t[1]}): {t[2][:300]}" for n, t in sorted(outcome.failing().items())[:limit]]
    if outcome.collection_errors:
        lines.append("collection errors: " + "; ".join(e[:300] for e in outcome.collection_errors[:3]))
    tail = ([ln for ln in outcome.output_tail.splitlines() if ln.startswith(("E ", "FAILED", "ERROR"))][:30]
            if include_source_lines else [])
    return "\n".join(lines + ([""] + tail if tail else []))
