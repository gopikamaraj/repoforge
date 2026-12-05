"""pallets/click: everything RepoForge proved about it in Step 1 (docs/evidence/step1/)."""

from __future__ import annotations

from repoforge.adapters.python_uv import PythonUvPytestAdapter

CLICK = PythonUvPytestAdapter(
    name="click",
    module="click",
    base_image="python:3.12-slim@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5",
    uv_image="ghcr.io/astral-sh/uv:0.13.1@sha256:4a1f3666816dafadd20ceb71eac9a7d56d7ef30279f7d64048519ab901ada336",
    python="/usr/local/bin/python3.12",
    # click's tox config installs the `tests` dependency group from its own uv.lock.
    install_command="uv sync --frozen --no-default-groups --group tests --python /usr/local/bin/python3.12",
    apt_packages=("git", "ca-certificates", "less"),
    apt_reasons={
        "git": "git apply for the oracle; the agent may inspect history",
        "less": "click's pager tests use it; without it 24 baseline tests fail (Step 1)",
    },
    # Candidates in the base image's Debian 13.8 (trixie) repositories, read with apt-cache policy on 2026-11-25.
    apt_versions={"git": "1:2.47.3-0+deb13u1", "ca-certificates": "20250419+deb13u1", "less": "668-1"},
    pristine_paths=("tests", "pyproject.toml"),
    repo_license="BSD-3-Clause",
    # Step 2's area names, each mapped to the source files a task in that area works in.
    areas={
        "types": ("src/click/types.py",),
        "core-parsing": ("src/click/core.py", "src/click/parser.py"),
        "core-context": ("src/click/core.py", "src/click/globals.py"),
        "help-formatting": ("src/click/formatting.py", "src/click/core.py"),
        "error-reporting": ("src/click/exceptions.py",),
        "decorators": ("src/click/decorators.py",),
        "testing": ("src/click/testing.py",),
        "termui": ("src/click/termui.py", "src/click/utils.py"),
        "shell-completion": ("src/click/shell_completion.py",),
    },
    # click's own tests for each area at 8.5.1 (style examples for the test writer).
    area_tests={
        "types": ("tests/test_types",),
        "core-parsing": ("tests/test_options.py", "tests/test_arguments.py", "tests/test_parser.py"),
        "core-context": ("tests/test_context.py",),
        "help-formatting": ("tests/test_formatting.py",),
        "error-reporting": ("tests/test_exceptions",),
        "decorators": ("tests/test_command_decorators.py",),
        "testing": ("tests/test_testing.py",),
        "termui": ("tests/test_termui.py", "tests/test_utils"),
        "shell-completion": ("tests/test_shell_completion.py",),
    },
    test_import_roots=("pytest", "click"),
    # local flow: click's own test runner drives `cli` cases
    local_test_header="import re\n\nimport pytest\n\nimport click\nfrom click.testing import CliRunner\n",
    local_cli_invoke="CliRunner().invoke(cli, {args}, input={input})",
    interactive_names=("edit", "launch", "pause", "getchar", "clear", "Editor", "open_url"),
    test_writer_notes=(
        "- Drive commands with click.testing.CliRunner().invoke(cli, [args]).\n"
        "- A command's return value is NOT printed; a command must call click.echo(...) to produce output.\n"
        "- With CliRunner, a click.ClickException (or subclass) sets exit_code 1 (UsageError/BadParameter: 2) and "
        "its message appears in result.output; any other exception is caught and stored in result.exception "
        "with exit_code 1, and its message is NOT in result.output.\n"
        "- Prefer calling public functions and methods directly where the contract allows it."
    ),
)
