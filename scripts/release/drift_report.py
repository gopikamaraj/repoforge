"""Release Stage 2: the drift tables, contract by contract and package by package, from git and the rebuild records.

- **Contracts:** ``git diff --numstat <base> -- contracts/...`` per rebuilt contract, plus added or removed files, with
  the try that produced the contract (``docs/release/evidence/rebuild/*.json``).
- **Packages:** for each shipped package, which files differ from the package committed at ``<base>`` (the release
  branch's start), and whether ``repoforge-build.json`` differs beyond its volatile fields
  (``scripts/research/p5_build_twice.py`` VOLATILE).

    python scripts/release/drift_report.py <base commit> <out.md>
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p5bt", ROOT / "scripts" / "research" / "p5_build_twice.py")
BT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BT)  # type: ignore[union-attr]


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def contract_rows(base: str) -> list[str]:
    recs: dict = {}
    for f in sorted((ROOT / "docs" / "release" / "evidence" / "rebuild").glob("rebuild*.json")):
        for k, v in json.loads(f.read_text(encoding="utf-8")).items():
            recs.setdefault(k, []).append(v)
    rows = ["| Contract | Tries | Produced by | Files changed (+/-) | Files added | Files removed |", "|---|---|---|---|---|---|"]
    for k in sorted(recs):
        last = recs[k][-1]
        tries = [t for r in recs[k] for t in r["tries"]]
        made = next((t for t in reversed(tries) if t["contract_made"]), None)
        rel = last["contract"]
        stat = [ln.split("\t") for ln in git("diff", "--numstat", base, "--", rel).splitlines() if ln]
        names = git("diff", "--name-status", base, "--", rel).splitlines()
        added = [n.split("\t")[1].split("/")[-1] for n in names if n.startswith("A")]
        removed = [n.split("\t")[1].split("/")[-1] for n in names if n.startswith("D")]
        changed = [f"{p.split('/')[-1]} (+{a}/-{d})" for a, d, p in stat if not any(p.endswith(x) for x in added + removed)]
        how = "kept: no try produced a contract" if made is None else (
            f"{made['reference_rung']}; {' '.join(made['args']) or 'no flags'}"
            + (f"; {made['why']}" if made["why"] != "primary" else ""))
        rows.append(f"| `{rel}` | {len(tries)} | {how} | {', '.join(changed) or 'none'} | {', '.join(added) or '-'} | "
                    f"{', '.join(removed) or '-'} |")
    return rows


def package_rows(base: str) -> list[str]:
    rows = ["| Package | Files that differ from the shipped package | Build record beyond volatile fields |", "|---|---|---|"]
    for pkg in sorted(p.parent for p in ROOT.glob("tasks/*/*/repoforge-build.json")):
        rel = pkg.relative_to(ROOT).as_posix()
        old_files = git("ls-tree", "-r", "--name-only", base, "--", rel).splitlines()
        if not old_files:
            rows.append(f"| `{rel}` | new package (none shipped at the release base) | - |")
            continue
        names = [ln for ln in git("diff", "--name-status", base, "--", rel).splitlines() if ln]
        files = sorted({n.split("\t")[-1][len(rel) + 1:] for n in names} - {"repoforge-build.json"})
        old = json.loads(git("show", f"{base}:{rel}/repoforge-build.json") or "{}")
        tmp = ROOT / "dist" / "_drift_old_build.json"
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(json.dumps(old), encoding="utf-8")
        a, b = BT.stable(tmp), BT.stable(pkg / "repoforge-build.json")
        tmp.unlink()
        jd = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        rows.append(f"| `{rel}` | {', '.join(f'`{f}`' for f in files) or 'none'} | {', '.join(f'`{k}`' for k in jd) or 'none'} |")
    return rows


NARRATIVE = """# Drift: what changed when every shipped task was rebuilt from its source

The release rebuilt each shipped task from its source with the code on this branch, and no model: IR-spec contracts
from their spec (`scripts/release/rebuild_contracts.py`, plan `docs/release/rebuild-plan.json`), and every package from
its contract (`repoforge task build`, inside `scripts/release/validate_set.py`). Nothing was edited by hand. The base is
`{base}` (the tip of `research/specgen2`, where this branch starts). The tables below are computed by
`scripts/release/drift_report.py`; this section explains them.

**Why the artefacts drifted.** Each was built when it was made, and the code kept changing after that:

- **Feature tests (5 IR contracts, +12/-1 each: all-or-none, env-presence, envvar-first, key-value, max-uses).** The test generator gained an `input=` argument to `invoke` and an
  `expect_exit` helper, for eager flags and prompts (specgen round 2). The tests' cases and expected outcomes are
  unchanged; Lean certifies them again (`evidence/lean/summary.json`).
- **`option-example`'s tests (+126/-79) and reference.** Its committed tests came from an older generator run. The
  rebuild regenerated them: 81 feature tests at the base, 87 now (`tests/feature_tests.txt`), and the reference patch
  came out smaller (+4/-8). Harbor ACCEPTED the rebuilt package, built twice identically.
- **Wrong patches.** The mutant generator now orders and filters mutants differently (precedence flips first), so
  `key-value`, `max-uses` and `option-example` have a different set of wrong patches, each kept only if a test kills it.
  `option-example`'s `m2-flip-precedence-user-src` is broader than its spec mutant (labelled in
  `tasks/SUBMISSION_SET.md` and `LIMITATIONS.md`).
- **Provenance fields in `contract.toml`.** `wrong_patches_provenance` is now a list (`["deterministic"]`), and the
  three Phase 5 contracts lose their `llm_*` fields: their references were rebuilt with the heuristic ranker (code),
  because the Phase 5 decision logs no longer answer the current advisor's questions (the candidate lists changed in
  SG2-D1). `value-pattern`'s reference changed as a result (+6/-6); `variadic-min` and `count-cap` came out the same.
- **Package files.** A changed contract changes its hash, which every package's `README.md` and `task.toml` name.
  The five Step 2 reference packages were built at Step 2, before two builder changes: apt packages pinned to exact
  Debian versions (`a257eec`) and a non-root agent user that owns `/app` (`ce36f4f`, `task.toml` `[agent].user`).
  Their rebuilt Dockerfiles and `task.toml` carry both. The four LLM-first packages were already built with both and
  came out identical.
- **Not rebuilt into the set.** `argument-hint` and `argument-envvar-help` (Phase 3, model-written references) did not
  rebuild without a model at 40 and 200 compiles; they are excluded. `option-hint` rebuilt but is a strict duplicate
  of `option-example`. See `tasks/SUBMISSION_SET.md`.

"""


def main() -> None:
    base, out = sys.argv[1], Path(sys.argv[2])
    text = [NARRATIVE.format(base=base), "## Contracts rebuilt from their specs", "", *contract_rows(base), "", "## Packages rebuilt from their contracts",
            "", *package_rows(base), ""]
    out.write_text("\n".join(text), encoding="utf-8", newline="\n")
    print("\n".join(text))


if __name__ == "__main__":
    main()
