"""Drafting settings from CLI flags, the environment and ``.env``.

Precedence, highest first: CLI flag > real environment variable > ``.env`` > default
(pydantic-settings: init kwargs > env > dotenv > field default).

Secrets (API keys, the Cloudflare Access pair, and the Ollama tunnel URL, which is effectively a
credential) are ``SecretStr``: their repr is masked, and nothing in RepoForge prints them. Use
``repoforge.drafting.redact.Redactor`` for any text that might contain one.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from repoforge.core.exceptions import RepoForgeError

BackendName = Literal["ollama", "gemini", "anthropic", "claude-cli", "replay"]
BACKENDS: tuple[str, ...] = ("ollama", "gemini", "anthropic", "claude-cli", "replay")
# Billed per token. Refused unless REPOFORGE_ALLOW_PAID_BACKENDS is true (the user's explicit approval).
PAID_BACKENDS: frozenset[str] = frozenset({"gemini", "anthropic"})
ROLES: tuple[str, ...] = ("spec", "tests", "implement", "adversary")
DEFAULT_ENV_FILE = Path(".env")
ENV_FILE_VAR = "REPOFORGE_ENV_FILE"
DEFAULT_MODEL_VAR = "REPOFORGE_DEFAULT_MODEL"
REPO_ROOT = Path(__file__).resolve().parents[3]


class DraftingConfigError(RepoForgeError):
    code = "DRAFTING_CONFIG_INVALID"
    exit_code = 3


class DraftingSettings(BaseSettings):
    """Every key of ``.env.example``. Field names are the environment variable names (case-insensitive)."""

    model_config = SettingsConfigDict(
        env_file=DEFAULT_ENV_FILE, env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True,
        case_sensitive=False,
    )

    repoforge_drafter: str = "ollama"
    # Per-role chains override REPOFORGE_DRAFTER for that role (e.g. spec on claude-cli, tests on
    # ollama with claude-cli as fallback).
    repoforge_drafter_spec: str | None = None
    repoforge_drafter_tests: str | None = None
    repoforge_drafter_implement: str | None = None
    repoforge_drafter_adversary: str | None = None
    # Hard switch for per-token-billed backends (gemini, anthropic): off unless the user approves.
    repoforge_allow_paid_backends: bool = False

    ollama_base_url: SecretStr | None = None
    repoforge_ollama_model: str | None = None
    ollama_cf_access_client_id: SecretStr | None = None
    ollama_cf_access_client_secret: SecretStr | None = None
    # Optional second Ollama server, used when the first is busy with another client's model or fails
    # with an infrastructure error. It must already have the model; nothing is ever pulled.
    ollama_base_url2: SecretStr | None = None
    ollama_cf_access_client_id2: SecretStr | None = None
    ollama_cf_access_client_secret2: SecretStr | None = None
    # the model to use on the second server (it may not have the first server's model)
    repoforge_ollama_model2: str | None = None
    repoforge_ollama_timeout_s: float = Field(default=600.0, gt=0)  # read timeout between streamed chunks
    repoforge_ollama_max_call_s: float = Field(default=1800.0, gt=0)  # wall-clock cap for one call
    # Ollama's runtime context window. Its default is far smaller than a model's trained context and
    # silently truncates long prompts, so it is always sent explicitly, and a call whose prompt plus
    # output budget could exceed it fails loudly (ContextOverflowError) instead of being truncated.
    # 65536 kept gemma4:26b fully in VRAM on the Step 3 server (docs/evidence/step3/smoke/).
    repoforge_ollama_num_ctx: int = Field(default=65536, ge=2048)
    # Thinking models (e.g. gemma4) think by default and can spend the whole output budget on it,
    # returning an empty answer (Step 3 smoke test). Sent as Ollama's `think`; unset sends nothing.
    repoforge_ollama_think: bool | None = False
    # Ollama keep_alive sent on every request (e.g. '30m'); unset sends nothing (the server's default).
    # The GPU server is shared: never -1.
    repoforge_ollama_keep_alive: str | None = None

    gemini_api_key: SecretStr | None = None
    repoforge_gemini_model: str | None = None
    repoforge_gemini_timeout_s: float = Field(default=300.0, gt=0)
    # Gemini's output limit includes thinking tokens (official thinking guide, read 2026-11-25), and
    # gemini-3.8-flash thinks at "medium" by default. Without headroom a role's answer is cut off
    # (finish_reason MAX_TOKENS, Step 3 run 3). Added to every role's output budget, and to the
    # worst-case cost used by the budget check.
    repoforge_gemini_thinking_allowance_tokens: int = Field(default=24000, ge=0, le=60000)
    # USD per million tokens. Gemini does not report cost, so the budget needs a price; with none set,
    # paid calls are refused. Record where the price came from.
    repoforge_gemini_price_in_per_mtok: float | None = Field(default=None, ge=0)
    repoforge_gemini_price_out_per_mtok: float | None = Field(default=None, ge=0)
    repoforge_gemini_price_source: str | None = None

    anthropic_api_key: SecretStr | None = None
    repoforge_anthropic_model: str | None = None
    repoforge_anthropic_timeout_s: float = Field(default=300.0, gt=0)
    repoforge_anthropic_price_in_per_mtok: float | None = Field(default=None, ge=0)
    repoforge_anthropic_price_out_per_mtok: float | None = Field(default=None, ge=0)
    repoforge_anthropic_price_source: str | None = None

    # Best-of-N for roles drafted by a local (free) backend: up to N candidates per first draft, each
    # checked locally by code; the best is kept (generation stops early at a candidate that passes
    # every check). Candidate 1 is greedy (temperature 0); the others sample at this temperature with
    # seed + k. 1 turns it off. Paid backends always draft one candidate.
    repoforge_local_best_of: int = Field(default=3, ge=1, le=8)
    repoforge_local_sample_temperature: float = Field(default=0.7, ge=0, le=2)
    # Local flow (STEP3B): Ollama model for the code-writing steps (D reference, F wrong patches);
    # unset uses REPOFORGE_OLLAMA_MODEL for every step.
    repoforge_local_code_model: str | None = None

    # Headless Claude Code (`claude -p --output-format json`), on the user's subscription: no
    # per-token billing. Its reported cost is recorded as notional and never counted as spend.
    repoforge_claude_cli_path: str = "claude"
    repoforge_claude_cli_model: str = "opus"
    repoforge_claude_cli_timeout_s: float = Field(default=900.0, gt=0)
    repoforge_claude_cli_effort: str | None = None

    repoforge_budget_total_usd: float = Field(default=10.0, ge=0)
    repoforge_budget_per_attempt_usd: float = Field(default=1.0, ge=0)

    @field_validator("repoforge_drafter", "repoforge_drafter_spec", "repoforge_drafter_tests",
                     "repoforge_drafter_implement", "repoforge_drafter_adversary")
    @classmethod
    def _chain_names(cls, value: str | None) -> str | None:
        if value is not None:
            parse_chain(value)
        return value

    @property
    def chain(self) -> tuple[str, ...]:
        return parse_chain(self.repoforge_drafter)

    def chain_for(self, role: str) -> tuple[str, ...]:
        override = getattr(self, f"repoforge_drafter_{role}", None)
        return parse_chain(override) if override else self.chain

    @property
    def role_chains(self) -> dict[str, tuple[str, ...]]:
        return {r: self.chain_for(r) for r in ROLES}

    def model_for(self, backend: str) -> str | None:
        return {"ollama": self.repoforge_ollama_model, "gemini": self.repoforge_gemini_model,
                "anthropic": self.repoforge_anthropic_model, "claude-cli": self.repoforge_claude_cli_model}.get(backend)

    def timeout_for(self, backend: str) -> float:
        return {"ollama": self.repoforge_ollama_timeout_s, "gemini": self.repoforge_gemini_timeout_s,
                "anthropic": self.repoforge_anthropic_timeout_s,
                "claude-cli": self.repoforge_claude_cli_timeout_s}.get(backend, 0.0)

    def price_for(self, backend: str) -> tuple[float, float, str] | None:
        """(USD per Mtok in, USD per Mtok out, source) for a paid backend, or None if not configured."""
        if backend not in PAID_BACKENDS:
            return None
        pin = getattr(self, f"repoforge_{backend}_price_in_per_mtok")
        pout = getattr(self, f"repoforge_{backend}_price_out_per_mtok")
        if pin is None or pout is None:
            return None
        return pin, pout, getattr(self, f"repoforge_{backend}_price_source") or "not stated"

    def secret_values(self) -> dict[str, str]:
        """Name -> secret value, for redaction only. Never print the result."""
        out: dict[str, str] = {}
        for name in ("ollama_base_url", "ollama_cf_access_client_id", "ollama_cf_access_client_secret",
                     "ollama_base_url2", "ollama_cf_access_client_id2", "ollama_cf_access_client_secret2",
                     "gemini_api_key", "anthropic_api_key"):
            value = getattr(self, name)
            if value is not None and value.get_secret_value():
                out[name.upper()] = value.get_secret_value()
        return out


def parse_chain(value: str) -> tuple[str, ...]:
    names = tuple(n.strip().lower() for n in value.split(",") if n.strip())
    if not names:
        raise DraftingConfigError("REPOFORGE_DRAFTER / --drafter is empty", known=list(BACKENDS))
    unknown = [n for n in names if n not in BACKENDS]
    if unknown:
        raise DraftingConfigError("Unknown drafter backend", unknown=unknown, known=list(BACKENDS))
    if len(set(names)) != len(names):
        raise DraftingConfigError("A backend is listed twice in the drafter chain", chain=list(names))
    return names


# CLI flag -> settings field
CLI_FIELDS = {
    "drafter": "repoforge_drafter",
    "model_ollama": "repoforge_ollama_model",
    "model_gemini": "repoforge_gemini_model",
    "model_anthropic": "repoforge_anthropic_model",
    "budget": "repoforge_budget_total_usd",
    "budget_per_attempt": "repoforge_budget_per_attempt_usd",
}


@dataclass(frozen=True)
class LoadedSettings:
    settings: DraftingSettings
    env_file: Path
    env_file_found: bool
    sources: dict[str, str]  # field -> "cli" | "environment" | ".env" | "default"


def env_file_path(explicit: Path | str | None = None) -> Path:
    """The one settings file every model path reads: ``--env-file``, then ``REPOFORGE_ENV_FILE``, then ``.env`` in
    the repository root. A path that does not exist means environment variables only."""
    return Path(explicit or os.environ.get(ENV_FILE_VAR) or REPO_ROOT / ".env")


def use_env_file(explicit: Path | str) -> None:
    """Make an ``--env-file`` the settings file of this process and the ones it starts (specgen sessions, the
    ladder, the world engine take no path of their own)."""
    os.environ[ENV_FILE_VAR] = str(Path(explicit).resolve())
    os.environ.pop("REPOFORGE_WORLD_ENV_FILE", None)


def default_model() -> str:
    """The model label used where no backend is configured (test mode, replays): ``REPOFORGE_DEFAULT_MODEL``.
    Live calls use ``REPOFORGE_OLLAMA_MODEL``."""
    return os.environ.get(DEFAULT_MODEL_VAR) or "gemma4:26b"


def load_settings(cli: dict[str, Any] | None = None, env_file: Path | str | None = None) -> LoadedSettings:
    """Load settings with the documented precedence and record where each one came from (names only)."""
    env_file = env_file_path(env_file)
    overrides = {CLI_FIELDS[k]: v for k, v in (cli or {}).items() if v is not None}
    try:
        settings = DraftingSettings(_env_file=env_file if env_file.is_file() else None, **overrides)
    except ValueError as exc:  # pydantic ValidationError; messages never include secret values for SecretStr
        raise DraftingConfigError("Drafting settings are invalid", errors=str(exc).splitlines()[:12]) from None
    file_keys = {k.lower() for k, v in dotenv_values(env_file).items() if v} if env_file.is_file() else set()
    env_keys = {k.lower() for k, v in os.environ.items() if v}
    sources: dict[str, str] = {}
    for name in DraftingSettings.model_fields:
        if name in overrides:
            sources[name] = "cli"
        elif name in env_keys:
            sources[name] = "environment"
        elif name in file_keys:
            sources[name] = ".env"
        else:
            sources[name] = "default"
    return LoadedSettings(settings=settings, env_file=env_file, env_file_found=env_file.is_file(), sources=sources)
