"""Phase 3 Stage 3: model-written wrong solutions. A spec mutant defines one wrong solution; the model edits the
accepted reference so that it implements the **mutated** spec.

Acceptance (both, by running code):
1. the mutant patch passes the mutated spec's interpreter-derived tests (the counterexample loop, at most 3 rounds,
   driven by the mutated spec's interpreter);
2. it fails at least one of the **original** spec's interpreter-derived tests.
"""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from repoforge.synth.llm_patch import run_rung, run_tests

NOTE = """\
The current source already implements a previous version of the specification: the patch below is applied to it.
Change the code so that it implements the specification below instead (it differs from the previous one in one
rule). Keep everything else as it is.
{change}
Patch currently applied:

```diff
{patch}
```
"""


def apply_patch(files: dict[str, str], patch: str, path_of: Callable[[str], str] = lambda r: r) -> dict[str, str]:
    """``files`` (binding paths) with a unified diff applied (``git apply`` in a scratch directory)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, text in files.items():
            if text:
                (root / path_of(rel)).parent.mkdir(parents=True, exist_ok=True)
                (root / path_of(rel)).write_text(text, encoding="utf-8", newline="\n")
        (root / "p.diff").write_text(patch, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "--whitespace=nowarn", "p.diff"], cwd=root, check=True, capture_output=True)
        return {rel: ((root / path_of(rel)).read_text(encoding="utf-8") if (root / path_of(rel)).is_file() else "")
                for rel in files}


@dataclass
class MutantResult:
    accepted: bool
    files: dict[str, str] | None
    passes_mutant_tests: bool = False
    fails_original: str | None = None  # the first original test it fails
    rung: Any = None
    why: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def mutant_patch(original: Any, mutant: Any, reference: str, pristine: dict[str, str], hooks: Any, model: Any,
                 checkout: Path, checkout_src: Path, src_rel: Callable[[str], str], *, stage: str, attempt: str,
                 path_of: Callable[[str], str] = lambda r: r, max_rounds: int = 3, change: str = "") -> MutantResult:
    """``change``: the mutant's own one-line description of the rule it alters (P3-D23; deterministic, from the
    mutation operator). Empty: the model is told only that one rule differs (Stage 3)."""
    start = apply_patch(pristine, reference, path_of)
    note = NOTE.format(patch=reference.strip(),
                       change=f"\nThe rule that changes: {change.strip()}\n" if change.strip() else "")
    r = run_rung(mutant, hooks, model, pristine, checkout, checkout_src, src_rel, stage=stage, attempt=attempt,
                 max_rounds=max_rounds, start=start, task_note=note)
    res = MutantResult(accepted=False, files=r.files, rung=r, passes_mutant_tests=r.accepted)
    if not r.accepted or r.files is None:
        res.why = r.stopped or "mutated spec's tests never passed"
        return res
    orig_src, _ = hooks.tests(original)
    ok, test, _ = run_tests(checkout_src, r.files, orig_src, src_rel)
    if ok:
        res.why = "passes every original test (not a wrong solution)"
        return res
    res.accepted, res.fails_original = True, test
    return res
