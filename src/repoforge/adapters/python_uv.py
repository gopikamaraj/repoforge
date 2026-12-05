"""Adapter for Python repositories whose dependencies come from a ``uv.lock`` and whose suite runs under pytest.

The adapter owns everything repository-specific:
  * the image (base and uv pinned by digest) and system packages;
  * how the repository is fetched at the pinned commit, and how dependencies are installed;
  * which files form the pristine test tree baked into the verifier (ADR-022);
  * the feature and regression commands, and the test-id shape used to compare with baseline.
The factory core only renders what the adapter returns.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from repoforge.contracts.models import RepoRef

FEATURE_TEST_FILE = "test_feature.py"
VERIFIER_UID = 10001


@dataclass(frozen=True)
class PythonUvPytestAdapter:
    name: str
    module: str  # top-level import name; the verifier asserts it resolves inside /app/<source_root>
    base_image: str  # must be pinned: name@sha256:...
    uv_image: str  # must be pinned: name@sha256:...
    python: str
    install_command: str
    source_root: str = "src"
    repo_license: str = "see the repository"  # SPDX id of the target repository, recorded in task.toml
    apt_packages: tuple[str, ...] = ("git", "ca-certificates")
    apt_reasons: dict[str, str] = field(default_factory=dict)
    # Exact Debian versions (STEP3 §7). A point release that drops a pinned version makes the image build
    # fail loudly instead of silently changing the environment; update the pin then.
    apt_versions: dict[str, str] = field(default_factory=dict)
    pristine_paths: tuple[str, ...] = ("tests", "pyproject.toml")
    pytest_config: str = "pyproject.toml"
    regression_target: str = "tests"
    venv: str = "/opt/venv"

    # test identities: feature tests by JUnit name, regression by classname::name
    feature_id_key: str = "name"
    regression_id_key: str = "classname"

    # Task generation (Step 3): code areas -> repository-relative source files, the repository's own
    # test directory, and the import roots a generated feature test may use besides the stdlib.
    areas: dict[str, tuple[str, ...]] = field(default_factory=dict)
    tests_dir: str = "tests"
    test_import_roots: tuple[str, ...] = ("pytest",)
    upstream_ref: str = "origin/main"
    test_writer_notes: str = ""  # repository-specific advice appended to the test writer's system prompt
    # area -> the repository's test files (or directories) for it; style examples for the test writer
    # come from here. Without an entry, <tests_dir>/test_<module>.py of the area's files is used.
    area_tests: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Local flow (STEP3B): how code renders typed cases into tests. `{module}` is the package name;
    # the CLI template gets `{args}` and `{input}` (Python literals) and must evaluate to a result with
    # `.exit_code`, `.output` and `.exception`. None means the repository has no CLI cases.
    local_test_header: str = "import re\n\nimport pytest\n\nimport {module}\n"
    local_cli_invoke: str | None = None
    # public names that need a real terminal or editor (the local flow does not anchor tasks on them)
    interactive_names: tuple[str, ...] = ()
    # Non-root agent (STEP3 §7, Harbor 0.25 task.toml [agent].user). None keeps the image's default (root).
    agent_user: str | None = "agent"
    agent_uid: int = 1000

    def __post_init__(self) -> None:
        for image in (self.base_image, self.uv_image):
            if "@sha256:" not in image:
                raise ValueError(f"adapter {self.name}: image {image!r} must be pinned by digest")

    @property
    def pristine_dir(self) -> str:
        return f"/opt/{self.name}-tests"

    @property
    def import_prefix(self) -> str:
        return f"/app/{self.source_root}/{self.module}/"

    @property
    def source_sentinel(self) -> str:
        return f"/app/{self.source_root}/{self.module}/__init__.py"

    # --- Dockerfiles -------------------------------------------------------------

    def _common(self, repo: RepoRef) -> str:
        apt = " ".join(f"{p}={self.apt_versions[p]}" if p in self.apt_versions else p for p in self.apt_packages)
        reasons = "".join(f"# {pkg}: {why}\n" for pkg, why in self.apt_reasons.items())
        return (
            f"FROM {self.base_image}\n\n"
            f"COPY --from={self.uv_image} /uv /uvx /usr/local/bin/\n\n"
            f"{reasons}"
            "RUN apt-get update \\\n"
            f" && apt-get install -y --no-install-recommends {apt} \\\n"
            " && rm -rf /var/lib/apt/lists/*\n\n"
            f"ARG REPO_SHA={repo.commit}\n"
            "WORKDIR /app\n"
            "RUN git init -q . \\\n"
            f" && git remote add origin {repo.url} \\\n"
            ' && git fetch -q --depth 1 origin "$REPO_SHA" \\\n'
            " && git checkout -q FETCH_HEAD \\\n"
            ' && test "$(git rev-parse HEAD)" = "$REPO_SHA"\n\n'
            f"ENV UV_PROJECT_ENVIRONMENT={self.venv} \\\n"
            "    UV_LINK_MODE=copy \\\n"
            "    UV_PYTHON_DOWNLOADS=never \\\n"
            "    PYTHONDONTWRITEBYTECODE=1\n"
        )

    def environment_dockerfile(self, repo: RepoRef) -> str:
        user = ""
        if self.agent_user:
            # STEP3 §7: the agent (and the oracle) run as this non-root user (task.toml [agent].user);
            # it owns /app so it can edit the checkout, and nothing else.
            user = (f"RUN useradd --uid {self.agent_uid} --user-group --create-home --shell /bin/bash "
                    f"{self.agent_user} \\\n"
                    f" && chown -R {self.agent_user}:{self.agent_user} /app \\\n"
                    f" && git config --system --add safe.directory /app\n")
        return (
            f"# Agent environment (generated by RepoForge, adapter '{self.name}'): {repo.url} at {repo.tag}\n"
            "# in /app as a git checkout, with its locked dependencies. No feature tests, no solution.\n"
            + self._common(repo)
            + f"RUN {self.install_command} \\\n"
            ' && test -z "$(git status --porcelain)"\n'
            + user
            + f"ENV PATH={self.venv}/bin:$PATH\n"
        )

    def bugfix_dockerfile(self, repo: RepoRef) -> str:
        """The agent image of a bugfix task: the pin with ``setup.patch`` (the injected bug) applied and committed as
        the **only** commit. A separate build stage fetches and patches, so neither the pinned commit's objects nor the
        patch exist in the final image; ``git log``, ``git diff`` and the reflog cannot reveal the bug."""
        apt = " ".join(f"{p}={self.apt_versions[p]}" if p in self.apt_versions else p for p in self.apt_packages)
        install_apt = ("RUN apt-get update \\\n"
                       f" && apt-get install -y --no-install-recommends {apt} \\\n"
                       " && rm -rf /var/lib/apt/lists/*\n")
        user = ""
        if self.agent_user:
            user = (f"RUN useradd --uid {self.agent_uid} --user-group --create-home --shell /bin/bash "
                    f"{self.agent_user} \\\n"
                    f" && chown -R {self.agent_user}:{self.agent_user} /app \\\n"
                    f" && git config --system --add safe.directory /app\n")
        who = "GIT_AUTHOR_NAME=task GIT_AUTHOR_EMAIL=task@example.invalid GIT_AUTHOR_DATE=2000-01-01T00:00:00Z"
        committer = who.replace("AUTHOR", "COMMITTER")
        return (
            f"# Agent environment (generated by RepoForge, adapter '{self.name}'): the project's checkout in /app as\n"
            "# a git repository with one commit, with its locked dependencies. No tests of the task, no solution.\n"
            f"FROM {self.base_image} AS source\n\n"
            + install_apt +
            f"ARG REPO_SHA={repo.commit}\n"
            "WORKDIR /app\n"
            "RUN git init -q . \\\n"
            f" && git remote add origin {repo.url} \\\n"
            ' && git fetch -q --depth 1 origin "$REPO_SHA" \\\n'
            " && git checkout -q FETCH_HEAD \\\n"
            ' && test "$(git rev-parse HEAD)" = "$REPO_SHA"\n'
            "COPY setup.patch /tmp/setup.patch\n"
            "# apply, then replace the history with one commit of the resulting tree (same tracked files)\n"
            "RUN git apply --whitespace=nowarn /tmp/setup.patch \\\n"
            " && git ls-files -z > /tmp/tracked \\\n"
            " && rm -rf .git && git init -q -b main . \\\n"
            " && xargs -0 -a /tmp/tracked git add -f -- \\\n"
            f" && {who} {committer} git commit -q -m 'project snapshot'\n\n"
            f"FROM {self.base_image}\n\n"
            f"COPY --from={self.uv_image} /uv /uvx /usr/local/bin/\n\n"
            + "".join(f"# {pkg}: {why}\n" for pkg, why in self.apt_reasons.items())
            + install_apt +
            "WORKDIR /app\n"
            "COPY --from=source /app /app\n\n"
            f"ENV UV_PROJECT_ENVIRONMENT={self.venv} \\\n"
            "    UV_LINK_MODE=copy \\\n"
            "    UV_PYTHON_DOWNLOADS=never \\\n"
            "    PYTHONDONTWRITEBYTECODE=1\n"
            f"RUN {self.install_command} \\\n"
            ' && test -z "$(git status --porcelain)"\n'
            + user
            + f"ENV PATH={self.venv}/bin:$PATH\n"
        )

    def verifier_dockerfile(self, repo: RepoRef) -> str:
        copies = " ".join(f"/app/{p}" for p in self.pristine_paths)
        return (
            f"# Verifier environment (generated by RepoForge, adapter '{self.name}'), environment_mode = \"separate\".\n"
            "# Same pins as environment/Dockerfile. /app is removed: the code under test arrives only through the\n"
            f"# /app artifact. A pristine copy of the repository's tests lives in {self.pristine_dir} (ADR-022).\n"
            + self._common(repo)
            + f"RUN {self.install_command} \\\n"
            f" && mkdir -p {self.pristine_dir} \\\n"
            f" && cp -a {copies} {self.pristine_dir}/ \\\n"
            f" && chmod -R a+rX {self.pristine_dir} \\\n"
            " && cd / && rm -rf /app \\\n"
            f" && useradd --uid {VERIFIER_UID} --user-group --no-create-home --shell /usr/sbin/nologin verifier \\\n"
            " && git config --system --add safe.directory /app\n"
            f"ENV PATH={self.venv}/bin:$PATH\n\n"
            "WORKDIR /\n"
            "COPY . /tests/\n"
        )

    # --- test.sh values ----------------------------------------------------------

    def _pytest(self, junit: str, target: str, extra: str) -> str:
        cfg = f"{self.pristine_dir}/{self.pytest_config}"
        return (
            f'python -m pytest -c "{cfg}" --rootdir "{self.pristine_dir}" -p no:cacheprovider {extra} '
            f'--junitxml="{junit}" {target}'
        )

    def test_sh_values(self, repo: RepoRef) -> dict[str, str]:
        return {
            "ADAPTER": self.name,
            "PIN_SHA": repo.commit,
            "PRISTINE_DIR": self.pristine_dir,
            "VUID": str(VERIFIER_UID),
            "VENV_BIN": f"{self.venv}/bin",
            "SOURCE_SENTINEL": self.source_sentinel,
            "IMPORT_CHECK": f"import {self.module}; print({self.module}.__file__)",
            "IMPORT_PREFIX": self.import_prefix,
            "FEATURE_CMD": self._pytest("$WORK/feature-junit.xml", f'"$TESTS/{FEATURE_TEST_FILE}"', "-rA"),
            "REGRESSION_CMD": self._pytest("$WORK/regression-junit.xml", self.regression_target, "-q -rfE"),
        }

    def verifier_config(self) -> dict[str, str]:
        return {"feature_id": self.feature_id_key, "regression_id": self.regression_id_key}
