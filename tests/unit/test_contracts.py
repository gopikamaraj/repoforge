"""Contract schema, loader, adapter registry, and the repo-agnostic core rule."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from repoforge.contracts.loader import load_contract
from repoforge.core.exceptions import ContractError

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "contracts" / "click" / "conflicts-with"


@pytest.fixture
def contract(tmp_path) -> Path:
    d = tmp_path / "c"
    shutil.copytree(GOLDEN, d)
    return d


def _edit(d: Path, old: str, new: str) -> None:
    p = d / "contract.toml"
    text = p.read_text(encoding="utf-8")
    assert old in text, old
    p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def test_golden_contract_loads():
    loaded = load_contract(GOLDEN)
    c = loaded.contract
    assert c.repo.commit == "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" and c.repo.adapter == "click"
    assert c.task.type == "feature" and len(c.wrong_patches) == 2
    assert len(loaded.contract_sha256) == 64
    assert set(loaded.files) == {"instruction.md", "reference.diff", "test_feature.py",
                                 "wrong/w1-non-default-source-counts.diff", "wrong/w2-declaring-option-listed-first.diff"}


def test_contract_hash_covers_referenced_files(contract):
    before = load_contract(contract).contract_sha256
    (contract / "instruction.md").write_bytes((contract / "instruction.md").read_bytes() + b"\nextra\n")
    assert load_contract(contract).contract_sha256 != before


@pytest.mark.parametrize(("old", "new", "fragment"), [
    ('commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"', 'commit = "cf19179"', "commit"),
    ('commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"', 'commit = ""', "commit"),
    ('type = "feature"', 'type = "refactor"', "type"),
    ('id = "conflicts-with"', 'id = "Conflicts With"', "id"),
    ('schema_version = "repoforge-contract/1"', 'schema_version = "repoforge-contract/2"', "schema_version"),
    ('rule_kinds = ["source-precedence"', 'rule_kinds = ["vibes"', "rule_kinds"),
])
def test_schema_rejects_bad_values(contract, old, new, fragment):
    _edit(contract, old, new)
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert fragment in str(exc.value.details)


def test_missing_sha_is_rejected(contract):
    _edit(contract, 'commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"\n', "")
    with pytest.raises(ContractError):
        load_contract(contract)


def test_fewer_than_two_wrong_patches_is_rejected(contract):
    text = (contract / "contract.toml").read_text(encoding="utf-8")
    second = text.index("[[wrong_patches]]", text.index("[[wrong_patches]]") + 1)
    end = text.index("[resources]")
    (contract / "contract.toml").write_text(text[:second] + text[end:], encoding="utf-8", newline="\n")
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert "wrong_patches" in str(exc.value.details)


def test_unknown_adapter_is_rejected(contract):
    _edit(contract, 'adapter = "click"', 'adapter = "nope"')
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert exc.value.details["adapter"] == "nope"


@pytest.mark.parametrize("bad", ["../escape.md", "/etc/passwd", "sub\\\\x.md"])
def test_paths_must_stay_inside_the_contract(contract, bad):
    _edit(contract, 'instruction = "instruction.md"', f'instruction = "{bad}"')
    with pytest.raises(ContractError):
        load_contract(contract)


def test_missing_referenced_file_and_crlf_are_rejected(contract):
    (contract / "test_feature.py").unlink()
    with pytest.raises(ContractError):
        load_contract(contract)
    shutil.copy(GOLDEN / "test_feature.py", contract / "test_feature.py")
    (contract / "instruction.md").write_bytes(b"line\r\n")
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert "LF" in exc.value.message


def test_unknown_keys_are_rejected(contract):
    _edit(contract, "[resources]\n", "[resources]\ngpus = 1\n")
    with pytest.raises(ContractError):
        load_contract(contract)


def test_duplicate_wrong_patch_ids_are_rejected(contract):
    _edit(contract, 'id = "w2-declaring-option-listed-first"', 'id = "w1-non-default-source-counts"')
    with pytest.raises(ContractError):
        load_contract(contract)


def test_core_never_mentions_a_specific_repository():
    """Repository knowledge lives in adapters/<repo>.py only (STEP2_PROMPT §2.3)."""
    src = ROOT / "src" / "repoforge"
    offenders = []
    for path in src.rglob("*.py"):
        rel = path.relative_to(src).as_posix()
        if rel.startswith("adapters/") and rel != "adapters/python_uv.py":
            continue
        text = path.read_text(encoding="utf-8")
        for word in ("click", "pallets", "zod", "jsoncpp"):
            if re.search(rf"\b{word}\b", text, re.IGNORECASE):
                offenders.append(f"{rel}: {word}")
    assert offenders == []


PRIOR_NONE = '[task.public_prior_attempt]\n# No pallets/click PR or issue proposes conflicts_with (checked for Step 1 and again on 2026-11-24).\nkind = "none"\nurls = []\n'
PR = "https://github.com/pallets/click/pull/1"


def test_public_prior_attempt_is_required(contract):
    _edit(contract, PRIOR_NONE, "")
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert "public_prior_attempt" in str(exc.value.details)


@pytest.mark.parametrize(("kind", "urls"), [
    ("none", f'["{PR}"]'),            # 'none' cannot list PRs
    ("rejected_ai_pr", "[]"),         # a rejected PR needs its URL
    ("closed_pr", '["not a url"]'),
    ("merged", f'["{PR}"]'),          # unknown kind
])
def test_public_prior_attempt_must_be_consistent(contract, kind, urls):
    _edit(contract, PRIOR_NONE, f'[task.public_prior_attempt]\nkind = "{kind}"\nurls = {urls}\n')
    with pytest.raises(ContractError):
        load_contract(contract)


def test_derived_wrong_patch_must_cite_a_listed_rejected_pr(contract):
    _edit(contract, 'path = "wrong/w1-non-default-source-counts.diff"\n',
          f'path = "wrong/w1-non-default-source-counts.diff"\nderived_from = "{PR}"\n')
    with pytest.raises(ContractError):  # task says kind = "none"
        load_contract(contract)
    _edit(contract, PRIOR_NONE, f'[task.public_prior_attempt]\nkind = "rejected_ai_pr"\nurls = ["{PR}"]\n')
    c = load_contract(contract).contract
    assert c.wrong_patches[0].label == f"derived from public rejected PR {PR}"
    assert c.wrong_patches[1].label == "authored"


def test_bugfix_needs_a_reproduction_which_is_hashed(contract):
    _edit(contract, 'type = "feature"', 'type = "bugfix"')
    with pytest.raises(ContractError) as exc:
        load_contract(contract)
    assert "reproduction" in str(exc.value.details)
    _edit(contract, 'feature_tests = "test_feature.py"\n', 'feature_tests = "test_feature.py"\nreproduction = "repro.py"\n')
    (contract / "repro.py").write_text("print('REPRODUCED: x')\n", encoding="utf-8", newline="\n")
    loaded = load_contract(contract)
    assert "repro.py" in loaded.files
    before = loaded.contract_sha256
    (contract / "repro.py").write_text("print('REPRODUCED: y')\n", encoding="utf-8", newline="\n")
    assert load_contract(contract).contract_sha256 != before


@pytest.mark.parametrize(("pin", "ref", "problems"), [
    ((1, "REPRODUCED: bug"), (0, "FIXED: ok"), 0),
    ((0, "REPRODUCED: bug"), (0, "FIXED: ok"), 1),     # bug not present at the pin
    ((1, "Traceback"), (0, "FIXED: ok"), 1),           # crashed instead of reproducing
    ((1, "REPRODUCED: bug"), (1, "REPRODUCED: bug"), 1),  # reference does not fix it
    ((2, "REPRODUCED: bug"), (0, ""), 2),
])
def test_reproduction_must_fail_at_pin_and_pass_with_reference(pin, ref, problems):
    from repoforge.packaging.builder import check_reproduction
    facts = {"at_pin": {"exit_code": pin[0], "output": pin[1]}, "with_reference": {"exit_code": ref[0], "output": ref[1]}}
    assert len(check_reproduction(facts)) == problems
