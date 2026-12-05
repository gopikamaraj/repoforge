"""Redaction for everything the trace stores: tunnel URLs, bearer tokens, API keys and password-like values.

Applied when importing and when tracing live, before hashing, so a stored artefact never holds a secret.
Each call returns the redacted text and the number of replacements, which runs add up and report.
"""

from __future__ import annotations

import re
from typing import Any

MARK = "[redacted]"

# Order matters: whole URLs first, then header values, then key=value pairs, then bare key shapes.
_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"https?://[A-Za-z0-9.\-]*trycloudflare\.com[^\s\"'<>)]*", re.I), MARK),
    (re.compile(r"\b[A-Za-z0-9\-]+\.trycloudflare\.com\b", re.I), MARK),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-+/=]{8,}"), r"\1 " + MARK),
    (re.compile(r"(?i)(authorization|x-api-key|x-goog-api-key)(\"?\s*[:=]\s*\"?)[^\s\"',}]{6,}"), r"\1\2" + MARK),
    (re.compile(r"(?i)\b((?:[a-z0-9]+_)*(?:api_?key|apikey|secret|password|passwd|pwd|token|access_key|"
                r"secret_key|client_secret))(\"?\s*[:=]\s*\"?)(?!\[redacted\])([^\s\"',}]{6,})"), r"\1\2" + MARK),
    (re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{16,}"), MARK),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"), MARK),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), MARK),
    (re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}"), MARK),
]


_CODEISH = re.compile(r"^[A-Za-z_][A-Za-z_.\[\]()]*$")  # `token = ctx.token_normalize_func(...)` is code


def _numeric(m: re.Match[str]) -> bool:
    groups = [g for g in m.groups() if g is not None]
    if not groups:
        return False
    value = groups[-1]
    if value.replace(".", "").isdigit():  # "token: 1234" style counters are not secrets
        return True
    # key=value pairs only: a value with no digit that reads like a name or call is code, not a secret
    return len(groups) >= 3 and bool(_CODEISH.match(value))


def redact_text(text: str) -> tuple[str, int]:
    """The text with every secret-like value replaced by ``[redacted]``, and how many were replaced."""
    total = 0
    for pat, repl in _PATTERNS:
        def sub(m: re.Match[str], repl: str = repl) -> str:
            nonlocal total
            if _numeric(m):
                return m.group(0)
            total += 1
            return m.expand(repl)

        text = pat.sub(sub, text)
    return text, total


def redact_obj(obj: Any) -> tuple[Any, int]:
    """Redact every string inside a JSON-like value (keys included)."""
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        out, n = [], 0
        for x in obj:
            y, k = redact_obj(x)
            out.append(y)
            n += k
        return out, n
    if isinstance(obj, dict):
        d, n = {}, 0
        for key, v in obj.items():
            nk, k1 = redact_text(key) if isinstance(key, str) else (key, 0)
            nv, k2 = redact_obj(v)
            d[nk] = nv
            n += k1 + k2
        return d, n
    return obj, 0


SECRET_NAME = re.compile(r"(^|[\\/])(\.env(\..*)?|.*secret.*|.*credential.*|.*\.pem|.*\.key|.*password.*|id_rsa.*)$",
                         re.I)


def secret_named(path: str) -> bool:
    """True for a file whose name suggests it holds secrets; such files are never opened."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    if name == ".env.example":
        return True  # still never read: it documents secret names
    return bool(SECRET_NAME.search(name))
