"""Final merge Stage 2 (FM-D2): regenerate a generated spec whose recorded choice the secret-echo template filter
now removes. No model.

The spec's decision log is replayed against the lists code produces now. Every recorded decision whose option list
is unchanged keeps its answer. A decision whose list changed (only a message-template slot can, and only for a
secret-named parameter) is re-made by the heuristic ranker on the new list and recorded as such. The result is written
as a new decision log next to the old one in the same run folder (the old log is kept), and the spec is rewritten
with a header that names the new log. The script then replays the new spec from its new log (``specgen replay``'s
own code) and requires byte identity.

    python scripts/release/policy_fix_regen.py <spec.ir.yaml> <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.ir import policy
from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F
from repoforge.specgen import replay as R

ROOT = Path(__file__).resolve().parents[2]
FIX = "FM-D2"


def regen(spec_file: Path) -> dict:
    text = spec_file.read_text(encoding="utf-8")
    m = R.HEADER.match(text)
    if not m:
        raise SystemExit(f"{spec_file}: not a generated spec")
    run, n = m["run"], int(m["n"])
    header, _ = R._header(text)
    logname = R.LOG.search(header)["log"]
    rdir = next(r / run for r in (R.RUNS, R.RUNS2) if (r / run).is_dir())
    old = json.loads((rdir / logname).read_text(encoding="utf-8"))
    if old.get("header") != header:
        raise SystemExit(f"{logname}: its header is not the spec's")
    ctx = F.Context(before_run=run)
    cands = R._candidates(ctx, R._cell(old["cell"]), old["listed"], R._used_before(rdir, n))
    cand = next(c for c in cands if c.shape.id == old["shape"])
    choices: dict[str, str] = {}
    decisions, changed = [], []
    for d in old["decisions"]:
        if d["question"] == "shape":
            decisions.append(d)
            continue
        slot = next(s for s in cand.slots if s.id == d["slot"])
        opts = E.slot_options(slot, {**old["choices"], **choices})
        ids = [o["id"] for o in opts]
        if ids == d["ids"]:
            decisions.append(d)
            choices[slot.id] = old["choices"][slot.id]
            continue
        pick = C.Heuristic().pick(E.Slot(slot.id, slot.kind, opts))
        nd = dict(d, ids=ids, ids_sha256=C._sha(json.dumps(ids)), answer=[pick], ranker="heuristic", calls=0,
                  prompt_sha256=[], valid=True, invalid=0, fallback=False,
                  reason=(f"{FIX} policy fix: the secret-echo template filter changed this slot's options from "
                          f"{d['ids']} to {ids} (parameter {old['choices'].get('param_name')!r} is secret-named); "
                          f"the recorded answer {d['answer'][0]!r} is no longer an option, so the heuristic ranker "
                          f"re-made the choice (no model)"))
        decisions.append(nd)
        choices[slot.id] = pick
        changed.append({"slot": slot.id, "old_ids": d["ids"], "old_answer": old["choices"][slot.id],
                        "old_ranker": d["ranker"], "new_ids": ids, "new_answer": pick, "new_ranker": "heuristic"})
    if not changed:
        return {"spec": spec_file.as_posix(), "changed": [], "note": "no recorded choice is filtered"}
    stem = logname.removesuffix(".decisions.json")
    newlog = f"{stem}.policy-fix.decisions.json"
    lines = header.splitlines()
    lines[1] = lines[1].replace(f"decision log {logname}", f"decision log {newlog}")
    lines.insert(2, f"Policy fix {FIX}: " + "; ".join(f"slot {c['slot']} re-chosen by the heuristic ranker "
                                                         f"({c['old_answer']} -> {c['new_answer']})" for c in changed)
                 + f"; the original log is {logname}.")
    new_header = "\n".join(lines)
    spec = E.fill(cand, choices)
    problems = policy.secret_echo(F.feature_of(spec))
    if problems:
        raise SystemExit(f"the regenerated spec still breaks the policy: {problems}")
    new_text = E.spec_yaml(spec, new_header)
    log = {**old, "choices": choices, "decisions": decisions, "header": new_header, "spec_sha256": C._sha(new_text),
           "policy_fix": {"id": FIX, "from_log": logname, "changed": changed}}
    (rdir / newlog).write_text(json.dumps(log, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    again = E.spec_yaml(C.replay(log, cands), new_header)
    if again != new_text:
        raise SystemExit("the new log does not replay to the new spec")
    spec_file.write_text(new_text, encoding="utf-8", newline="\n")
    check = R.replay_spec(spec_file)
    return {"spec": spec_file.relative_to(ROOT).as_posix(), "run": run, "attempt": n,
            "old_log": (rdir / logname).relative_to(ROOT).as_posix(), "new_log": (rdir / newlog).relative_to(ROOT).as_posix(),
            "changed": changed, "old_spec_sha256": C._sha(text), "new_spec_sha256": C._sha(new_text),
            "replay": {k: check.get(k) for k in ("method", "identical", "sha_matches_log")}}


def main() -> None:
    out = regen(Path(sys.argv[1]).resolve())
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    if out["changed"] and not (out["replay"]["identical"] and out["replay"]["sha_matches_log"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
