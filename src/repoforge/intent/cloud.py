"""The cloud chooser for set B: Anthropic or Gemini, picked by which key is in the environment or by ``--provider``.

Same contract as the local chooser. The prompt offers only ids from lists code made; the call uses temperature 0 and
a JSON schema; an answer that does not fit the schema is rejected here and one that picks an id code does not accept
is rejected by the gates; every call is appended to ``cloud-calls.jsonl`` in the run's decision log (provider, model,
prompt hash, answer, tokens). ``--replay`` answers from that log and needs no key. A key is read only through the
settings loader, never printed, logged or written.

The release packages were not built with this chooser; a run that uses it records every call it made.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.drafting import http
from repoforge.drafting import settings as S
from repoforge.intent.chooser import parse
from repoforge.irloop import common as K
from repoforge.irloop import llm

ORDER = ("anthropic", "gemini")                                  # the order a keyed run tries them in
KEY_FIELD = {"anthropic": "anthropic_api_key", "gemini": "gemini_api_key"}
MODEL_FIELD = {"anthropic": "repoforge_anthropic_model", "gemini": "repoforge_gemini_model"}
KEY_NAME = {"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}
MODEL_NAME = {"anthropic": "REPOFORGE_ANTHROPIC_MODEL", "gemini": "REPOFORGE_GEMINI_MODEL"}
# Used when the model variable is not set. The Gemini id is the one DISCLOSURE.md records for development drafting.
DEFAULT_MODEL = {"anthropic": "claude-haiku-5-5", "gemini": "gemini-3.8-flash"}
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_TOKENS = {"anthropic": 1000, "gemini": 4096}                 # Gemini counts its thinking in the same budget
LAST: dict[str, Any] = {}                                         # provider and model of the latest call (for the record)


def keyed(s: Any) -> list[str]:
    """The providers that have a key (presence only)."""
    return [n for n in ORDER if getattr(s, KEY_FIELD[n], None) is not None]


def provider(prefer: str | None = None) -> tuple[str | None, Any]:
    """(the provider to call, settings). ``prefer`` names one; otherwise the first keyed provider. None if no key."""
    if prefer is not None and prefer not in ORDER:
        raise SystemExit(f"--provider must be one of {', '.join(ORDER)}")
    s = S.load_settings(env_file=llm.env_file()).settings
    have = keyed(s)
    if prefer is not None:
        return (prefer if prefer in have else None), s
    return (have[0] if have else None), s


def available(prefer: str | None = None) -> bool:
    return provider(prefer)[0] is not None


def model_of(name: str, s: Any) -> str:
    return (getattr(s, MODEL_FIELD[name], None) or DEFAULT_MODEL[name]).removeprefix("models/")


def conforms(value: Any, schema: dict[str, Any], path: str = "answer") -> list[str]:
    """Why ``value`` does not fit the (small) JSON schema the chooser sends: object, array, enum, required."""
    if "enum" in schema and value not in schema["enum"]:
        return [f"{path}: {value!r} is not one of the offered ids"]
    kind = schema.get("type")
    out: list[str] = []
    if kind == "object":
        if not isinstance(value, dict):
            return [f"{path}: not an object"]
        for k in schema.get("required", []):
            if k not in value:
                out.append(f"{path}.{k}: missing")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            out += [f"{path}.{k}: not allowed" for k in value if k not in props]
        for k, sub in props.items():
            if k in value:
                out += conforms(value[k], sub, f"{path}.{k}")
    elif kind == "array":
        if not isinstance(value, list):
            return [f"{path}: not a list"]
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 10**6):
            out.append(f"{path}: {len(value)} items is outside the allowed count")
        for i, item in enumerate(value):
            out += conforms(item, schema.get("items", {}), f"{path}[{i}]")
    return out


def call(name: str, s: Any, system: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
    """One request to the provider: temperature 0, the schema forced. Returns text, reported model and token counts."""
    model = model_of(name, s)
    if name == "anthropic":
        key = s.anthropic_api_key.get_secret_value()
        body = {"model": model, "max_tokens": MAX_TOKENS[name], "temperature": 0, "system": system,
                "messages": [{"role": "user", "content": prompt}],
                "tools": [{"name": "submit", "description": "Submit the chosen feature.", "input_schema": schema}],
                "tool_choice": {"type": "tool", "name": "submit"}}
        r = http.request_json("POST", ANTHROPIC_URL, body=body, timeout=s.repoforge_anthropic_timeout_s,
                              headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION})
        data = r.data or {}
        uses = [b for b in data.get("content") or [] if b.get("type") == "tool_use"]
        usage = data.get("usage") or {}
        return {"text": json.dumps(uses[0].get("input"), ensure_ascii=False) if uses else "", "model": data.get("model"),
                "requested": model, "tokens_in": usage.get("input_tokens"), "tokens_out": usage.get("output_tokens")}
    key = s.gemini_api_key.get_secret_value()
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": MAX_TOKENS[name],
                                 "responseMimeType": "application/json", "responseJsonSchema": schema}}
    r = http.request_json("POST", f"{GEMINI_URL}/{model}:generateContent", headers={"x-goog-api-key": key}, body=body,
                          timeout=s.repoforge_gemini_timeout_s)
    data = r.data or {}
    cands = data.get("candidates") or []
    text = "".join(p.get("text", "") for p in ((cands[0].get("content") or {}).get("parts") or [])) if cands else ""
    usage = data.get("usageMetadata") or {}
    return {"text": text, "model": data.get("modelVersion"), "requested": model, "tokens_in": usage.get("promptTokenCount"),
            "tokens_out": (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0)}


def ask(log_dir: Path, role: str, system: str, prompt: str, schema: dict[str, Any], replay: bool = False,
        prefer: str | None = None) -> Any:
    """The chooser's answer (parsed JSON, or None when it is not valid JSON of the schema). Logged; replayable."""
    path = log_dir / "cloud-calls.jsonl"
    sha = K.sha(json.dumps([system, prompt, schema], sort_keys=True))
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["sha"] == sha:
                LAST.update(provider=row["provider"], model=row.get("model") or row.get("model_requested"))
                return None if row.get("invalid") else parse(row["text"])
    if replay:
        raise llm.NotInLog(f"no logged cloud answer for {role}")
    name, s = provider(prefer)
    if name is None:
        raise SystemExit("no cloud key: set " + (KEY_NAME[prefer] if prefer else " or ".join(KEY_NAME.values())))
    got = call(name, s, system, prompt, schema)
    answer = parse(got["text"])
    invalid = conforms(answer, schema) if answer is not None else ["not valid JSON"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"sha": sha, "role": role, "provider": name, "model": got["model"],
                             "model_requested": got["requested"], "temperature": 0, "tokens_in": got["tokens_in"],
                             "tokens_out": got["tokens_out"], "text": got["text"], "invalid": invalid},
                            sort_keys=True) + "\n")
    LAST.update(provider=name, model=got["model"] or got["requested"])
    return None if invalid else answer
