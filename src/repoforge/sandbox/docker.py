"""Docker sandbox: runs one command in a locked-down container and reports what happened.

Controls applied to every run (Master section 9): no network, non-root, read-only root filesystem,
all capabilities dropped, no-new-privileges, CPU/memory/PID limits, wall-clock timeout, no Docker
socket, no host home directory, only three explicit bind mounts (workspace, protected tests read-only,
output directory).

Docker is not a perfect isolation boundary. A kernel or runtime vulnerability could allow escape, and
a malicious image or patch is treated as untrusted code running on a shared kernel. See KNOWN_LIMITATIONS.md.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from repoforge.core.exceptions import SandboxUnavailableError

log = logging.getLogger("repoforge.sandbox")

MAX_STREAM_BYTES = 2 * 1024 * 1024
DOCKER_DAEMON_ERROR = 125  # `docker run` itself failed
DOCKER_CANNOT_EXEC = 126   # command found but not executable
DOCKER_NOT_FOUND = 127     # command not found in the image
NONROOT_UID = 65534


@dataclass(frozen=True)
class SandboxLimits:
    timeout_seconds: int = 120
    memory_mb: int = 512
    cpus: float = 1.0
    pids: int = 128
    tmpfs_mb: int = 256


@dataclass
class ExecutionRecord:
    command: list[str]
    exit_code: int | None
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool = False
    oom_killed: bool = False
    infrastructure_error: str | None = None
    container_args: list[str] = field(default_factory=list)


def _truncate(data: bytes) -> str:
    text = data[:MAX_STREAM_BYTES].decode("utf-8", errors="replace")
    if len(data) > MAX_STREAM_BYTES:
        text += f"\n[truncated: {len(data)} bytes]"
    return text


def _docker(args: list[str], timeout: float = 30) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["docker", *args], capture_output=True, timeout=timeout, check=False)  # noqa: S603,S607
    except FileNotFoundError as exc:
        raise SandboxUnavailableError("The docker CLI is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise SandboxUnavailableError("The docker CLI timed out", args=args) from exc


def resolve_image_id(image: str) -> str:
    """Immutable config ID of a local image. Raises SandboxUnavailableError if Docker or the image is missing."""
    proc = _docker(["image", "inspect", "--format", "{{.Id}}", image])
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise SandboxUnavailableError("Docker cannot inspect the image", image=image, detail=detail)
    return proc.stdout.decode().strip()


def prepare_writable(path: Path) -> None:
    """The container runs as an unprivileged uid; make the throwaway host directories writable for it."""
    for root, dirs, files in os.walk(path):
        os.chmod(root, 0o777)
        for name in files:
            os.chmod(Path(root) / name, 0o666)
        for name in dirs:
            os.chmod(Path(root) / name, 0o777)


class DockerSandbox:
    def __init__(self, image_id: str, limits: SandboxLimits | None = None) -> None:
        self.image_id = image_id
        self.limits = limits or SandboxLimits()

    def run(
        self,
        command: list[str],
        workspace: Path,
        out_dir: Path,
        protected_dir: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> ExecutionRecord:
        """Run ``command`` with the workspace at /work, protected tests read-only at /protected, outputs at /out."""
        lim = self.limits
        name = f"rf-{uuid.uuid4().hex[:16]}"
        prepare_writable(workspace)
        prepare_writable(out_dir)
        environment = {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "HOME": "/tmp",
            "PYTHONPATH": "/work",
            **(env or {}),
        }
        args = [
            "run", "--name", name,
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--user", f"{NONROOT_UID}:{NONROOT_UID}",
            "--memory", f"{lim.memory_mb}m", "--memory-swap", f"{lim.memory_mb}m",
            "--cpus", str(lim.cpus),
            "--pids-limit", str(lim.pids),
            "--ulimit", "nofile=1024:1024",
            "--tmpfs", f"/tmp:rw,size={lim.tmpfs_mb}m",  # noqa: S108 - container-internal tmpfs
            "-v", f"{workspace.resolve()}:/work:rw",
            "-v", f"{out_dir.resolve()}:/out:rw",
            "-w", "/work",
        ]
        if protected_dir is not None:
            args += ["-v", f"{protected_dir.resolve()}:/protected:ro"]
        for key, value in environment.items():
            args += ["-e", f"{key}={value}"]
        args += [self.image_id, *command]

        started = time.monotonic()
        timed_out = False
        try:
            proc = subprocess.run(  # noqa: S603
                ["docker", *args], capture_output=True, timeout=lim.timeout_seconds, check=False  # noqa: S607
            )
            exit_code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        except FileNotFoundError as exc:
            raise SandboxUnavailableError("The docker CLI is not installed") from exc
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            exit_code = None
            stdout, stderr = exc.stdout or b"", exc.stderr or b""
            _docker(["kill", name])
        duration = time.monotonic() - started

        oom = False
        infra: str | None = None
        if not timed_out:
            inspect = _docker(["inspect", "--format", "{{.State.OOMKilled}}", name])
            oom = inspect.returncode == 0 and inspect.stdout.decode().strip() == "true"
            if exit_code == DOCKER_DAEMON_ERROR:
                infra = f"docker run failed: {stderr[:500].decode('utf-8', 'replace').strip()}"
            elif exit_code in (DOCKER_CANNOT_EXEC, DOCKER_NOT_FOUND) and not stdout:
                infra = f"the runner could not start in the image: {stderr[:500].decode('utf-8', 'replace').strip()}"
        _docker(["rm", "-f", name])

        shutil.rmtree(workspace / ".pytest_cache", ignore_errors=True)
        return ExecutionRecord(
            command=command, exit_code=exit_code, stdout=_truncate(stdout), stderr=_truncate(stderr),
            duration_seconds=round(duration, 3), timed_out=timed_out, oom_killed=oom,
            infrastructure_error=infra, container_args=[a for a in args if not a.startswith("PYTHON")],
        )
