"""Stage 5.1: run the spec-compiled pipeline for one task in one exported tree (old = pre-refactor 0de5124,
new = refactored), with the model rung answered from Phase 3's recorded calls by prompt hash (both trees get the
same answers, so a difference can only come from the code). Then copy the contract out.

usage: python eq_task.py <tree> <spec_rel> <task_id> <outdir> <index.json> [--model]
Run with PYTHONPATH=<tree>/src and cwd=<tree>.
"""
import json
import os
import shutil
import sys
import uuid
from pathlib import Path

tree, spec, tid, out, index = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5])
model = "--model" in sys.argv
out.mkdir(parents=True, exist_ok=True)
os.environ["RESEARCH_EVIDENCE_ROOT"] = str(out / "evidence")
os.environ.pop("REPOFORGE_TRACE", None)
cdir = tree / "contracts" / "research-ir" / tid
if cdir.exists():
    shutil.rmtree(cdir)  # so a contract that is not written cannot be mistaken for one that was
sys.path.insert(0, str(tree / "scripts" / "research"))

import repoforge  # noqa: E402

assert Path(repoforge.__file__).resolve().is_relative_to(tree.resolve()), repoforge.__file__

if model:
    import p3_common  # noqa: E402
    from repoforge.drafting import http  # noqa: E402
    from repoforge.drafting.base import Completion  # noqa: E402
    from repoforge.drafting.chain import Budget, Drafter  # noqa: E402
    from repoforge.drafting.redact import Redactor  # noqa: E402

    recorded = json.loads(index.read_text(encoding="utf-8"))
    misses = []

    class Recorded:
        name, paid, timeout_s, model, num_ctx, local = "ollama", False, 0.0, "gemma4:26b", 65536, True

        def complete(self, req, *, seed):  # noqa: ANN001
            import hashlib

            sha = hashlib.sha256(f"[system]\n{req.system}\n\n[user]\n{req.prompt}\n".encode()).hexdigest()
            text = recorded.get(sha)
            if text is None:
                misses.append(sha)
                raise http.ClientError("no recorded Phase 3 response for this prompt", 404, "")
            return Completion(text=text, backend="ollama", model_requested="gemma4:26b", model_reported="gemma4:26b",
                              tokens_in=None, tokens_out=None, seconds=0.0)

        def max_cost_usd(self, req):  # noqa: ANN001
            return 0.0

    def make():
        from repoforge.synth.model import SEED, LocalModel

        d = Drafter([Recorded()], out / "drafts", "eq-" + uuid.uuid4().hex[:6], seed=SEED, redactor=Redactor({}),
                    budget=Budget(0.0, 0.0))
        return LocalModel(d, "gemma4:26b", "-", out / "model-calls.jsonl", budget=100000, lock=out / "model.lock")

    p3_common.model = make

import importlib.util  # noqa: E402

sp = importlib.util.spec_from_file_location("pipeline", tree / "scripts" / "research" / "pipeline.py")
mod = importlib.util.module_from_spec(sp)
sys.modules["pipeline"] = mod
sp.loader.exec_module(mod)
argv = [spec] + (["--model"] if model else [])
rc = mod.main(argv)
if cdir.exists():
    shutil.copytree(cdir, out / "contract", dirs_exist_ok=True)
(out / "rc.txt").write_text(f"{rc}\n", encoding="utf-8")
if model:
    (out / "misses.json").write_text(json.dumps(misses), encoding="utf-8")
print("rc", rc, "model misses", len(misses) if model else "-")
