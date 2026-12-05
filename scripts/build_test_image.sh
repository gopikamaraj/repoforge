#!/usr/bin/env bash
# Build the sandbox image used by the examples and the Docker tests.
#
# Normal machines: build docker/test-runner.Dockerfile (python:3.12-slim + pinned pytest). That path was NOT
# executed during M1 because the build workspace blocks container registries (see KNOWN_LIMITATIONS.md).
#
# Registry-less hosts: import the host's own Python + pytest as a local image. This is what M1 was tested with.
#   MODE=host-import ./scripts/build_test_image.sh
set -euo pipefail
TAG="${1:-repoforge-local/py:host}"
if [ "${MODE:-dockerfile}" = "host-import" ]; then
  tar -C / -c --exclude=usr/share/doc --exclude=usr/share/man --exclude=usr/share/locale --exclude=usr/include \
    bin lib lib64 sbin usr etc/passwd etc/group etc/ld.so.cache etc/ld.so.conf etc/ld.so.conf.d etc/nsswitch.conf etc/alternatives \
    | docker import - "$TAG"
else
  docker build -f "$(dirname "$0")/../docker/test-runner.Dockerfile" -t "$TAG" "$(dirname "$0")/.."
fi
docker image inspect --format 'image id: {{.Id}}' "$TAG"
