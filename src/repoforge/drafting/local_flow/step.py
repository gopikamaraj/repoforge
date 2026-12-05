"""The loop every model step of the local flow runs (STEP3B §1).

1. Build a short prompt from an allowlisted set of fields (one task, one worked example, the facts).
2. Call the model with JSON-schema structured output; temperature 0 on the first try.
3. Validate in code: the schema, then the step's own checks.
4. On failure, retry with the exact error appended (up to ``tries``; tries 2+ at temperature 0.4).
5. Best-of-N: N candidates (candidate k > 0 samples at 0.7 with seed + k), every one checked; the best
   passing candidate by a deterministic score is kept.
6. Every call is recorded by the drafter (prompt file, hash, allowlist, response, tokens, context use,
   think, model, duration) and every check outcome is appended to ``<attempt>/steps.jsonl``.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from repoforge.drafting.base import DraftingError, DraftRequest, EndpointError
from repoforge.drafting.chain import Drafter
from repoforge.stepper import gate as _gate

PROMPTS = Path(__file__).resolve().parents[2] / "prompts" / "local"

# Step -> the only prompt fields it may see. A field outside its allowlist is a programming error.
ALLOW: dict[str, tuple[str, ...]] = {
    "B-idea": ("brief", "anchors", "api_facts", "existing_tasks", "example", "error"),
    "C1-api": ("idea", "anchors", "api_facts", "example", "error"),
    "C2-rules": ("idea", "api", "brief", "example", "error"),
    "C3-cases": ("idea", "api", "rules", "rule", "required_kinds", "api_facts", "style_examples", "example", "error"),
    "C3-guards": ("idea", "api", "changed", "api_facts", "style_examples", "example", "error"),
    "C3-gap": ("idea", "api", "rule", "existing_cases", "api_facts", "example", "error"),
    # Step 3c structured cases (C3a pattern, C3b values); the model never writes the expected Python itself
    "C3a-pattern": ("idea", "api", "rules", "rule", "api_facts", "style_examples", "example", "error"),
    "C3b-values": ("idea", "api", "rules", "rule", "pattern", "required_kinds", "api_facts", "example", "error"),
    "C3b-one": ("idea", "api", "rule", "pattern", "kind", "problem", "existing_cases", "api_facts", "example", "error"),
    "C3b-fill": ("rule", "pattern", "inputs", "example", "error"),
    "D-reference": ("api", "rules", "public_cases", "anchor_source", "api_facts", "previous", "feedback", "error"),
    "D-body": ("api", "rules", "public_cases", "skeleton", "anchor_source", "api_facts", "previous", "feedback", "error"),
    "E1-setup": ("case", "failure", "api_facts", "error"),
    "E3-arbitrate": ("rule", "case", "expected", "actual", "error"),
    "F1-wrong": ("rule", "other_rules", "reference_source", "error"),
}
TEMPERATURE_RETRY = 0.4
TEMPERATURE_SAMPLE = 0.7
# a timeout or tunnel error says nothing about the answer: wait and send the same request again,
# without spending one of the step's tries (the Ollama server is shared and may be busy)
INFRA_WAITS_S = (30, 90)


def load_prompt(step: str, pkg: str = "pkg") -> str:
    """The step's system prompt; ``{pkg}`` stands for the target package's import name."""
    return (PROMPTS / f"{step}.md").read_text(encoding="utf-8").strip().replace("{pkg}", pkg)


def render_fields(step: str, fields: dict[str, Any]) -> str:
    allowed = ALLOW[step]
    unknown = set(fields) - set(allowed)
    if unknown:
        raise ValueError(f"step {step} may not see {sorted(unknown)}")
    parts = []
    for name in allowed:
        value = fields.get(name)
        if value is None or value == "" or value == []:
            continue
        text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
        parts.append(f"<{name}>\n{text}\n</{name}>")
    parts.append("Answer with one JSON object that matches the response schema. Nothing else.")
    return "\n\n".join(parts)


@dataclass
class Try:
    parsed: Any | None
    problems: list[str]
    call: dict[str, Any] | None


@dataclass
class StepResult:
    step: str
    ok: bool
    value: Any | None = None
    score: tuple[Any, ...] | None = None
    passing: list[tuple[Any, tuple[Any, ...]]] = field(default_factory=list)  # all passing candidates, scored
    error: str = ""
    calls: int = 0


@dataclass
class StepRunner:
    drafter: Drafter
    attempt_id: str
    log_path: Path
    code_model: str | None = None  # model for code-writing steps (D, F); None = the backend's model
    pkg: str = "pkg"  # the target package's import name, put into the prompts
    sleep: Callable[[float], None] = time.sleep
    # Step 3c Stage 4 (defaults keep Step 3b behaviour): first-try temperature of thinking steps, and a
    # thinking-token cap after which the stream stops and the step retries without thinking
    think_temperature: float = 0.0
    think_cap_tokens: int | None = None
    code_num_ctx: int | None = None  # num_ctx for the code steps' model (a coding model may cap lower)
    _outage: Any = None  # the last call's EndpointError, if it ended in one
    think_steps: tuple[str, ...] = ("B-idea", "C2-rules")
    max_tokens: dict[str, int] = field(default_factory=lambda: {
        "B-idea": 12000, "C1-api": 2000, "C2-rules": 12000, "C3-cases": 6000, "C3-guards": 4000, "C3-gap": 2000, "C3a-pattern": 2000, "C3b-values": 4000, "C3b-one": 1500, "C3b-fill": 1500,
        "D-reference": 12000, "D-body": 8000, "E1-setup": 1500, "E3-arbitrate": 1500, "F1-wrong": 6000})

    CODE_STEPS = ("D-reference", "D-body", "F1-wrong")

    def _log(self, entry: dict[str, Any]) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False, default=str) + "\n")
        _gate.substep("model-try", entry)  # a debug session shows each try as a sub-step (no-op otherwise)

    def call(self, step: str, fields: dict[str, Any], output: type[BaseModel], *, candidate: int = 0,
             temperature: float = 0.0, error: str | None = None,
             think: bool | None = None) -> tuple[Any | None, str | None, dict[str, Any]]:
        """One model call. Returns (parsed or None, error text or None, call summary). ``think`` None means
        the step's default (on only for ``think_steps``). Infrastructure failures are re-sent after a pause
        (``INFRA_WAITS_S``) and logged as ``infra_retry`` entries; they do not count as tries."""
        for wait in (*INFRA_WAITS_S, None):
            parsed, err, summary = self._call_once(step, fields, output, candidate=candidate,
                                                   temperature=temperature, error=error, think=think)
            if wait is None and self._outage is not None:
                raise self._outage  # still down after every pause: stop the run, do not reject the idea
            if wait is None or not err or "infrastructure:" not in err:
                return parsed, err, summary
            self._log({**summary, "infra_retry": True, "ok": False, "problems": [err], "wait_s": wait})
            self.sleep(wait)
        raise AssertionError("unreachable")

    def _call_once(self, step: str, fields: dict[str, Any], output: type[BaseModel], *, candidate: int,
                   temperature: float, error: str | None,
                   think: bool | None) -> tuple[Any | None, str | None, dict[str, Any]]:
        system = load_prompt(step, self.pkg)
        prompt = render_fields(step, {**fields, "error": error})
        think = (step in self.think_steps) if think is None else think
        req = DraftRequest(role=step, system=system, prompt=prompt, inputs={**fields, "error": error},
                           output_model=output, max_output_tokens=self.max_tokens.get(step, 6000), candidate=candidate,
                           temperature=temperature, think=think,
                           model=self.code_model if step in self.CODE_STEPS else None,
                           think_cap_tokens=self.think_cap_tokens if think else None,
                           num_ctx=self.code_num_ctx if step in self.CODE_STEPS else None)
        n_before = len(self.drafter.calls)
        t0 = time.monotonic()
        self._outage = None
        try:
            res = self.drafter.call(self.attempt_id, req)
            parsed, err = res.parsed, None
        except DraftingError as exc:
            if exc.code == "CONTEXT_OVERFLOW":
                raise  # fail loudly; never retry a prompt that does not fit
            self._outage = exc if isinstance(exc, EndpointError) else None
            failures = exc.details.get("failures") or [exc.message]
            parsed, err = None, str(failures[-1])
        summary = dict(self.drafter.calls[-1]) if len(self.drafter.calls) > n_before else {}
        summary.update(step=step, think=think, temperature=temperature, candidate=candidate,
                       wall_s=round(time.monotonic() - t0, 2))
        return parsed, err, summary

    def run(self, step: str, fields: dict[str, Any], output: type[BaseModel],
            check: Callable[[Any], list[str]], *, best_of: int = 1, tries: int = 3,
            score: Callable[[Any], tuple[Any, ...]] | None = None, gap: str = "") -> StepResult:
        """Run the loop. ``check`` returns problems (empty = pass); ``score`` ranks passing candidates
        (lower is better; ties keep the earlier candidate)."""
        result = StepResult(step=step, ok=False)
        last_error = ""
        for k in range(best_of):
            error: str | None = None
            think: bool | None = None
            for t in range(1, tries + 1):
                temperature = 0.0 if (k == 0 and t == 1) else (TEMPERATURE_SAMPLE if t == 1 else TEMPERATURE_RETRY)
                if k == 0 and t == 1 and step in self.think_steps and think is not False:
                    temperature = self.think_temperature  # 0.0 (Step 3b) or e.g. 0.2: greedy thinking can loop
                parsed, err, summary = self.call(step, fields, output, candidate=k, temperature=temperature, error=error,
                                                 think=think)
                result.calls += 1
                problems = [err] if err else check(parsed)
                runaway = bool(err and summary.get("think")
                               and (summary.get("think_capped")
                                    or int(summary.get("tokens_out") or 0) >= self.max_tokens.get(step, 6000)))
                self._log({**summary, "gap": gap, "try": t, "ok": not problems, "problems": problems[:8],
                           **({"think_runaway": True} if runaway else {})})
                if runaway:
                    # the thinking used the whole output budget (seen: a repetition loop at temperature 0) and
                    # left no answer; retry this candidate without thinking rather than loop again
                    think = False
                if not problems:
                    result.passing.append((parsed, score(parsed) if score else (k,)))
                    break
                error = ("Your previous answer was rejected by automatic checks. Fix exactly these problems and "
                         "answer again:\n" + "\n".join(f"- {p}" for p in problems[:8]))
                last_error = "; ".join(problems[:4])
        if result.passing:
            best = min(enumerate(result.passing), key=lambda ip: (ip[1][1], ip[0]))[1]
            result.ok, result.value, result.score = True, best[0], best[1]
        else:
            result.error = last_error
        return result
