"""Thin Docker CLI wrapper for package calibration. Any failure here is infrastructure, never a verdict."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

from repoforge.core.exceptions import FactoryInfrastructureError


def prefix() -> str:
    """``REPOFORGE_DOCKER_PREFIX``: put before the names of the containers, images and volumes a build creates, so a
    shared machine can tell them apart. Empty (the default) changes nothing."""
    return os.environ.get("REPOFORGE_DOCKER_PREFIX", "")


def _docker() -> str:
    exe = shutil.which("docker")
    if exe is None:
        raise FactoryInfrastructureError("docker CLI not found")
    return exe


def run(*args: str, timeout: float = 1800, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    if args and args[0] == "run" and prefix() and "--name" not in args:
        args = ("run", "--name", f"{prefix()}{uuid.uuid4().hex[:12]}", *args[1:])
    try:
        proc = subprocess.run([_docker(), *args], capture_output=True, check=False, timeout=timeout)  # noqa: S603
    except subprocess.TimeoutExpired as exc:
        raise FactoryInfrastructureError("docker command timed out", args=list(args[:3]), timeout=timeout) from exc
    if check and proc.returncode != 0:
        raise FactoryInfrastructureError(
            "docker command failed",
            args=list(args[:4]),
            exit_code=proc.returncode,
            stderr=proc.stderr.decode("utf-8", "replace")[-2000:],
        )
    return proc


def daemon_available() -> bool:
    try:
        return run("info", "--format", "{{.ServerVersion}}", timeout=60, check=False).returncode == 0
    except FactoryInfrastructureError:
        return False


def build(context: Path, tag: str, timeout: float) -> str:
    """Build an image and return its id."""
    run("build", "-q", "-t", tag, str(context), timeout=timeout)
    return image_id(tag)


def image_id(ref: str) -> str:
    return run("image", "inspect", "--format", "{{.Id}}", ref, timeout=60).stdout.decode().strip()


def volume_create(name: str) -> None:
    run("volume", "create", name, timeout=60)


def volume_rm(name: str) -> None:
    run("volume", "rm", "-f", name, timeout=120, check=False)
