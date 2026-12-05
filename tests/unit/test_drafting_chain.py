"""Drafter chain: per-call fallback rules, budget enforcement, records, byte-for-byte replay (§1.1)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

from repoforge.drafting import http
from repoforge.drafting.backends import ReplayBackend
from repoforge.drafting.base import BudgetExceededError, Completion, DraftRequest, DraftingError
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor


class Out(BaseModel):
    value: int


class Fake:
    def __init__(self, name: str, script: list[object], paid: bool = False, cost: float = 0.0) -> None:
        self.name, self.paid, self.timeout_s = name, paid, 1.0
        self.script = list(script)
        self.cost = cost
        self.seen = 0

    def max_cost_usd(self, req: DraftRequest) -> float:
        return self.cost

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        self.seen += 1
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return Completion(text=str(step), backend=self.name, model_requested="m", model_reported="m-1",
                          tokens_in=10, tokens_out=5, seconds=0.01, cost_usd=self.cost)


def req(role: str = "spec") -> DraftRequest:
    return DraftRequest(role=role, system="sys", prompt=f"prompt for {role}", inputs={"brief": {"cell": 1}},
                        output_model=Out)


def drafter(tmp_path: Path, backends: list, run: str = "r1", total: float = 10, per: float = 1) -> Drafter:
    return Drafter(backends, tmp_path / "drafts", run, budget=Budget(total, per), redactor=Redactor({}), seed=7)


def test_first_backend_success_no_fallback(tmp_path: Path) -> None:
    d = drafter(tmp_path, [Fake("ollama", ['{"value": 3}'])])
    r = d.call("a01", req())
    assert r.parsed == Out(value=3) and not r.fallback
    assert (tmp_path / "drafts/r1/a01/spec-1.json").is_file()
    assert (tmp_path / "drafts/r1/a01/spec-1.prompt.txt").is_file()


def test_infra_error_retries_once_then_falls_back(tmp_path: Path) -> None:
    first = Fake("ollama", [http.InfraError("HTTP 524 (Cloudflare tunnel error)", status=524),
                            http.InfraError("timed out")])
    second = Fake("gemini", ['{"value": 1}'], paid=True, cost=0.01)
    d = drafter(tmp_path, [first, second])
    r = d.call("a01", req())
    assert first.seen == 2 and second.seen == 1
    assert r.fallback and "524" in (r.fallback_reason or "")
    assert [c["status"] for c in d.calls] == ["infra_error", "infra_error", "ok"]
    assert d.budget.spent_total == pytest.approx(0.01)


def test_invalid_output_retries_then_falls_back(tmp_path: Path) -> None:
    first = Fake("ollama", ["not json", '{"value": "x"}'])
    second = Fake("gemini", ['{"value": 2}'], paid=True)
    r = drafter(tmp_path, [first, second]).call("a01", req())
    assert r.parsed == Out(value=2) and r.fallback and "schema" in (r.fallback_reason or "")


def test_invalid_output_recovered_by_retry_on_same_backend(tmp_path: Path) -> None:
    first = Fake("ollama", ["oops", '{"value": 5}'])
    second = Fake("gemini", [], paid=True)
    r = drafter(tmp_path, [first, second]).call("a01", req())
    assert r.parsed == Out(value=5) and not r.fallback and second.seen == 0


def test_client_error_stops_the_chain(tmp_path: Path) -> None:
    first = Fake("ollama", [http.ClientError("HTTP 403", status=403)])
    second = Fake("gemini", ['{"value": 2}'], paid=True)
    with pytest.raises(DraftingError):
        drafter(tmp_path, [first, second]).call("a01", req())
    assert second.seen == 0


def test_budget_refuses_paid_call_that_could_cross_a_cap(tmp_path: Path) -> None:
    paid = Fake("gemini", ['{"value": 1}', '{"value": 1}'], paid=True, cost=0.6)
    d = drafter(tmp_path, [paid], per=1.0)
    d.call("a01", req())
    with pytest.raises(BudgetExceededError):
        d.call("a01", req())  # 0.6 spent + up to 0.6 > 1.00 per attempt
    assert paid.seen == 1 and d.budget.refusals
    d.call("a02", req())  # a fresh attempt has its own cap
    with pytest.raises(BudgetExceededError):
        drafter(tmp_path, [Fake("gemini", [], paid=True, cost=0.2)], run="r2", total=0.1).call("a01", req())


def test_records_are_redacted(tmp_path: Path) -> None:
    d = Drafter([Fake("ollama", [http.InfraError("unreachable https://secret-host.example/api/chat"),
                                 '{"value": 1}'])], tmp_path / "drafts", "r1", budget=Budget(1, 1),
                redactor=Redactor({"OLLAMA_BASE_URL": "https://secret-host.example"}))
    d.call("a01", req())
    text = (tmp_path / "drafts/r1/a01/spec-1.json").read_text(encoding="utf-8")
    assert "secret-host" not in text and "host#" in text


def test_replay_reproduces_a_recorded_run_byte_for_byte(tmp_path: Path) -> None:
    live = Drafter([Fake("ollama", ["bad", '{"value": 1}', '{"value": 2}']),
                    Fake("gemini", [], paid=True)], tmp_path / "drafts", "live", budget=Budget(1, 1),
                   redactor=Redactor({}), seed=7)
    a = live.call("a01", req("spec"))
    b = live.call("a01", req("tests"))
    replay = Drafter([ReplayBackend(tmp_path / "drafts/live")], tmp_path / "drafts", "replayed",
                     budget=Budget(0, 0), redactor=Redactor({}), seed=7)
    ra = replay.call("a01", req("spec"))
    rb = replay.call("a01", req("tests"))
    assert (ra.parsed, rb.parsed) == (a.parsed, b.parsed)
    live_files = sorted(p.relative_to(tmp_path / "drafts/live") for p in (tmp_path / "drafts/live").rglob("*")
                        if p.is_file())
    for rel in live_files:
        assert (tmp_path / "drafts/replayed" / rel).read_bytes() == (tmp_path / "drafts/live" / rel).read_bytes()
    assert (tmp_path / "drafts/replayed/replay.json").is_file()


def test_replay_detects_a_changed_prompt(tmp_path: Path) -> None:
    live = Drafter([Fake("ollama", ['{"value": 1}'])], tmp_path / "d", "live", budget=Budget(1, 1),
                   redactor=Redactor({}))
    live.call("a01", req("spec"))
    replay = Drafter([ReplayBackend(tmp_path / "d/live")], tmp_path / "d", "re", budget=Budget(0, 0),
                     redactor=Redactor({}))
    changed = DraftRequest(role="spec", system="sys", prompt="something else", inputs={}, output_model=Out)
    with pytest.raises(DraftingError, match="diverged"):
        replay.call("a01", changed)
