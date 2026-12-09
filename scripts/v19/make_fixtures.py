"""v1.9 unit-test fixtures (tests/fixtures/v19/*.ir.yaml): specs assembled by code from fixed menu choices.

Fixtures are for unit tests and the Lean cross-check only; they are never shipped as tasks (DESIGN.md §2).
    python scripts/v19/make_fixtures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.intent import builder as B  # noqa: E402
from repoforge.intent import menu as MN  # noqa: E402
from repoforge.irloop import common as K  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "v19"
KEY = {"rule": "config-key", "name": "config_key"}
SECTION = {"rule": "config-section", "name": "config_section"}
FIXTURES = {
    "cfg-text-key-section": ("opt-text", "region", [dict(KEY, key="nested"), dict(SECTION, section="common")], None),
    "cfg-text-section-first": ("opt-text", "region", [dict(KEY, key="nested"), dict(SECTION, section="common")],
                               "section-first"),
    "cfg-int-section": ("opt-int", "level", [dict(SECTION, section="shared")], None),
    "cfg-int-key-deep": ("opt-int", "level", [dict(KEY, key="deep")], None),
    "cfg-type-oneof-key": ("type-opt", "mode", [{"rule": "one-of"}, dict(KEY, key="renamed")], None),
    # v1.9 E5 value_map
    "vm-levels": ("type-opt", "level", [{"rule": "value-map", "table": "levels"}], None),
    "vm-strip-sizes-range": ("type-opt", "size", [{"rule": "strip"}, {"rule": "value-map", "table": "sizes"},
                                                  {"rule": "range-max", "limit": "2"}], None),
    "vm-lower-speeds-multi": ("type-multi", "speed", [{"rule": "lower"}, {"rule": "value-map", "table": "speeds"},
                                                      {"rule": "split-env"}], None),
    "vm-arg-levels": ("type-arg", "level", [{"rule": "value-map", "table": "levels"}], None),
    # v1.9 E6 suffix
    "sx-data": ("type-opt", "spec", [{"rule": "extensions", "suffixes": "data"}], None),
    "sx-strip-lower-text": ("type-opt", "target", [{"rule": "strip"}, {"rule": "lower"},
                                                   {"rule": "extensions", "suffixes": "text"}], None),
    "sx-arg-archive": ("type-arg", "target", [{"rule": "extensions", "suffixes": "archive"}], None),
    "sx-multi-data": ("type-multi", "spec", [{"rule": "extensions", "suffixes": "data"}, {"rule": "split-env"}], None),
    "sx-data-key": ("type-opt", "spec", [{"rule": "extensions", "suffixes": "data"}, dict(KEY, key="nested")], None),
    # v1.9 E3 default_rule extend
    "df-multi": ("opt-multi", "tag", [{"rule": "default-extend", "name": "extend_default"}], None),
    "df-type-lower": ("type-multi", "spec", [{"rule": "lower"}, {"rule": "default-extend", "name": "keep_default"}],
                      None),
    "df-type-oneof": ("type-multi", "spec", [{"rule": "one-of"}, {"rule": "default-extend", "name": "default_first"}],
                      None),
}


def main() -> None:
    conf = K.repo_conf("click")
    pin = {"adapter": "click", "commit": conf["pin"], "tag": conf["tag"]}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (target, pname, rules, order) in FIXTURES.items():
        choice = {"target": target, "param_name": pname, "type_name": "Fixturemode", "rules": rules}
        spec, _ = MN.assemble(choice, pin)
        spec, _ = B.complete(spec, "click")
        spec["id"] = f"v19-fixture-{name}"
        spec["provenance"] = "world-gap"  # as every factory spec (set-B rendering rules apply)
        if order:
            for o in spec["ops"]:
                if o["op"] == "config_lookup":
                    o["order"] = order
        head = f"# v1.9 unit-test fixture {name}: assembled by scripts/v19/make_fixtures.py. Never a task.\n"
        (OUT / f"{name}.ir.yaml").write_text(head + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True),
                                             encoding="utf-8", newline="\n")
        print("wrote", name)


if __name__ == "__main__":
    main()
