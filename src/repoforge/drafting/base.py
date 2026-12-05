"""The drafter interface shared by every backend.

A ``DraftRequest`` is one role's prompt, built only from that role's allowlisted input fields.
A backend turns it into a ``Completion``. The chain (``drafting.chain``) adds retries, per-call
fallback, budget checks and the call record. Backends never decide acceptance: only verifier
evidence does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from repoforge.core.exceptions import EXIT_ENVIRONMENT, RepoForgeError


class DraftingError(RepoForgeError):
    code = "DRAFTING_FAILED"


class EndpointError(DraftingError):
    """The model endpoint is missing, unreachable or refuses us. Every model path stops with this one message: it is
    never counted as an invalid answer, a rejected idea or an empty result."""

    code = "MODEL_ENDPOINT_UNAVAILABLE"
    exit_code = EXIT_ENVIRONMENT

    @classmethod
    def because(cls, why: str, **details: Any) -> "EndpointError":
        return cls(endpoint_message(why), **details)


def endpoint_message(why: str) -> str:
    return (f"Model endpoint {why}. Check OLLAMA_BASE_URL and REPOFORGE_OLLAMA_MODEL (settings file: --env-file, else "
            "REPOFORGE_ENV_FILE, else .env in the repository root); 'repoforge config check' shows what is set.")


class BudgetExceededError(DraftingError):
    """A paid call was refused because it could cross the per-attempt or total cap."""

    code = "BUDGET_EXCEEDED"


class ContextOverflowError(DraftingError):
    """The prompt plus the output budget does not fit the backend's context window. Raised instead of
    letting the server truncate the prompt silently. Not an infrastructure failure: no fallback."""

    code = "CONTEXT_OVERFLOW"


class OutputInvalid(Exception):
    """The backend answered, but the output does not parse or does not match the role's schema."""


@dataclass(frozen=True)
class DraftRequest:
    role: str
    system: str
    prompt: str
    inputs: dict[str, Any]  # the allowlisted fields the prompt was built from (recorded)
    output_model: type[BaseModel] | None = None  # JSON output validated against this model, if set
    max_output_tokens: int = 8192
    candidate: int = 0  # best-of-N: 0 is the greedy draft; k > 0 samples with seed + k
    temperature: float = 0.0
    think: bool | None = None  # per-request thinking switch (Ollama); None keeps the backend's setting
    model: str | None = None  # per-request model override (Ollama); None keeps the backend's model
    think_cap_tokens: int | None = None  # Ollama: stop a thinking stream past this many (estimated) tokens
    num_ctx: int | None = None  # Ollama: per-request context window (e.g. a model capped below the default)

    @property
    def allowed_inputs(self) -> list[str]:
        return sorted(self.inputs)

    def json_schema(self) -> dict[str, Any] | None:
        return inline_refs(self.output_model.model_json_schema()) if self.output_model else None


def inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Replace ``$ref`` to ``$defs`` with the definitions themselves. Some structured-output
    implementations (Ollama's grammar conversion) handle a self-contained schema more reliably."""
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node and node["$ref"].startswith("#/$defs/"):
                return walk(defs[node["$ref"].split("/")[-1]])
            out = {k: walk(v) for k, v in node.items() if k != "$defs"}
            if "const" in out:  # a one-value enum is more widely supported than const
                out["enum"] = [out.pop("const")]
            return out
        if isinstance(node, list):
            return [walk(x) for x in node]
        return node

    return walk(schema)


@dataclass
class Completion:
    text: str
    backend: str
    model_requested: str
    model_reported: str | None
    tokens_in: int | None
    tokens_out: int | None
    seconds: float
    model_digest: str | None = None
    cost_usd: float = 0.0
    cost_basis: str = "free (local)"
    options: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)  # backend-specific facts (stream stats, stop reason)


class Backend(Protocol):
    name: str
    paid: bool
    timeout_s: float

    def complete(self, req: DraftRequest, *, seed: int) -> Completion: ...

    def max_cost_usd(self, req: DraftRequest) -> float:
        """Upper bound for the call's cost, used before the call to enforce the budget."""
        ...


def parse_output(req: DraftRequest, text: str) -> BaseModel | None:
    """Validate a JSON response against the role's model. Raises OutputInvalid.

    An empty answer is invalid for every role, e.g. a thinking model that spent the whole output
    budget thinking (done_reason "length").
    """
    if not text.strip():
        raise OutputInvalid("empty response")
    if req.output_model is None:
        return None
    body = text.strip()
    if body.startswith("```"):  # tolerate a fenced block; the raw text is recorded either way
        body = body.split("\n", 1)[1] if "\n" in body else ""
        body = body.rsplit("```", 1)[0]
    try:
        return req.output_model.model_validate_json(body)
    except ValidationError as exc:
        raise OutputInvalid(str(exc)[:2000]) from None


def estimate_tokens(text: str) -> int:
    """Conservative token estimate (about 3 characters per token) for pre-call budget checks."""
    return len(text) // 3 + 1
