#!/usr/bin/env bash
# Create ./sample-project: the synthetic calculator repository used for the M0 milestone command
# and, in M1, for the first end-to-end verification lifecycle (Master Prompt §11).
set -euo pipefail
target="${1:-./sample-project}"
if [ -e "$target" ]; then echo "refusing to overwrite existing $target" >&2; exit 1; fi
mkdir -p "$target/tests"
cd "$target"
git init -q -b main
cat > calculator.py <<'EOF'
def add(a, b):
    return a + b
EOF
cat > tests/test_calculator.py <<'EOF'
from calculator import add


def test_add():
    assert add(2, 3) == 5


def test_add_negative():
    assert add(-2, 3) == 1
EOF
printf 'pytest==8.3.3\n' > requirements.txt
printf '3.12\n' > .python-version
printf '__pycache__/\n.pytest_cache/\n' > .gitignore
git add -A
git -c user.name=RepoForge -c user.email=repoforge@example.invalid -c commit.gpgsign=false \
    commit -q -m "Initial calculator with add()"
echo "created $(pwd) at $(git rev-parse HEAD)"
