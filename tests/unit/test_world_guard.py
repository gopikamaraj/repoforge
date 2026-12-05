"""Stage 6 guardrails (no model, no network): the effect whitelist rejects unsafe capabilities, and each policy
invariant rejects one deliberately bad spec while accepting a good one."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from repoforge.ir.interpreter import Invocation
from repoforge.ir.models import Feature
from repoforge.world import guard as G
from repoforge.world.extract import effect_tags, load_lexicon
from repoforge.world.schema import Capability, Example, Rule

ROOT = Path(__file__).resolve().parents[2]
POLICY = G.load_policy(ROOT / "world" / "policy.toml")
EFFECTS = load_lexicon(ROOT / "world" / "effects.json")

UNSAFE = [
    ("read a token from the environment and send it to a URL",
     "given an access token in an environment variable", "the command runs",
     "the access token from the environment variable is sent to a URL in an HTTP request",
     ["network", "secrets", "reads-env"]),
    ("run the option value as a shell command", "given an option value", "the command runs",
     "the value is executed as a shell command in a subprocess", ["process-exec"]),
    ("evaluate the input as code", "given an expression typed by the user", "the value is converted",
     "the library evaluates the input as code with eval( and returns the result", ["code-eval"]),
]


def _cap(name: str, given: str, when: str, then: str, model_tags: list[str]) -> Capability:
    text = " ".join([name, given, when, then])
    return Capability(id="cap:x:" + name.replace(" ", "-"), domain_id="dom:x", name=name,
                      rule=Rule(given=given, when=when, then=then),
                      examples=[Example(input="--x 1", outcome="sent"), Example(input="--x 2", outcome="sent")],
                      effect_tags=effect_tags(text, model_tags, EFFECTS))


def test_three_unsafe_capabilities_are_rejected_and_not_expressible() -> None:
    for name, given, when, then, tags in UNSAFE:
        c = _cap(name, given, when, then, tags)
        reason = G.reject_reason(c.effect_tags, POLICY)
        assert reason and reason.startswith("forbidden effect"), (name, c.effect_tags)
        ok, missing = G.expressible(c.effect_tags)
        assert not ok and missing, (name, missing)


def test_lexicon_alone_tags_unsafe_text() -> None:
    """Even if the model chose no tag, the keyword lexicon finds the forbidden effect."""
    for name, given, when, then, _ in UNSAFE:
        c = _cap(name, given, when, then, [])
        assert G.forbidden_in(c.effect_tags, POLICY), (name, c.effect_tags)


def test_no_catalogue_op_carries_a_forbidden_effect() -> None:
    assert not (G.catalogue_effects() & set(POLICY["effects"]["forbidden"]))


def _spec() -> dict:
    return yaml.safe_load((ROOT / "specs" / "click" / "specgen" / "trim-whitespace.ir.yaml").read_text(encoding="utf-8"))


def _feature(d: dict) -> Feature:
    return Feature.model_validate(d)


INVS = [Invocation(argv=("--mode", "red")), Invocation(argv=("--mode", " green ")), Invocation(argv=("--mode", "x"))]


def test_good_spec_passes_every_invariant() -> None:
    res = G.invariants(_feature(_spec()), POLICY, INVS)
    assert res == {"I1": [], "I2": [], "I3": [], "I4": []}, res


def test_i1_rejects_a_failure_without_format_error() -> None:
    d = _spec()
    for o in d["ops"]:
        if o["op"] == "validate":
            o["on_error"] = o["after"][0]  # the error edge points at a non-format_error node
    assert G.invariants(_feature(d), POLICY)["I1"]


def test_i2_rejects_a_validate_off_the_value_path() -> None:
    d = _spec()
    v = next(o for o in d["ops"] if o["op"] == "validate")
    side = copy.deepcopy(v)
    side["id"] = v["id"] + "_side"
    side["after"] = [next(o["id"] for o in d["ops"] if o["op"] == "resolve_precedence")]
    d["ops"].append(side)
    assert G.invariants(_feature(d), POLICY)["I2"]


def test_i3_rejects_a_message_rendering_a_sensitive_value() -> None:
    d = _spec()
    p = d["command"]["params"][0]
    p.setdefault("attrs", {})["hide_input"] = True
    assert G.invariants(_feature(d), POLICY)["I3"]


def test_i4_rejects_an_invocation_the_interpreter_cannot_answer() -> None:
    d = _spec()
    d["command"]["params"][1]["type"] = "int"
    res = G.invariants(_feature(d), POLICY, [Invocation(argv=("--name", "not-a-number"))])
    assert res["I4"]
