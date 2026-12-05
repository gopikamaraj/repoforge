#!/bin/sh
# Regenerate the hashed lockfiles from pyproject.toml. Versions already in a lockfile are kept (uv reads the output
# file as the preference); remove a line there, or the file, to move a version. Needs uv and the package index.
set -e
cd "$(dirname "$0")/../.."
uv pip compile pyproject.toml scripts/release/lock-build.in --extra dev --universal --python-version 3.12 \
    --generate-hashes --no-header --annotation-style line -o requirements.lock
uv pip compile pyproject.toml --extra screenshots --universal --python-version 3.12 \
    --constraint requirements.lock --generate-hashes --no-header --annotation-style line -o requirements-screenshots.lock
