"""The README's spec-interpreter check: the shipped test of a case asserts the interpreter's message."""

import runpy
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "release" / "show_case.py"


def test_the_shipped_max_uses_test_asserts_what_the_spec_interpreter_says(capsys):
    main = runpy.run_path(str(SCRIPT))["main"]
    assert main(["click-max-uses", "c001"]) == 0
    assert "the test asserts the interpreter's message: YES" in capsys.readouterr().out
