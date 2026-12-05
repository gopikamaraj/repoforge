"""FX-7: a world-engine call that fails is never written to the decision log as an answer, so a later run asks again."""

import pytest

from repoforge.core.exceptions import RepoForgeError
from repoforge.drafting import http
from repoforge.drafting.base import Completion
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor
from repoforge.synth.model import LocalModel
from repoforge.world.llm import WorldModel


class _Backend:
    name, paid, local, timeout_s, model, url2 = "ollama", False, True, 1.0, "m", None

    def __init__(self, failure=None):
        self.failure, self.calls = failure, 0

    def max_cost_usd(self, req):
        return 0.0

    def complete(self, req, *, seed):
        self.calls += 1
        if self.failure:
            raise self.failure
        return Completion(text='{"a": 1}', backend="ollama", model_requested="m", model_reported="m", tokens_in=1,
                          tokens_out=1, seconds=0.1)


def _world(tmp_path, backend, run):
    d = Drafter([backend], tmp_path / "drafts", run, budget=Budget(0.0, 0.0), redactor=Redactor({}), tries_per_backend=1)
    w = WorldModel(mode="live", log_dir=tmp_path / "decisions", calls_log=tmp_path / "calls.jsonl",
                   lock=tmp_path / "lock", drafts_root=tmp_path / "wd")
    w._lm = LocalModel(d, "m", "-", tmp_path / "lm.jsonl", budget=9, lock=tmp_path / "lock")
    return w


def _ask(w):
    return w.ask(stage="s", purpose="p", system="s", prompt="p", schema={}, check=lambda data: None)


@pytest.mark.parametrize("failure", [http.InfraError("unreachable"), http.ClientError("HTTP 404", status=404)])
def test_a_failed_call_raises_and_is_not_logged(tmp_path, failure):
    with pytest.raises(RepoForgeError):
        _ask(_world(tmp_path, _Backend(failure), "first"))
    assert not list((tmp_path / "decisions").glob("*.jsonl"))
    good = _Backend()
    ans = _ask(_world(tmp_path, good, "second"))
    assert ans.ok and ans.data == {"a": 1} and good.calls == 1
