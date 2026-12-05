"""Release Stage 3.5: ``evidence/VALIDATION_SUMMARY.md`` and ``evidence/repeatability.md`` from the release records.

Inputs: ``tasks/set.json`` (the shipped set), ``evidence/validation/results-*.json`` (``validate_set.py``: two builds,
two Harbor matrices per task), ``evidence/lean/summary.json`` (Lean for the set).

    python scripts/release/validation_summary.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    items = json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))
    res: dict = {}
    for f in sorted(sorted((ROOT / "evidence" / "validation").glob("results-*.json")),
                    key=lambda f: f.name == "results-policy-fix.json"):  # the final merge's re-validation last
        res.update(json.loads(f.read_text(encoding="utf-8")))
    lean = {t["task"]: t for t in json.loads((ROOT / "evidence" / "lean" / "summary.json").read_text(encoding="utf-8"))["tasks"]}
    rows, rep, n_ok, n_same, missing = [], [], 0, 0, []
    for it in items:
        r = res.get(it["id"])
        if r is None:
            missing.append(it["id"])
            rows.append(f"| `{it['task']}` | {it['tier']} | not run | | | | | | | |")
            continue
        h = r["harbor"]["build1"]
        runs = h.get("runs") or {}
        o, n, rr = runs.get("oracle") or {}, runs.get("nop") or {}, runs.get("oracle-repeat") or {}
        wrong = {k: v for k, v in runs.items() if k.startswith("wrong-")}
        wtxt = f"{sum(1 for v in wrong.values() if v.get('reward') == 0)}/{len(wrong)} at 0"
        b = r.get("baseline") or {}
        reg = (b.get("regression") or {}).get("passed")
        lt = lean.get(it["task"])
        ltxt = "n/a (no IR spec)" if lt is None else f"{lt['status']} ({lt['cases']['certified']}/{lt['cases']['total']} cases, {lt['mutants']['certified']}/{lt['mutants']['total']} mutants)"
        ev = it["evidence"]
        logs = f"[oracle]({ev.replace('evidence/', '')}/oracle-feature-tests.txt), [nop]({ev.replace('evidence/', '')}/nop-feature-tests.txt), [all runs]({h.get('evidence', '').replace('evidence/', '')})"
        same = r.get("identical")
        n_ok += r.get("status") == "ACCEPTED"
        n_same += same is True
        twice = "identical" if same is True else ("UNVERIFIED (build 2 not finished)" if same is None else "DIFFERS")
        rows.append(f"| `{it['task']}` | {it['tier']} | {reg} passed | {o.get('reward')} ({o.get('feature_passed')}/{o.get('feature_total')}) | "
                    f"{n.get('reward')} ({n.get('feature_passed')}/{n.get('feature_total')}) | {wtxt} | {rr.get('reward')} | "
                    f"**{r.get('status')}** | {twice} | {ltxt} | {logs} |")
        imgs = r.get("images") or {}
        rep.append(f"| `{it['task']}` | `{(r.get('package_tree_sha256') or ['', ''])[0][:16]}…` | "
                   f"{'same' if len(set(r.get('package_tree_sha256') or [])) == 1 else 'DIFFERENT'} | "
                   f"{', '.join(r.get('files_differ') or []) or 'none'} | {', '.join(r.get('build_json_fields_differ') or []) or 'none'} | "
                   + (" | ".join(f"{'identical' if v.get('identical') else 'DIFFER'} ({v.get('entries')} entries)"
                                 for v in imgs.values()) if "not_compared" not in imgs else "not compared | not compared")
                   + f" | {'same' if r['harbor'].get('same') else ('not finished' if r['harbor'].get('same') is None else 'DIFFERENT')} |")
    head = [
        "# Validation summary (release/submission)", "",
        f"**{n_ok} of {len(items)} shipped tasks ACCEPTED** on this branch; **{n_same} of {len(items)} built twice identically**."
        + (f" Not run: {', '.join(missing)}." if missing else ""), "",
        "Each task was built twice from its contract (`repoforge task build`, which calibrates in Docker: the baseline is the pin "
        "with no patch, and click's own suite must pass) and both builds went through `repoforge task validate` (`harbor run`: "
        "oracle, nop, every wrong patch, oracle repeat). Build 1 is the shipped package. Script: `scripts/release/validate_set.py`; "
        "records: `evidence/validation/results-*.json`. The oracle and nop verifier logs of build 1 are copied next to each task's "
        "evidence as `oracle-*.txt` and `nop-*.txt`. Lean: `evidence/lean/summary.json`.", "",
        "| Task | Tier | Baseline (click suite at the pin) | Oracle (reward, feature tests) | Nop | Wrong patches | Oracle repeat | Verdict | Build twice | Lean | Logs |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    (ROOT / "evidence" / "VALIDATION_SUMMARY.md").write_text("\n".join(head + rows) + "\n", encoding="utf-8", newline="\n")
    rhead = [
        "# Repeatability: every shipped task built twice", "",
        "Compared, per task (`scripts/release/validate_set.py`, after `scripts/research/p5_build_twice.py`, P5-D16): (a) every "
        "package file by SHA-256, and `repoforge-build.json` once its volatile fields are removed (build id and time, the "
        "contract path, log folders, timings, image ids); (b) both images' file trees by content (path, type, SHA-256 of "
        "every regular file); (c) the Harbor verdict and every run's reward.", "",
        "| Task | Package tree SHA-256 (build 1) | Build 2 | Files that differ | Build-record fields that differ | Env image tree | Verifier image tree | Harbor (verdict and rewards) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    (ROOT / "evidence" / "repeatability.md").write_text("\n".join(rhead + rep) + "\n", encoding="utf-8", newline="\n")
    print(n_ok, "accepted;", n_same, "identical;", len(missing), "not run")


if __name__ == "__main__":
    main()
