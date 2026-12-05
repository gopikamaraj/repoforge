"""The second repository: the adapter's package files and the bindings that compile a shared IR spec to TypeScript."""

from __future__ import annotations

from pathlib import Path

import pytest

from repoforge.adapters import get_adapter
from repoforge.adapters.zod import bindings as B
from repoforge.adapters.zod import tests_render as T
from repoforge.contracts.models import RepoRef
from repoforge.ir import load_feature
from repoforge.synth.mutants import mutants

ROOT = Path(__file__).resolve().parents[2]
PATH_SPEC = ROOT / "contracts" / "click" / "specgen" / "trim-value-min-size-value-regex" / "spec.ir.yaml"
PRISTINE = {
    B.SCHEMAS: ('import * as core from "../core/index.js";\n'
                "export interface _ZodString {\n  slugify(): this;\n}\n"
                "      slugify() {\n        return this.check(checks.slugify());\n      },\n"),
    B.EXTERNAL: 'export * from "./compat.js";\n',
}


def test_the_shared_spec_compiles_to_a_new_string_method() -> None:
    files = B.compile_feature(load_feature(PATH_SPEC), PRISTINE)
    module = files[f"{B.CLASSIC}/sanitize.ts"]
    assert "export function sanitizeRules" in module
    assert 'code: "too_small"' in module and 'code: "invalid_format"' in module
    assert "sanitize(options: SanitizeOptions = {})" in files[B.SCHEMAS]
    assert files == B.compile_feature(load_feature(PATH_SPEC), PRISTINE)  # deterministic


def test_a_spec_mutant_compiles_through_the_same_bindings_to_other_code() -> None:
    f = load_feature(PATH_SPEC)
    reference = B.compile_feature(f, PRISTINE)
    changed = [m for m in mutants(f) if m.kind in ("shift-boundary", "drop-validate", "drop-transform")]
    assert changed
    for m in changed:
        assert B.compile_feature(m.feature, PRISTINE) != reference, m.id


def test_expected_outcomes_come_from_the_interpreter_and_names_are_unique() -> None:
    cases, counts = T.zod_cases(load_feature(PATH_SPEC))
    assert len({c.name for c in cases}) == len(cases)
    assert counts["without_schema_input"] > 0
    short = next(c for c in cases if c.input == "ab" and not c.plain and c.options.get("minSize") == 3)
    assert short.expected == ["too_small", "got 2 characters or items, but at least 3 are required."]
    guard = next(c for c in cases if c.plain)
    assert guard.ok and guard.expected == guard.input
    assert T.render_module(load_feature(PATH_SPEC)) == T.render_module(load_feature(PATH_SPEC))


def test_a_spec_without_a_surface_is_unsupported() -> None:
    with pytest.raises(B.Unsupported):
        B.compile_feature(load_feature(ROOT / "specs" / "click" / "new" / "max-uses.ir.yaml"), PRISTINE)


def test_the_adapter_pins_its_image_and_ships_the_same_scorer_inputs() -> None:
    adapter = get_adapter("zod")
    repo = RepoRef(url="https://example.invalid/r", tag="1", commit="b" * 40, adapter="zod")
    assert "@sha256:" in adapter.base_image
    assert "--frozen-lockfile" in adapter.environment_dockerfile(repo)
    assert adapter.verifier_config() == {"feature_id": "name", "regression_id": "classname"}
    script = adapter.test_sh_template()
    assert "score.py" in script and "reward.json" in script
    assert adapter.artifacts == ("/app/packages/zod/src", "/app/packages/mini/src")


def test_core_ir_and_synth_name_no_repository() -> None:
    for folder in ("ir", "synth"):
        for path in (ROOT / "src" / "repoforge" / folder).glob("bug*.py"):
            text = path.read_text(encoding="utf-8").lower()
            assert "click" not in text and "zod" not in text, path.name
        local = ROOT / "src" / "repoforge" / "synth" / "local_tree.py"
        assert "zod" not in local.read_text(encoding="utf-8").lower()
