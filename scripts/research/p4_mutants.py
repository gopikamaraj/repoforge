"""Phase 4 Stage 3/4 (E4): advisor-guided wrong patches for spec mutants.

For each mutant the source is the reference applied (tasks: the contract's reference.diff at the pin; dev: Phase 3's
accepted model patch at the commit's parent), kept as a small git repository under workspace/p4-mco/ so patches and
decision-log replay work as for E1. The advisor runs on the *mutated* spec; a candidate is accepted iff it passes the
mutated spec's interpreter-derived tests and fails at least one original test (Phase 3 Stage 3's acceptance).

Usage: python scripts/research/p4_mutants.py <dev|heldout> <model|heuristic|random> [key ...] [--stage 03]
       python scripts/research/p4_mutants.py --replay <stage> <ranker> [key ...]   (no model: rebuild each accepted
       wrong patch from its recorded decision log, twice, and write <stage>/<ranker>/E4-<key>.replay.json + .diff)
Writes docs/research/phase4/evidence/<stage>/<ranker>/E4-<task>-<mutant>.json and <stage>/<ranker>-E4-<split>.json.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repoforge.adapters.click_bindings import advisor as A  # noqa: E402
from repoforge.advisor.controller import Budget  # noqa: E402
from repoforge.advisor.oracle import Oracle, Verdict  # noqa: E402
from repoforge.advisor.rankers import AdvisorClient, HeuristicRanker, ModelRanker, RandomRanker  # noqa: E402
from repoforge.advisor.run import advise  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402
from repoforge.synth.cases import derive_cases, differential_rows  # noqa: E402
from repoforge.synth.compile import src_root  # noqa: E402
from repoforge.synth.model import SEED  # noqa: E402
from repoforge.synth.mutants import mutants  # noqa: E402

EV = ROOT / "docs" / "research" / "phase4" / "evidence"
# Phase 5 Stage 5 re-measure: the evidence folder, compile budget and call log come from the environment (unset: the
# Phase 4 values, so Phase 4 stays reproducible)
import os  # noqa: E402

if os.environ.get("RESEARCH_MUTANTS_EV"):
    EV = Path(os.environ["RESEARCH_MUTANTS_EV"])

P3 = ROOT / "docs" / "research" / "phase3" / "evidence"
PIN = ROOT / "workspace" / "click-pin"
MCO = ROOT / "workspace" / "p4-mco"


def opt(argv: list[str], name: str, default: str) -> str:
    return argv[argv.index(name) + 1] if name in argv else default


class MutantOracle:
    """Accept iff the mutated spec's tests pass and at least one original test fails."""

    def __init__(self, tree: Path, f, mf, slots: int = 4) -> None:  # noqa: ANN001
        self.m = Oracle(tree, A.render_tests(mf, derive_cases(mf), differential_rows(mf, count=20)), slots=slots)
        self.o = Oracle(tree, A.render_tests(f, derive_cases(f), differential_rows(f, count=20)), slots=slots)

    def check(self, files: dict[str, str]) -> Verdict:
        vm = self.m.check(files)
        if not vm.ok:
            return vm
        vo = self.o.check(files)
        if vo.ok:
            return Verdict(False, "passes the original tests too: not a wrong patch", vm.seconds + vo.seconds,
                           "original_still_passes")
        return Verdict(True, vo.tail, vm.seconds + vo.seconds, None)

    def vector(self, files: dict[str, str]) -> dict[str, bool]:
        """Phase 5 (stacking): the mutated spec's per-test vector; acceptance stays ``check``."""
        return self.m.vector(files)

    def close(self) -> None:
        self.m.close()
        self.o.close()


def reference_tree(key: str, base: Path, reference: str) -> Path:
    """A git repository holding ``base``'s package with ``reference`` applied (made once per task / commit)."""
    tree = MCO / key
    if (tree / ".git").is_dir():
        return tree
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    src = src_root(base)
    shutil.copytree(src, tree / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests", "docs"))
    (tree / "p.diff").write_text(reference, encoding="utf-8", newline="\n")
    subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    # P4-D21: LF in, LF out. A global core.autocrlf=true made patch scratch checkouts CRLF, so `git diff` rewrote
    # every file of the package (acceptance was unaffected: the oracle checks files in memory)
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=tree, check=True)
    subprocess.run(["git", "config", "core.eol", "lf"], cwd=tree, check=True)
    subprocess.run(["git", "apply", "p.diff"], cwd=tree, check=True)
    (tree / "p.diff").unlink()
    subprocess.run(["git", "add", "-A"], cwd=tree, check=True)
    subprocess.run(["git", "-c", "user.name=p4", "-c", "user.email=p4@localhost", "commit", "-qm", "reference"],
                   cwd=tree, check=True)
    return tree


def owner_of(key: str):  # noqa: ANN201
    """(feature, mutant, reference tree, spec path) for an E4 key, as the run builds them."""
    from p3_mutants import TASKS

    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    item = sets["E4"]["items"][key]
    owner, mid = key.split("/", 1)
    if item["mode"] == "tasks":
        spec, cdir = TASKS[owner]
        f = load_feature(ROOT / spec)
        reference = (ROOT / cdir / "reference.diff").read_text(encoding="utf-8")
        base = PIN
    else:
        rec = json.loads((P3 / "02" / "replay" / f"{owner}.json").read_text(encoding="utf-8"))
        spec = rec["spec"]
        f = load_feature(ROOT / spec)
        reference = (P3 / "02" / "replay" / f"{owner}.diff").read_text(encoding="utf-8")
        base = R.checkout(R.parent(R.full_sha(f.repo.commit)))
    m = next(x for x in mutants(f) if x.id == mid)
    return f, m, reference_tree(owner, base, reference), spec


def replay_main(argv: list[str]) -> int:
    """Decision-log replay for E4 (P4-D21): regenerate the candidates for the mutated spec on the reference tree, take
    the accepted candidate the log names (every decided candidate must exist), diff it, twice; identical => ok."""
    from repoforge.advisor.controller import replay as log_replay
    from repoforge.advisor.run import generate
    from repoforge.synth.compile import git_diff_patch

    stage, rname = argv[0], argv[1]
    out_dir = EV / stage / rname
    keys = argv[2:] or [json.loads(p.read_text(encoding="utf-8"))["row"]["id"]
                        for p in sorted(out_dir.glob("E4-*.json")) if not p.name.endswith(".replay.json")
                        and json.loads(p.read_text(encoding="utf-8"))["row"]["accepted"]]
    ok = 0
    for key in keys:
        safe = key.replace("/", "-")
        rec = json.loads((out_dir / f"E4-{safe}.json").read_text(encoding="utf-8"))
        f, m, tree, _ = owner_of(key)
        shas = []
        cand_id = None
        for _ in range(2):
            index, sites, cands = generate(m.feature, tree, A)
            acc = log_replay(rec["advisor"]["log"], index, cands)
            cand_id = acc.id if acc else None
            patch = git_diff_patch(tree, acc.files(), MCO / "_scratch" / f"replay-{safe}") if acc else ""
            shas.append(hashlib.sha256(patch.encode()).hexdigest())
        same = acc is not None and shas[0] == shas[1] and cand_id == rec["row"]["winner"]["id"]
        ok += same
        (out_dir / f"E4-{safe}.diff").write_text(patch, encoding="utf-8", newline="\n")
        res = {"id": key, "candidate": cand_id, "recorded_candidate": rec["row"]["winner"]["id"], "patch_sha256": shas,
               "identical": same, "patch_bytes": len(patch),
               "note": "the run's recorded patch hash predates P4-D21 (CRLF scratch checkouts); this replay rebuilds "
                       "the patch from the decision log with LF trees"}
        (out_dir / f"E4-{safe}.replay.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8",
                                                        newline="\n")
        print(json.dumps(res), flush=True)
    print(json.dumps({"stage": stage, "ranker": rname, "replayed": len(keys), "identical": ok}))
    return 0 if ok == len(keys) else 1


def main(argv: list[str]) -> int:
    global EV
    if "--ev" in argv[:-1]:  # Phase 5 (P5-D17): as an argument, so a session's re-run recipe (its argv) carries it
        i = argv.index("--ev")
        EV = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    if argv and argv[0] == "--replay":
        return replay_main(argv[1:])
    from p3_mutants import TASKS

    split, rname = argv[0], argv[1]
    stage = opt(argv, "--stage", "03")
    keys = [a for i, a in enumerate(argv[2:], 2) if not a.startswith("--")
            and argv[i - 1] not in ("--stage", "--calls", "--env-file", "--model-name")]
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    out_dir = EV / stage / rname
    out_dir.mkdir(parents=True, exist_ok=True)
    client = None
    if rname == "model":
        client = AdvisorClient(opt(argv, "--env-file", None),
                               ROOT / "workspace" / "p4-drafts",
                               Path(os.environ.get("ADVISOR_CALLS_LOG") or ROOT / "runs" / "model" / "phase4" / stage / "model-calls.jsonl"),
                               budget=int(opt(argv, "--calls", "1000")), lock=ROOT / "workspace" / "p4-model.lock")
    rows = []
    for key in keys or sets["E4"][split]:
        item = sets["E4"]["items"][key]
        owner, mid = key.split("/", 1)
        if item["mode"] == "tasks":
            spec, cdir = TASKS[owner]
            f = load_feature(ROOT / spec)
            reference = (ROOT / cdir / "reference.diff").read_text(encoding="utf-8")
            base = PIN
        else:
            rec = json.loads((P3 / "02" / "replay" / f"{owner}.json").read_text(encoding="utf-8"))
            f = load_feature(ROOT / rec["spec"])
            reference = (P3 / "02" / "replay" / f"{owner}.diff").read_text(encoding="utf-8")
            base = R.checkout(R.parent(R.full_sha(f.repo.commit)))
        m = next(x for x in mutants(f) if x.id == mid)
        tree = reference_tree(owner, base, reference)
        seed = SEED ^ int(hashlib.sha1(key.encode()).hexdigest()[:8], 16)
        ranker = (ModelRanker(client) if rname == "model" else RandomRanker(seed) if rname == "random"
                  else HeuristicRanker())
        t0 = time.monotonic()
        orc = MutantOracle(tree, f, m.feature)
        try:
            adv = advise(m.feature, tree, A, ranker, budget=Budget(compiles=int(os.environ.get("ADVISOR_COMPILES",
                                                                                         "25")), questions=12),
                         oracle=orc,
                         scratch=MCO / "_scratch" / owner,
                         context={"spec": f"mutant {mid} of {spec if item['mode'] == 'tasks' else rec['spec']}",
                                  "checkout": str(tree.resolve()), "adapter": "click", "mutant": mid,
                                  "note": "decision-log replay needs the mutated feature: rebuilt by p4_mutants.py"})
        finally:
            orc.close()
        r = adv.record
        row = {"id": key, "set": "E4", "ranker": rname, "kind": m.kind, "breaks": m.breaks,
               "accepted": r["accepted"], **{k: r.get(k) for k in ("compiles", "questions", "invalid", "cap_hits",
                                                                    "calls", "tokens_in", "tokens_out", "model_seconds",
                                                                    "stopped", "winner", "patch_sha256", "candidates")},
               "seconds": round(time.monotonic() - t0, 1), "baseline": item.get("baseline")}
        safe = key.replace("/", "-")
        (out_dir / f"E4-{safe}.json").write_text(json.dumps({"row": row, "advisor": r}, indent=1, default=str) + "\n",
                                                 encoding="utf-8", newline="\n")
        if adv.patch:
            (out_dir / f"E4-{safe}.diff").write_text(adv.patch, encoding="utf-8", newline="\n")
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("id", "accepted", "compiles", "questions", "invalid", "calls",
                                              "seconds", "stopped")}), flush=True)
    sp = EV / stage / f"{rname}-E4-{split}.json"
    prev = json.loads(sp.read_text(encoding="utf-8"))["rows"] if sp.is_file() and keys else []
    rows = [x for x in prev if x["id"] not in {y["id"] for y in rows}] + rows
    summ = {"set": "E4", "split": split, "ranker": rname, "items": len(rows), "accepted": sum(x["accepted"] for x in rows)}
    sp.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1, default=str) + "\n", encoding="utf-8",
                  newline="\n")
    print(json.dumps(summ))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
