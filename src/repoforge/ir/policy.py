"""Secret-echo policy (final merge, FM-D2): a parameter whose name suggests a secret never has its value rendered.

A parameter is *secret-named* when one of its name's words (split on ``_``, ``-`` and case changes) is a secret word:
token, password, passwd, secret, key, credential, auth (plural forms count), or the name is ``api_key`` / ``apikey``.
Its value must not appear in an error message, in help text or in example output. In the IR that means:

* no ``format_error`` op that a secret-named parameter's op routes to may use a field that renders the value
  (``raw.repr``, ``raw.str``, ``value.str``, ``value.compact``), directly or in a conditional field;
* no ``help_fragment`` op may show a secret-named parameter's default (``key: default``).

Three places enforce it: the spec lint (``secret_echo``, called by specgen's schema filter), the specgen message
template filter (``safe_template_options``: value-echoing templates are replaced by redacted ones when the chosen
parameter name is secret-named) and the instruction renderer (``check_instruction``: it refuses to render a spec that
breaks the policy). Repository-agnostic: no repository, library or adapter is named here.
"""

from __future__ import annotations

import re
from typing import Any

SECRET_WORDS = ("token", "password", "passwd", "secret", "key", "api_key", "credential", "auth")
ECHO_FIELDS = frozenset({"raw.repr", "raw.str", "value.str", "value.compact"})
_PLURAL = {w + "s" for w in SECRET_WORDS}


class SecretEcho(ValueError):
    """A spec would render a secret-named parameter's value."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def words(name: str) -> list[str]:
    """``apiKey`` -> ``['api', 'key']``; ``AUTH_TOKEN`` -> ``['auth', 'token']``; ``--max-tokens`` -> ``['max', 'tokens']``."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name or "")
    return [w for w in re.split(r"[^A-Za-z0-9]+", spaced.lower()) if w]


def secret_name(name: str) -> bool:
    ws = words(name)
    if "_".join(ws) in ("api_key", "apikey") or "apikey" in ws:
        return True
    return any(w in SECRET_WORDS or w in _PLURAL for w in ws)


def _param_of(op: Any) -> str | None:
    p = getattr(op, "param", None)
    return p if isinstance(p, str) else None


def secret_echo(f: Any) -> list[str]:
    """Policy problems of an IR feature (empty when it complies)."""
    out: list[str] = []
    secret = {p.name for p in f.command.params if secret_name(p.name)}
    if not secret:
        return out
    for o in f.ops:
        if o.op == "format_error":
            sources = sorted({_param_of(x) for x in f.ops if getattr(x, "on_error", None) == o.id} & secret)
            if not sources:
                continue
            keys = set(o.fields.values())
            for cf in (getattr(o, "conditional", None) or {}).values():
                keys.update(v for v in (getattr(cf, "fields", None) or {}).values() if isinstance(v, str))
                fld = getattr(cf, "field", None)
                if isinstance(fld, str):
                    keys.add(fld)
            echo = sorted(keys & ECHO_FIELDS)
            if echo:
                out.append(f"op {o.id}: its message renders the value of secret-named parameter "
                           f"{', '.join(sources)} (fields {', '.join(echo)}); use a message without the value")
        elif o.op == "help_fragment" and getattr(o, "key", "") == "default":
            applies = set(getattr(o, "params", ()) or ()) or {p.name for p in f.command.params}
            hit = sorted(applies & secret)
            if hit:
                out.append(f"op {o.id}: help shows the default of secret-named parameter {', '.join(hit)}")
    return out


def check_instruction(f: Any) -> None:
    """The instruction renderer's guard: refuse a spec whose messages or help would show a secret value."""
    problems = secret_echo(f)
    if problems:
        raise SecretEcho(problems)


# --- specgen: the message-template filter ----------------------------------------------------------------------------

REDACTED: dict[str, str] = {  # template id -> the same message without the value
    "above-bound": "the value is above the maximum of {bound}.",
    "at-most": "must be at most {bound}.",
    "below-bound": "the value is below the minimum of {bound}.",
    "at-least": "must be at least {bound}.",
    "no-match": "the value does not match the required pattern.",
    "bad-format": "the value is not in the expected format.",
}


def template_echoes(fields: dict[str, str]) -> bool:
    return bool(set(fields.values()) & ECHO_FIELDS)


def safe_template_options(options: list[dict[str, Any]], param_name: str) -> list[dict[str, Any]]:
    """A message-template slot's options for a parameter called ``param_name``. Unchanged unless the name is
    secret-named; then every option whose fields render the value is replaced, in place, by its redacted variant
    (id ``<id>-redacted``, the template without the value and without the value field). An echoing template with no
    redacted variant is dropped."""
    if not secret_name(param_name):
        return options
    out = []
    for o in options:
        tx, fields = o["value"]
        if not template_echoes(fields):
            out.append(o)
        elif o["id"] in REDACTED:
            red = REDACTED[o["id"]]
            kept = {k: v for k, v in fields.items() if v not in ECHO_FIELDS and "{" + k + "}" in red}
            out.append({"id": o["id"] + "-redacted", "text": red, "value": [red, kept]})
    return out
