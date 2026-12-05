"""The optional cloud chooser: only behind ``--allow-cloud`` and only when the settings loader finds a key in the
file ``REPOFORGE_ENV_FILE`` names. Same prompt, same schema, every answer logged and replayable. The key is never
read here, printed or written."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.drafting import settings as S
from repoforge.drafting.base import DraftRequest
from repoforge.intent.chooser import parse
from repoforge.irloop import common as K
from repoforge.irloop import llm

PROVIDERS = (("anthropic", "anthropic_api_key"), ("gemini", "gemini_api_key"))


def provider() -> tuple[str | None, Any]:
    """(provider with a key, its settings), or (None, settings). Only presence is looked at."""
    s = S.load_settings(env_file=llm.env_file()).settings
    name = next((n for n, field in PROVIDERS if getattr(s, field, None) is not None), None)
    return name, s


def ask(log_dir: Path, role: str, system: str, prompt: str, schema: dict[str, Any], replay: bool = False) -> Any:
    from dataclasses import dataclass

    from repoforge.drafting import backends as B

    path = log_dir / "cloud-calls.jsonl"
    sha = K.sha(json.dumps([system, prompt, schema], sort_keys=True))
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["sha"] == sha:
                return parse(row["text"])
    if replay:
        raise llm.NotInLog(f"no logged cloud answer for {role}")
    name, s = provider()
    if name is None:
        return None

    @dataclass(frozen=True)
    class SchemaRequest(DraftRequest):
        schema: Any = None

        def json_schema(self) -> Any:
            return self.schema

    backend = B.make_backend(name, s.model_copy(update={"repoforge_allow_paid_backends": True}))
    got = backend.complete(SchemaRequest(role=role, system=system, prompt=prompt, inputs={}, max_output_tokens=2000,
                                         temperature=0.0, think=False, schema=schema), seed=llm.SEED)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"sha": sha, "role": role, "provider": name, "model": got.model_reported,
                             "tokens_in": got.tokens_in, "tokens_out": got.tokens_out, "text": got.text},
                            sort_keys=True) + "\n")
    return parse(got.text)
