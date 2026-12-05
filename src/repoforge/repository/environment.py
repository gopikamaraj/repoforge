"""Dependency and environment inspection.

Everything here is *declared* information read from the pinned commit's files.
It describes what the repository asks for, not what an interpreter resolved;
resolution happens in M1 when an environment image is built and run.
"""

from __future__ import annotations

import configparser
import json
import logging
import posixpath
import re
import shutil
import subprocess
import tomllib
from collections import Counter

from repoforge.core.enums import DependencyReproducibility, DigestKind, ImageResolution
from repoforge.core.exceptions import DockerUnavailableError, ImageNotFoundError
from repoforge.core.hashing import sha256_json
from repoforge.repository.models import (
    DeclaredValue,
    DependencyManifest,
    DockerImageInfo,
    EnvironmentInfo,
    TreeEntry,
)

log = logging.getLogger("repoforge.repository.environment")

LOCKFILES = {"poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "requirements.lock"}
DECLARATION_FILES = {"pyproject.toml", "setup.py", "setup.cfg", "Pipfile"}
VERSION_FILES = {".python-version", "runtime.txt"}
_REQ_RE = re.compile(r"^requirements[\w.\-]*\.(txt|in)$")
_PINNED_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*(\[[^\]]*\])?\s*===?\s*[^\s;,]+(\s*;.*)?$")
_PYTHON_REQUIRES_RE = re.compile(r"python_requires\s*=\s*['\"]([^'\"]+)['\"]")

FRAMEWORK_PACKAGES = {
    "django": "django",
    "flask": "flask",
    "fastapi": "fastapi",
}

EXTENSION_LANGUAGE = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".go": "go", ".rs": "rust",
    ".java": "java", ".rb": "ruby", ".php": "php", ".c": "c", ".cc": "cpp", ".cpp": "cpp", ".cs": "csharp",
}


def _is_dockerfile(name: str) -> bool:
    return name == "Dockerfile" or name.startswith("Dockerfile.") or name.endswith(".Dockerfile")


def classify_manifest(path: str) -> str | None:
    """Return the manifest kind for paths RepoForge inspects, else None.

    Only the repository root and a top-level ``requirements/`` directory are inspected (ADR-010).
    """
    directory, name = posixpath.split(path)
    if directory == "":
        if name in LOCKFILES:
            return "lockfile"
        if name in DECLARATION_FILES:
            return "declaration"
        if _REQ_RE.match(name):
            return "requirements"
        if name in VERSION_FILES:
            return "python-version"
        if _is_dockerfile(name):
            return "dockerfile"
        if name == "manage.py":
            return "django-manage"
    if directory == "requirements" and name.endswith((".txt", ".in")):
        return "requirements"
    return None


def wants_contents(path: str) -> bool:
    return classify_manifest(path) is not None


def _requirement_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            line = line[:-1].strip()
        lines.append(line)
    return lines


def _requirements_pinned(files: dict[str, str]) -> tuple[bool, str]:
    """All requirement lines across the requirement files must pin with == or ===."""
    for path, text in sorted(files.items()):
        for line in _requirement_lines(text):
            if line.startswith(("-r", "--requirement", "-c", "--constraint")):
                continue  # included files are inspected in their own right if present
            if line.startswith(("--hash", "--index-url", "--extra-index-url", "-i ", "--find-links", "-f ")):
                continue
            if line.startswith(("-e", "--editable")):
                return False, f"{path}: editable requirement '{line}'"
            if line.startswith("--hash="):
                continue
            requirement = line.split(" --hash", 1)[0].strip()
            if not _PINNED_RE.match(requirement):
                return False, f"{path}: not pinned: '{requirement}'"
    return True, "every requirement line pins an exact version"


def _python_version_sources(contents: dict[str, bytes]) -> list[DeclaredValue]:
    found: list[DeclaredValue] = []
    if ".python-version" in contents:
        value = contents[".python-version"].decode("utf-8", "replace").strip().splitlines()
        if value:
            found.append(DeclaredValue(source=".python-version", value=value[0].strip()))
    if "pyproject.toml" in contents:
        try:
            data = tomllib.loads(contents["pyproject.toml"].decode("utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            data = {}
        rp = data.get("project", {}).get("requires-python")
        if isinstance(rp, str):
            found.append(DeclaredValue(source="pyproject.toml:project.requires-python", value=rp))
        poetry_py = data.get("tool", {}).get("poetry", {}).get("dependencies", {}).get("python")
        if isinstance(poetry_py, str):
            found.append(DeclaredValue(source="pyproject.toml:tool.poetry.dependencies.python", value=poetry_py))
    if "setup.cfg" in contents:
        parser = configparser.ConfigParser()
        try:
            parser.read_string(contents["setup.cfg"].decode("utf-8", "replace"))
            if parser.has_option("options", "python_requires"):
                found.append(DeclaredValue(source="setup.cfg:options.python_requires",
                                           value=parser.get("options", "python_requires").strip()))
        except configparser.Error:
            pass
    if "setup.py" in contents:
        match = _PYTHON_REQUIRES_RE.search(contents["setup.py"].decode("utf-8", "replace"))
        if match:
            found.append(DeclaredValue(source="setup.py:python_requires", value=match.group(1)))
    if "runtime.txt" in contents:
        found.append(DeclaredValue(source="runtime.txt",
                                   value=contents["runtime.txt"].decode("utf-8", "replace").strip()))
    return found


def _detect_frameworks(contents: dict[str, bytes]) -> tuple[str | None, list[str]]:
    evidence: list[str] = []
    hits: Counter[str] = Counter()
    for path, data in sorted(contents.items()):
        kind = classify_manifest(path)
        text = data.decode("utf-8", "replace").lower()
        if kind == "django-manage" and "django_settings_module" in text:
            hits["django"] += 2
            evidence.append(f"{path}: sets DJANGO_SETTINGS_MODULE")
        if kind in ("declaration", "requirements", "lockfile"):
            for package, framework in FRAMEWORK_PACKAGES.items():
                if re.search(rf"(^|[\s'\"\[,=])({package})(\s*[<>=!~;\[,'\"]|$)", text, re.MULTILINE):
                    hits[framework] += 1
                    evidence.append(f"{path}: declares '{package}'")
    if not hits:
        return None, evidence
    ranked = hits.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None, [*evidence, "ambiguous: multiple frameworks with equal evidence"]
    return ranked[0][0], evidence


def _detect_language(included: tuple[TreeEntry, ...]) -> tuple[str, dict[str, int]]:
    counts: Counter[str] = Counter()
    for entry in included:
        ext = posixpath.splitext(entry.path)[1].lower()
        if ext in EXTENSION_LANGUAGE:
            counts[EXTENSION_LANGUAGE[ext]] += 1
    if not counts:
        return "unknown", {}
    return counts.most_common(1)[0][0], dict(sorted(counts.items()))


def resolve_docker_image(reference: str | None) -> DockerImageInfo:
    """Resolve a Docker image reference to an immutable digest via the local daemon.

    Tags are never treated as immutable. Without a daemon, resolution fails loudly.
    """
    if reference is None:
        return DockerImageInfo(resolution=ImageResolution.NOT_REQUESTED)
    docker = shutil.which("docker")
    if docker is None:
        raise DockerUnavailableError("docker CLI not found; cannot resolve image digest", image=reference)
    proc = subprocess.run(
        [docker, "image", "inspect", "--format", "{{json .}}", "--", reference],
        capture_output=True, check=False, timeout=60,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode(errors="replace").strip()
        lowered = stderr.lower()
        if "no such image" in lowered or "no such object" in lowered:
            raise ImageNotFoundError("Image not present locally; pull or build it first", image=reference)
        raise DockerUnavailableError("docker image inspect failed", image=reference, stderr=stderr)
    try:
        data = json.loads(proc.stdout.decode())
    except json.JSONDecodeError as exc:
        raise DockerUnavailableError("Unparseable docker inspect output", image=reference) from exc
    image_id = data.get("Id")
    repo_digests = sorted(data.get("RepoDigests") or [])
    if not image_id:
        raise DockerUnavailableError("docker inspect returned no image Id", image=reference)
    if "@sha256:" in reference:
        name = reference.split("@", 1)[0]
        matching = [d for d in repo_digests if d == reference or d.endswith(reference.split("@", 1)[1])]
        if not matching:
            raise ImageNotFoundError("Pinned digest does not match the local image", image=reference, found=repo_digests)
        return DockerImageInfo(resolution=ImageResolution.RESOLVED, reference=reference,
                               digest=f"{name}@{reference.split('@', 1)[1]}", digest_kind=DigestKind.REGISTRY,
                               image_id=image_id)
    if repo_digests:
        return DockerImageInfo(resolution=ImageResolution.RESOLVED, reference=reference, digest=repo_digests[0],
                               digest_kind=DigestKind.REGISTRY, image_id=image_id)
    return DockerImageInfo(resolution=ImageResolution.RESOLVED, reference=reference, digest=image_id,
                           digest_kind=DigestKind.LOCAL_ID, image_id=image_id)


def inspect_environment(
    included: tuple[TreeEntry, ...],
    contents: dict[str, bytes],
    docker_image: DockerImageInfo,
) -> EnvironmentInfo:
    by_path = {e.path: e for e in included}
    manifests: list[DependencyManifest] = []
    for path in sorted(contents):
        kind = classify_manifest(path)
        if kind is None or kind == "django-manage":
            continue
        entry = by_path[path]
        manifests.append(DependencyManifest(path=path, kind=kind, sha256=entry.sha256, size=entry.size))

    kinds = {m.kind for m in manifests}
    lockfiles = [m for m in manifests if m.kind == "lockfile"]
    requirement_texts = {
        m.path: contents[m.path].decode("utf-8", "replace") for m in manifests if m.kind == "requirements"
    }
    if lockfiles:
        reproducibility = DependencyReproducibility.LOCKED
        reason = "lockfile(s): " + ", ".join(m.path for m in lockfiles)
    elif requirement_texts:
        pinned, why = _requirements_pinned(requirement_texts)
        reproducibility = DependencyReproducibility.PINNED if pinned else DependencyReproducibility.UNLOCKED
        reason = why
    elif "declaration" in kinds:
        reproducibility = DependencyReproducibility.UNLOCKED
        reason = "dependencies declared without a lockfile or pinned requirements"
    elif "dockerfile" in kinds:
        reproducibility = DependencyReproducibility.CUSTOM
        reason = "no Python dependency files; environment defined by Dockerfile"
    else:
        reproducibility = DependencyReproducibility.NOT_DETECTED
        reason = "no dependency manifests found at repository root or requirements/"

    language, language_counts = _detect_language(included)
    framework, framework_evidence = _detect_frameworks(contents)
    versions = _python_version_sources(contents)

    lock_hash = sha256_json([[m.path, m.sha256] for m in lockfiles]) if lockfiles else None
    manifest_hash = sha256_json([[m.path, m.sha256] for m in manifests]) if manifests else None

    return EnvironmentInfo(
        language=language,
        language_evidence=language_counts,
        framework=framework,
        framework_evidence=tuple(framework_evidence),
        python_version=versions[0].value if versions else None,
        python_version_sources=tuple(versions),
        dependency_manifests=tuple(manifests),
        dependency_reproducibility=reproducibility,
        dependency_reproducibility_reason=reason,
        dependency_lock_hash=lock_hash,
        dependency_manifest_hash=manifest_hash,
        docker_image=docker_image,
    )
