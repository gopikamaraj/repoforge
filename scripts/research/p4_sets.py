"""Phase 4 Stage 0: fix the evaluation sets E1-E4, split each into dev (2/3) and held-out (1/3) with seed 20261201,
and attach each item's Phase 3 baseline (outcome, rounds, calls, tokens, output-cap hits) from the evidence records and
the trace index. Writes docs/research/phase4/sets.json and docs/research/phase4/SETS.md. No model call.

Usage: python scripts/research/p4_sets.py
"""

from __future__ import annotations

import glob
import json
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P3 = ROOT / "docs" / "research" / "phase3" / "evidence"
OUT = ROOT / "docs" / "research" / "phase4"
INDEX = ROOT / ".repoforge" / "traces" / "index.sqlite"
SEED = 20261201

E2_FIXED = {  # Phase 3's binding-gap commits (Stage 4 benchmark, Phase 2 binding class)
    "985ca165": "specs/click/p2-b1/985ca165.ir.yaml", "94cc293e": "specs/click/p2-b1/94cc293e.ir.yaml",
    "d314f45b": "specs/click/p2-b1/d314f45b.ir.yaml", "f1a41de4": "specs/click/p2-b2/f1a41de4.ir.yaml",
    "32eec714": "specs/click/p2-b3/32eec714.ir.yaml"}
SPEC_PREF = {"9caedb92": "specs/click/p2-dev/9caedb92.ir.yaml"}  # the one Phase 3's benchmark used
E3_SPECS = {"variadic-min": "specs/click/new-p3/variadic-min.ir.yaml", "max-value": "specs/click/new-p3/max-value.ir.yaml",
            "count-cap": "specs/click/new-p3/count-cap.ir.yaml", "conflicts-with": "specs/click/golden/conflicts-with.ir.yaml",
            "duration": "specs/click/golden/duration.ir.yaml"}


def split(ids: list[str]) -> tuple[list[str], list[str]]:
    ids = sorted(ids)
    order = ids[:]
    random.Random(SEED).shuffle(order)
    n_dev = round(len(order) * 2 / 3)
    return sorted(order[:n_dev]), sorted(order[n_dev:])


def calls_by_unit(db: sqlite3.Connection, run_like: str) -> dict[str, dict]:
    out: dict[str, dict] = defaultdict(lambda: {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cap_hits": 0})
    for uid, ti, to, cap in db.execute(
            "select unit_id, tokens_in, tokens_out, hit_output_cap from model_calls where run_id like ?", (run_like,)):
        d = out[uid or "?"]
        d["calls"] += 1
        d["tokens_in"] += ti or 0
        d["tokens_out"] += to or 0
        d["cap_hits"] += cap or 0
    return out


def e2_from_trace(db: sqlite3.Connection) -> list[str]:
    """Commits whose replay was ever faithful but compiled no binding, minus those a later non-model replay made
    encodable (a hand binding written afterwards)."""
    rows = db.execute("""select r.run_id, r.started, u.unit_id, s.substep, s.status, s.reason_code, s.rung
        from steps s join units u on s.unit_id=u.unit_id join runs r on r.run_id=s.run_id where s.step='replay'""")
    recs: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
    for run, started, uid, sub, status, rc, rung in rows:
        sha = uid.rsplit(":", 1)[-1][:8]
        recs[sha][(started or "", run)]["f" if sub.startswith("faithful") else "c"] = (status, rc, rung)
    ever, fixed = set(), set()
    for sha, runs in recs.items():
        for k in sorted(runs):
            v = runs[k]
            if v.get("f", ("",))[0] == "pass" and v.get("c", ("", ""))[:2] == ("fail", "binding_missing"):
                ever.add(sha)
        nonllm = [k for k in sorted(runs) if runs[k].get("c", ("", "", ""))[2] != "llm"]
        if nonllm and runs[nonllm[-1]].get("c", ("",))[0] == "pass":
            fixed.add(sha)
    return sorted(ever - fixed)


def spec_for(sha: str) -> str:
    if sha in SPEC_PREF:
        return SPEC_PREF[sha]
    hits = sorted(glob.glob(str(ROOT / "specs" / "click" / "*" / f"{sha}*.ir.yaml")))
    if len(hits) != 1:
        raise SystemExit(f"{sha}: {len(hits)} spec files {hits}")
    return Path(hits[0]).relative_to(ROOT).as_posix()


def replay_baseline(rec_path: Path, calls: dict) -> dict:
    if not rec_path.is_file():
        return {"phase3": "not attempted by the model rung"}
    r = json.loads(rec_path.read_text(encoding="utf-8"))
    comp = r.get("complete") or {}
    llm = (comp.get("compile") or {}).get("llm") or {}
    return {"phase3_record": rec_path.relative_to(ROOT).as_posix(), "verdict": r.get("verdict"),
            "rung": (comp.get("compile") or {}).get("rung"), "accepted": r.get("verdict") == "encodable",
            "rounds": llm.get("rounds"), "calls": llm.get("calls"), "tokens_in": llm.get("tokens_in"),
            "tokens_out": llm.get("tokens_out"), "stopped": llm.get("stopped"),
            "trace": calls or None}


def main() -> int:
    db = sqlite3.connect(INDEX)
    sets: dict[str, dict] = {}

    # E1: Phase 3 Stage 2's 27 dev specs (model only, format 2: 10/27)
    e1_specs = [ln.strip() for ln in (P3 / "02-specs.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    c02 = calls_by_unit(db, "phase3-02-replay%")
    items = {}
    for sp in e1_specs:
        sha = Path(sp).name.split(".")[0]
        rec = P3 / "02" / "replay" / f"{sha}.json"
        if sha == "271effb3" and (P3 / "02" / "replay-271effb3-rerun" / f"{sha}.json").is_file():
            rec = P3 / "02" / "replay-271effb3-rerun" / f"{sha}.json"
        tr = {k: v for k, v in c02.items() if k.endswith(f":commit:{sha}") and "format1" not in k}
        items[sha] = {"spec": sp, "baseline": replay_baseline(rec, {k: tr[k] for k in tr})}
    sets["E1"] = {"what": "Phase 3 Stage 2's 27 encodable dev specs (model only, format 2: 10/27)", "items": items}

    # E2: faithful replays that no binding compiled (trace index) + Phase 3's 5 binding-gap commits
    e2 = sorted(set(e2_from_trace(db)) | set(E2_FIXED))
    c04, c06 = calls_by_unit(db, "phase3-04-replay%"), calls_by_unit(db, "phase3-06-replay%")
    items = {}
    for sha in e2:
        rec = next((p for p in (P3 / "04" / "replay" / f"{sha}.json", P3 / "06" / "replay" / f"{sha}.json")
                    if p.is_file()), P3 / "none")
        tr = {k: v for d in (c04, c06) for k, v in d.items() if k.endswith(f":commit:{sha}")}
        items[sha] = {"spec": E2_FIXED.get(sha) or spec_for(sha), "baseline": replay_baseline(rec, tr)}
    sets["E2"] = {"what": "faithful replays where no binding compiled (trace index: ever faithful + binding_missing, "
                          "never later encodable without the model) plus Phase 3's 5 binding-gap commits",
                  "items": items}

    # E3: the 3 failed Phase 3 factory specs + the golden multi-site specs
    items = {}
    for name, sp in E3_SPECS.items():
        b: dict = {}
        for d in ("retry2", "retry1", ""):
            pj = P3 / "07" / d / name / "pipeline.json" if d else P3 / "07" / name / "pipeline.json"
            if pj.is_file():
                pr = json.loads(pj.read_text(encoding="utf-8"))
                ref = pr.get("reference") or {}
                b = {"phase3_record": pj.relative_to(ROOT).as_posix(), "reference_rung": ref.get("rung"),
                     "reference_produced": bool(ref.get("produced", ref.get("patch"))),
                     "llm": {k: (ref.get("llm") or {}).get(k) for k in ("rounds", "calls", "tokens_in", "tokens_out",
                                                                          "stopped", "accepted")},
                     "contract": pr.get("contract")}
                break
        if not b:
            g = P3 / "02" / "golden"
            b = {"phase3": "golden calibration (Stage 2): no patch in either format", "records": sorted(
                p.relative_to(ROOT).as_posix() for p in g.rglob("*") if name in p.name)[:4] if g.is_dir() else []}
        items[name] = {"spec": sp, "baseline": b}
    sets["E3"] = {"what": "the 3 failed Phase 3 factory specs + the golden multi-site specs", "items": items}

    # E4: mutants whose deterministic wrong patch was not accepted in Phase 3 (they needed the model)
    items = {}
    for mode in ("tasks", "dev"):
        for p in sorted((P3 / "03" / mode).glob("*/*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            if "mutant" not in r:
                continue
            det = r.get("deterministic") or {}
            if det.get("accepted"):
                continue
            m = r.get("model") or {}
            key = f"{p.parent.name}/{r['mutant']}"
            items[key] = {"task_or_commit": p.parent.name, "mode": mode, "mutant": r["mutant"], "kind": r.get("kind"),
                          "node": r.get("node"), "baseline": {
                              "phase3_record": p.relative_to(ROOT).as_posix(), "det_compiled": det.get("compiled"),
                              "accepted": m.get("accepted"), "rounds": m.get("rounds"), "calls": m.get("calls"),
                              "tokens_in": m.get("tokens_in"), "tokens_out": m.get("tokens_out"), "why": m.get("why")}}
    sets["E4"] = {"what": "Phase 3 mutants with no accepted deterministic wrong patch (tasks and dev)", "items": items}

    for name, s in sets.items():
        dev, held = split(list(s["items"]))
        s["dev"], s["heldout"] = dev, held
    out = {"seed": SEED, "rule": "sorted ids, random.Random(seed).shuffle, dev = first round(2n/3)", "sets": sets}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sets.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    (OUT / "SETS.md").write_text(render_md(out), encoding="utf-8", newline="\n")
    for name, s in sets.items():
        print(name, len(s["items"]), "dev", len(s["dev"]), "held-out", len(s["heldout"]))
    return 0


def _b(b: dict) -> tuple[str, str, str, str]:
    """(Phase 3 outcome, rounds, calls, tokens in/out) for a baseline record."""
    if "verdict" in b:
        out = f"{b['verdict']} ({b.get('rung')})"
    elif "reference_rung" in b:
        out = f"reference {b['reference_rung']}" + ("" if b.get("reference_produced") else ", no patch")
        b = {**b, **(b.get("llm") or {})}
    elif "accepted" in b:
        out = ("accepted" if b["accepted"] else "not accepted") + f" (det. compiled: {b.get('det_compiled')})"
    else:
        return (b.get("phase3", "–"), "–", "–", "–")
    tok = f"{b.get('tokens_in') or 0:,} / {b.get('tokens_out') or 0:,}" if b.get("calls") else "–"
    return (out, str(b.get("rounds") if b.get("rounds") is not None else "–"),
            str(b.get("calls") if b.get("calls") is not None else "–"), tok)


def render_md(out: dict) -> str:
    s = out["sets"]
    lines = [
        "# Phase 4 evaluation sets (fixed before any model call)", "",
        f"Built by `scripts/research/p4_sets.py` from Phase 3's evidence and the trace index "
        f"(`.repoforge/traces/index.sqlite`); machine-readable copy: `sets.json`. Split per set: ids sorted, shuffled "
        f"with `random.Random({out['seed']})`, the first round(2n/3) are **dev**, the rest **held-out**. Held-out "
        "results are not opened until Stage 5.", "",
        "| set | what | items | dev | held-out |", "|---|---|---|---|---|"]
    for n, x in s.items():
        lines.append(f"| {n} | {x['what']} | {len(x['items'])} | {len(x['dev'])} | {len(x['heldout'])} |")
    lines += ["", "Baselines are Phase 3's own records (outcome, rounds, calls, tokens of the model rung). The trace "
              "index's per-unit call count is kept in `sets.json` (`trace`); where it is higher than the record's, the "
              "unit also collected calls of later runs that sent the same prompt (prompt-hash linking).", ""]
    for n, x in s.items():
        lines += [f"## {n}: {x['what']}", "", "| id | split | spec / task | Phase 3 outcome | rounds | calls | "
                  "tokens in / out |", "|---|---|---|---|---|---|---|"]
        for k in sorted(x["items"]):
            it = x["items"][k]
            o, r, c, t = _b(it["baseline"])
            where = it.get("spec") or f"{it.get('task_or_commit')} ({it.get('kind')})"
            lines.append(f"| `{k}` | {'dev' if k in x['dev'] else 'held-out'} | `{where}` | {o} | {r} | {c} | {t} |")
        lines.append("")
    lines += ["## Notes", "",
              "- **E1** is Phase 3 Stage 2's list (`docs/research/phase3/evidence/02-specs.txt`): bindings compile all "
              "27 (Phase 0-2), Phase 3's model-only rung accepted 10. 271effb3's baseline is its re-run after P3-D15.",
              "- **E2** from the trace index: a commit whose replay was faithful with `binding_missing` at least once and "
              "that no later non-model replay made encodable (10), plus Phase 3's binding-gap set (985ca165, 94cc293e, "
              "d314f45b, f1a41de4, 32eec714). Not faithful, so excluded: c53d3732, 81930b58, af24c8de. 985ca165 is in "
              "E1 too (a Stage 5 hand binding compiles it); in E2 it counts against its upstream diff.",
              "- **E3**: Phase 3 Stage 7's failed factory specs (variadic-min had a model reference but no contract: "
              "1 of 5 mutants) and the golden multi-site specs (no patch in Phase 3 Stage 2).",
              "- **E4**: every Phase 3 mutant (tasks and dev) whose deterministic wrong patch was not accepted.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
