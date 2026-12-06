"""v1.8.3 Part B: the v1.6 validation (build twice, the full matrix, the official nop and oracle) for chosen tasks,
with evidence under ``evidence/validation/<task>/v183/``. Before every Docker job it waits until no container is
running and 3 GB of RAM is free (the demo video and other sessions come first).

    python scripts/release/v183_validate.py <out.json> <id> [<id> ...]
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load() -> object:
    """``v16_validate_set`` with its evidence folders renamed to v183; the v1.6 evidence is not touched."""
    source = (ROOT / "scripts/release/v16_validate_set.py").read_text(encoding="utf-8")
    for old, new in (('ev = EVID / item["id"] / "v16"', 'ev = EVID / item["id"] / "v183"'),
                     ('EVID / item["id"] / "official")', 'EVID / item["id"] / "v183" / "official")')):
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    spec = importlib.util.spec_from_loader("v183_base", loader=None)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    module.__file__ = str(ROOT / "scripts/release/v16_validate_set.py")
    exec(compile(source, module.__file__, "exec"), module.__dict__)  # noqa: S102 - this repository's own script
    return module


def main() -> None:
    from repoforge.instance.run import wait_for_docker

    base = load()

    def waiting(fn):  # noqa: ANN001, ANN202
        def wrapped(*args):  # noqa: ANN002, ANN202
            wait_for_docker()
            return fn(*args)

        return wrapped

    for name in ("build_retry", "validate_retry", "official_runs"):
        setattr(base, name, waiting(getattr(base, name)))
    sys.argv = ["v183_validate", str(ROOT / "tasks/set.json"), sys.argv[1], *sys.argv[2:]]
    base.main()  # type: ignore[attr-defined]


if __name__ == "__main__":
    main()
