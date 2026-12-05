import json
import os
import stat
import sys
from pathlib import Path

import pytest

from repoforge.core.enums import DependencyReproducibility, DigestKind, ImageResolution
from repoforge.core.exceptions import DockerUnavailableError, ImageNotFoundError
from repoforge.repository.environment import (
    classify_manifest,
    inspect_environment,
    resolve_docker_image,
)
from repoforge.repository.models import DockerImageInfo, TreeEntry

NO_IMAGE = DockerImageInfo(resolution=ImageResolution.NOT_REQUESTED)


def _env(files: dict[str, str]):
    contents = {p: t.encode() for p, t in files.items() if classify_manifest(p)}
    included = tuple(TreeEntry(path=p, mode="100644", size=len(t.encode()), sha256="0" * 64) for p, t in files.items())
    return inspect_environment(included, contents, NO_IMAGE)


@pytest.mark.parametrize(
    ("path", "kind"),
    [("poetry.lock", "lockfile"), ("uv.lock", "lockfile"), ("pyproject.toml", "declaration"),
     ("requirements-dev.txt", "requirements"), ("requirements/base.txt", "requirements"),
     ("Dockerfile", "dockerfile"), ("Dockerfile.test", "dockerfile"), (".python-version", "python-version"),
     ("manage.py", "django-manage"), ("src/pyproject.toml", None), ("docs/requirements.txt", None)],
)
def test_classify_manifest(path: str, kind: str | None) -> None:
    assert classify_manifest(path) == kind


def test_lockfile_means_locked_and_has_lock_hash() -> None:
    env = _env({"pyproject.toml": "[project]\nname='x'\n", "uv.lock": "version = 1\n", "x.py": ""})
    assert env.dependency_reproducibility is DependencyReproducibility.LOCKED
    assert env.dependency_lock_hash is not None


def test_fully_pinned_requirements() -> None:
    env = _env({"requirements.txt": "# comment\nDjango==5.2.1\nrequests[socks]==2.32.3 ; python_version>'3'\n"
                                     "-r requirements/base.txt\n--index-url https://pypi.org/simple\n",
                "requirements/base.txt": "pytest==8.3.3 \\\n    --hash=sha256:abc\n"})
    assert env.dependency_reproducibility is DependencyReproducibility.PINNED, env.dependency_reproducibility_reason
    assert env.dependency_lock_hash is None


@pytest.mark.parametrize("line", ["Django>=5", "requests", "-e .", "pkg~=1.0", "git+https://x/y.git"])
def test_unpinned_requirements(line: str) -> None:
    env = _env({"requirements.txt": f"pytest==8.3.3\n{line}\n"})
    assert env.dependency_reproducibility is DependencyReproducibility.UNLOCKED


def test_declarations_only_is_unlocked_dockerfile_only_is_custom_nothing_is_not_detected() -> None:
    assert _env({"setup.py": "setup()"}).dependency_reproducibility is DependencyReproducibility.UNLOCKED
    assert _env({"Dockerfile": "FROM python"}).dependency_reproducibility is DependencyReproducibility.CUSTOM
    assert _env({"main.py": ""}).dependency_reproducibility is DependencyReproducibility.NOT_DETECTED


def test_python_version_sources_in_priority_order() -> None:
    env = _env({
        ".python-version": "3.12.4\n",
        "pyproject.toml": "[project]\nname='x'\nrequires-python='>=3.11'\n",
        "setup.py": "setup(python_requires='>=3.9')",
        "setup.cfg": "[options]\npython_requires = >=3.10\n",
    })
    assert env.python_version == "3.12.4"
    assert [s.source for s in env.python_version_sources] == [
        ".python-version", "pyproject.toml:project.requires-python",
        "setup.cfg:options.python_requires", "setup.py:python_requires",
    ]


def test_malformed_pyproject_does_not_crash() -> None:
    env = _env({"pyproject.toml": "[project\nbroken"})
    assert env.python_version is None


def test_django_detection_from_manage_py_and_dependencies() -> None:
    env = _env({"manage.py": "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'x')",
                "setup.py": "install_requires=['django>=4.2,<5.3']", "a.py": ""})
    assert env.framework == "django"
    assert env.language == "python"


def test_framework_not_guessed_from_unrelated_names() -> None:
    env = _env({"requirements.txt": "django-environ-like==1.0\nflasky==2.0\n"})
    assert env.framework is None


def test_ambiguous_framework_is_reported_not_guessed() -> None:
    env = _env({"requirements.txt": "flask==3.0\nfastapi==0.110\n"})
    assert env.framework is None
    assert any("ambiguous" in e for e in env.framework_evidence)


# --- Docker image resolution via a stand-in docker executable -----------------

_FAKE_DOCKER_IMPL = """\
import json
import pathlib
import sys

spec = json.loads((pathlib.Path(__file__).parent / "fake_docker.json").read_text(encoding="utf-8"))
if spec["payload"] is not None:
    print(json.dumps(spec["payload"]))
else:
    print(spec["stderr"], file=sys.stderr)
    sys.exit(1)
"""


def _fake_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, payload: dict | None, stderr: str = "") -> None:
    """Put a stand-in ``docker`` first on PATH. The real subprocess call is still exercised.

    The stand-in is Python, launched by ``docker.bat`` on Windows (found through PATHEXT;
    Windows cannot execute a ``#!/bin/sh`` script) and by a POSIX shell wrapper elsewhere.
    """
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "fake_docker.json").write_text(json.dumps({"payload": payload, "stderr": stderr}), encoding="utf-8")
    impl = bindir / "fake_docker.py"
    impl.write_text(_FAKE_DOCKER_IMPL, encoding="utf-8")
    if os.name == "nt":
        (bindir / "docker.bat").write_text(f'@"{sys.executable}" "{impl}" %*\r\n', encoding="utf-8")
    else:
        script = bindir / "docker"
        script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{impl}" "$@"\n', encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")


def test_no_image_requested() -> None:
    info = resolve_docker_image(None)
    assert info.resolution is ImageResolution.NOT_REQUESTED and info.digest is None


def test_tag_resolves_to_registry_digest(tmp_path, monkeypatch) -> None:
    _fake_docker(tmp_path, monkeypatch, payload={
        "Id": "sha256:" + "a" * 64, "RepoDigests": ["python@sha256:" + "b" * 64]})
    info = resolve_docker_image("python:3.12-slim")
    assert info.digest == "python@sha256:" + "b" * 64
    assert info.digest_kind is DigestKind.REGISTRY
    assert info.reference == "python:3.12-slim"


def test_local_only_image_uses_image_id(tmp_path, monkeypatch) -> None:
    _fake_docker(tmp_path, monkeypatch, payload={"Id": "sha256:" + "c" * 64, "RepoDigests": []})
    info = resolve_docker_image("repoforge/local:dev")
    assert info.digest == "sha256:" + "c" * 64 and info.digest_kind is DigestKind.LOCAL_ID


def test_pinned_digest_must_match(tmp_path, monkeypatch) -> None:
    _fake_docker(tmp_path, monkeypatch, payload={"Id": "sha256:" + "a" * 64, "RepoDigests": ["python@sha256:" + "b" * 64]})
    with pytest.raises(ImageNotFoundError):
        resolve_docker_image("python@sha256:" + "f" * 64)
    ok = resolve_docker_image("python@sha256:" + "b" * 64)
    assert ok.digest == "python@sha256:" + "b" * 64


def test_missing_image_and_unreachable_daemon(tmp_path, monkeypatch) -> None:
    _fake_docker(tmp_path, monkeypatch, payload=None, stderr="Error: No such image: nope:latest")
    with pytest.raises(ImageNotFoundError):
        resolve_docker_image("nope:latest")


def test_daemon_down_is_environment_error(tmp_path, monkeypatch) -> None:
    _fake_docker(tmp_path, monkeypatch, payload=None, stderr="Cannot connect to the Docker daemon")
    with pytest.raises(DockerUnavailableError):
        resolve_docker_image("python:3.12")


def test_docker_cli_absent(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(DockerUnavailableError):
        resolve_docker_image("python:3.12")
