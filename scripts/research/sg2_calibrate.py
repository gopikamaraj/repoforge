"""Round 2, Stage 1: calibrate the pre-registered duplicate measure (``docs/research/specgen2/PREREG.md``).

Phase ``site``: S_site for every pair of accepted tasks (every ``contracts/**/contract.toml``), and for each task with
an IR spec its three synthetic controls, made by code:

- **rename**: every name the spec declares (parameters, their option declarations, new API names) is replaced;
- **value**: every limit and value is changed (range and length bounds, count caps, clamp bounds, choices, integer
  and string defaults, non-boolean API arguments, regex patterns);
- **message**: the literal text of every error template is reworded (placeholders kept).

A control's reference is the original reference with the same substitution applied to its added lines, so its
S_site is measured on code, not assumed.

Phase ``scores``: S_struct and S_behav for the same pairs and controls, then the tau sweep. It runs only after the
hand labels of the judged pairs (``calibration-labels.json``) are committed.

    python scripts/research/sg2_calibrate.py site
    python scripts/research/sg2_calibrate.py scores
"""

from __future__ import annotations

import copy
import importlib.util
import itertools
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

from repoforge.contracts.loader import load_contract
from repoforge.ir import load_feature
from repoforge.packaging.variation import jaccard, measure
from repoforge.specgen import similarity as S

ROOT = Path(__file__).resolve().parents[2]
NL = chr(10)
EV = ROOT / "docs" / "research" / "specgen2" / "evidence"
CLONE = ROOT / "workspace" / "click-pin"


def _p2_d7() -> Any:
    spec = importlib.util.spec_from_file_location("sg2_p2_d7", ROOT / "scripts" / "research" / "p2_d7.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


D7 = _p2_d7()


def tasks() -> dict[str, Path]:
    return {c.parent.relative_to(ROOT / "contracts").as_posix(): c.parent
            for c in sorted((ROOT / "contracts").glob("**/contract.toml"))}


def site_elements(cdir: Path, diff: str | None = None) -> tuple[set[str], set[str]]:
    """(functions touched, changed-line elements) of a contract's reference, or of ``diff`` put in its place."""
    loaded = load_contract(cdir)
    if diff is None:
        return set(measure([cdir], CLONE)[0].functions), \
            D7.line_elements(loaded.read(loaded.contract.reference_patch).decode("utf-8"), loaded.contract.repo.commit)
    with tempfile.TemporaryDirectory() as tmp:
        copy_dir = Path(tmp) / cdir.name
        shutil.copytree(cdir, copy_dir)
        (copy_dir / loaded.contract.reference_patch).write_text(diff, encoding="utf-8", newline="\n")
        fns = set(measure([copy_dir], CLONE)[0].functions)
    return fns, D7.line_elements(diff, loaded.contract.repo.commit)


def s_site(a: tuple[set[str], set[str]], b: tuple[set[str], set[str]]) -> dict[str, float]:
    f, ln = jaccard(a[0], b[0]), jaccard(a[1], b[1])
    return {"function": round(f, 4), "line": round(ln, 4), "s_site": round(max(f, ln), 4)}


# --- synthetic controls --------------------------------------------------------------------------------------------


def _names(spec: dict[str, Any]) -> list[str]:
    out = [p["name"] for p in spec["command"]["params"]] + [a["name"] for a in spec.get("api") or [] if a.get("name")]
    return sorted({n for n in out if n and len(n) > 1}, key=lambda n: (-len(n), n))


def rename_map(spec: dict[str, Any]) -> dict[str, str]:
    return {n: f"zq{i}_{n[:1]}" for i, n in enumerate(_names(spec))}


def _sub_words(text: str, mapping: dict[str, str]) -> str:
    if not mapping:
        return text
    pat = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(k) for k in mapping) + r")(?![A-Za-z0-9_])")
    return pat.sub(lambda m: mapping[m.group(1)], text)


def _added_only(diff: str, fn) -> str:
    return "\n".join(fn(ln) if ln.startswith("+") and not ln.startswith("+++") else ln
                     for ln in diff.split("\n"))


def _rename_values(x: Any, m: dict[str, str], parent: str = "") -> Any:
    """Rename inside string values (never schema keys); the keys of ``api_args`` are keyword names and are renamed."""
    if isinstance(x, dict):
        return {(_sub_words(k, m) if parent == "api_args" else k): _rename_values(v, m, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_rename_values(v, m, parent) for v in x]
    if isinstance(x, str):
        return _sub_words(x, m)
    return x


def variant_rename(spec: dict[str, Any], diff: str) -> tuple[dict[str, Any], str, dict]:
    m = rename_map(spec)
    # kebab forms (an option ``--max-uses`` for a parameter ``max_uses``) follow the same mapping
    m.update({k.replace("_", "-"): v.replace("_", "-") for k, v in list(m.items()) if "_" in k})
    out = _rename_values(copy.deepcopy(spec), m)
    out["id"] = spec["id"] + "-rename"
    api = {a["name"]: m.get(a["name"], a["name"]) for a in spec.get("api") or [] if a.get("name")}
    camel = {k: v for k, v in api.items()}
    return out, _added_only(diff, lambda ln: _sub_words(ln, camel)), {"renamed": m}


def _bump(v: Any) -> Any:
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v + 2
    if isinstance(v, float):
        return v + 2.0
    if isinstance(v, str):
        return v + "x"
    return v


def variant_value(spec: dict[str, Any], diff: str) -> tuple[dict[str, Any], str, dict]:
    out = copy.deepcopy(spec)
    changed: list[str] = []
    swaps: dict[str, str] = {}
    for o in out.get("ops") or []:
        pr = o.get("predicate") or {}
        for k in ("min", "max"):
            if isinstance(pr.get(k), int) and not isinstance(pr.get(k), bool):
                swaps[str(pr[k])] = str(pr[k] + 2)
                pr[k] += 2
                changed.append(f"{o['id']}.predicate.{k}")
        if pr.get("kind") == "one_of":
            pr["values"] = [v + "x" for v in pr["values"]]
            changed.append(f"{o['id']}.predicate.values")
        if pr.get("kind") == "regex":
            pr["pattern"] = "(?:" + pr["pattern"] + ")"
            changed.append(f"{o['id']}.predicate.pattern")
        fn = o.get("fn") or {}
        for k in ("min", "max"):
            if isinstance(fn.get(k), int):
                fn[k] += 2
                changed.append(f"{o['id']}.fn.{k}")
        if isinstance(o.get("max_count"), int):
            swaps[str(o["max_count"])] = str(o["max_count"] + 2)
            o["max_count"] += 2
            changed.append(f"{o['id']}.max_count")
    for p in out["command"]["params"]:
        if "default" in p and not isinstance(p["default"], (bool, list, dict)) and p["default"] is not None:
            p["default"] = _bump(p["default"])
            changed.append(f"{p['name']}.default")
        for k, v in list((p.get("api_args") or {}).items()):
            if not isinstance(v, bool):
                p["api_args"][k] = _bump(v)
                changed.append(f"{p['name']}.api_args.{k}")
    out["id"] = spec["id"] + "-value"
    num = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, swaps)) + r")(?![\w.])") if swaps else None
    new_diff = _added_only(diff, lambda ln: num.sub(lambda m: swaps[m.group(1)], ln)) if num else diff
    return out, new_diff, {"changed": changed}


REWORD = (("cannot", "must not"), ("must ", "has to "), ("Invalid", "Bad"), (" is ", " was "), (" at most ", " no more than "),
          (" at least ", " no fewer than "), ("Missing", "Absent"), (" not ", " never "))


def _reword(tpl: str) -> str:
    """Reword literal text only (placeholders kept); a fragment shorter than 8 characters is left alone so that the
    same substitution in code cannot hit punctuation or short tokens."""
    parts = re.split(r"(\{[^}]*\})", tpl)
    out = []
    for p in parts:
        if p.startswith("{") or len(p.strip()) < 8:
            out.append(p)
            continue
        table = dict(REWORD)
        q = re.sub("|".join(re.escape(a) for a, _ in REWORD), lambda mm: table[mm.group(0)], p)  # one pass
        out.append(q if q != p else "Error: " + p if p is parts[0] else p + " (rejected)")
    return "".join(out)


def variant_message(spec: dict[str, Any], diff: str) -> tuple[dict[str, Any], str, dict]:
    out = copy.deepcopy(spec)
    lits: dict[str, str] = {}
    for o in out.get("ops") or []:
        if o.get("op") == "format_error":
            new = _reword(o["template"])
            for a, b in zip(re.split(r"\{[^}]*\}", o["template"]), re.split(r"\{[^}]*\}", new)):
                if len(a.strip()) >= 8 and a != b:
                    lits[a] = b
            o["template"] = new
    out["id"] = spec["id"] + "-message"
    new_diff = _added_only(diff, lambda ln: _apply_lits(ln, lits)) if lits else diff
    return out, new_diff, {"templates": len(lits)}


def _apply_lits(line: str, lits: dict[str, str]) -> str:
    for a, b in sorted(lits.items(), key=lambda kv: -len(kv[0])):
        line = line.replace(a, b)
    return line


VARIANTS = {"rename": variant_rename, "value": variant_value, "message": variant_message}

KNOWN_DUPLICATES = [("research-ir/together-with", "research-ir/conflicts-with"),
                    ("research-ir/envvar-default", "research-ir/envvar-first")]


def same_task_pairs(names: list[str]) -> list[tuple[str, str]]:
    """Two contracts of one task (the same task id built by two flows): listed as duplicates, not as distinct."""
    by: dict[str, list[str]] = {}
    for n in names:
        by.setdefault(n.rsplit("/", 1)[-1], []).append(n)
    return [tuple(sorted(v))[:2] for v in by.values() if len(v) > 1]  # type: ignore[misc]


def spec_of(cdir: Path) -> Path | None:
    p = cdir / "spec.ir.yaml"
    return p if p.is_file() else None


def phase_site() -> None:
    T = tasks()
    el = {n: site_elements(d) for n, d in T.items()}
    pairs = {}
    for a, b in itertools.combinations(sorted(T), 2):
        pairs[f"{a} | {b}"] = s_site(el[a], el[b])
    controls = {}
    for n, d in T.items():
        sp = spec_of(d)
        if sp is None:
            continue
        spec = yaml.safe_load(sp.read_text(encoding="utf-8"))
        loaded = load_contract(d)
        diff = loaded.read(loaded.contract.reference_patch).decode("utf-8")
        for kind, fn in VARIANTS.items():
            vspec, vdiff, info = fn(spec, diff)
            row = {"info": info}
            try:
                load_feature_from_dict(vspec)
                row["valid_ir"] = True
            except Exception as e:  # noqa: BLE001
                row["valid_ir"] = False
                row["ir_error"] = str(e)[:300]
            try:
                row.update(s_site(el[n], site_elements(d, vdiff)))
            except Exception as e:  # noqa: BLE001
                row["site_error"] = str(e)[:300]
            row["diff_changed"] = vdiff != diff
            controls[f"{n} ~{kind}"] = row
            out_dir = EV / "controls" / kind
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{n.replace('/', '__')}.ir.yaml").write_text(
                yaml.safe_dump(vspec, sort_keys=False, allow_unicode=True), encoding="utf-8", newline="\n")
    same = same_task_pairs(sorted(T))
    res = {"tasks": sorted(T), "with_ir": sorted(n for n, d in T.items() if spec_of(d)), "pairs": pairs,
           "controls": controls, "known_duplicates": KNOWN_DUPLICATES, "same_task_pairs": same,
           "strict_flagged": sorted(k for k, v in pairs.items() if v["s_site"] >= S.SITE_T)}
    (EV / "calibration-site.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                              newline="\n")
    print(json.dumps({"tasks": len(T), "with_ir": len(res["with_ir"]), "pairs": len(pairs),
                      "strict_flagged": len(res["strict_flagged"]), "controls": len(controls),
                      "controls_site_below": sorted(k for k, v in controls.items() if v.get("s_site", 0) < S.SITE_T),
                      "controls_invalid": sorted(k for k, v in controls.items() if not v["valid_ir"])}, indent=1))
    for k in res["strict_flagged"]:
        print(" strict-flagged:", k, pairs[k])


def load_feature_from_dict(d: dict[str, Any]) -> Any:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "v.ir.yaml"
        p.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")
        return load_feature(p)


def main() -> None:
    EV.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "site":
        phase_site()
    elif sys.argv[1] == "scores":
        phase_scores()
    else:
        raise SystemExit(__doc__)


def phase_scores() -> None:
    site = json.loads((EV / "calibration-site.json").read_text(encoding="utf-8"))
    labels = json.loads((EV / "calibration-labels.json").read_text(encoding="utf-8"))["pairs"]
    T = tasks()
    feats = {n: load_feature(sp) for n, d in T.items() if (sp := spec_of(d))}
    rows = []  # one per calibration item: kind, name, expected, s_site, s_struct, s_behav

    def add(kind: str, name: str, expected: str, ss: float, fa: Any, fb: Any) -> None:
        sc = S.score(ss, fa, fb)
        rows.append({"kind": kind, "item": name, "expected": expected, "s_site": ss, "s_struct": sc.s_struct,
                     "s_behav": sc.s_behav})

    for key, v in site["pairs"].items():
        a, b = key.split(" | ")
        lab = labels.get(key)
        if lab:
            add("judged", key, lab["label"], v["s_site"], feats.get(a), feats.get(b))
        elif v["s_site"] < S.SITE_T:
            add("strict-distinct", key, "distinct", v["s_site"], feats.get(a), feats.get(b))
        else:
            raise SystemExit(f"unlabelled strict-flagged pair: {key}")
    for key, v in site["controls"].items():
        n, kind = key.split(" ~")
        vf = load_feature(EV / "controls" / kind / f"{n.replace('/', '__')}.ir.yaml")
        add(f"control-{kind}", key, "duplicate", v["s_site"], feats[n], vf)
    # the tau sweep: every distinct value of max(S_struct, S_behav) is a candidate threshold
    def m(r: dict) -> float | None:
        return None if r["s_struct"] is None else max(r["s_struct"], r["s_behav"])

    cands = sorted({round(m(r), 4) for r in rows if m(r) is not None} | {0.0})

    def flagged(r: dict, tau: float) -> bool:
        return S.Score(r["s_site"], r["s_struct"], r["s_behav"]).prereg(tau)

    sweep = []
    for tau in cands:
        pos = [r for r in rows if r["expected"] == "duplicate"]
        neg = [r for r in rows if r["expected"] == "distinct"]
        sweep.append({"tau": tau, "tp": sum(flagged(r, tau) for r in pos), "fn": sum(not flagged(r, tau) for r in pos),
                      "fp": sum(flagged(r, tau) for r in neg), "tn": sum(not flagged(r, tau) for r in neg),
                      "fp_judged": sum(flagged(r, tau) for r in neg if r["kind"] == "judged"),
                      "fn_items": [r["item"] for r in pos if not flagged(r, tau)]})
    full = [x for x in sweep if x["fn"] == 0]
    chosen = min(full, key=lambda x: (x["fp"], x["tau"])) if full else None
    # information only: the same rule with the positives the site component cannot reach set aside
    site_miss = sorted(r["item"] for r in rows if r["expected"] == "duplicate" and r["s_site"] < S.SITE_T)
    info = [x for x in sweep if set(x["fn_items"]) <= set(site_miss)]
    info_choice = min(info, key=lambda x: (x["fp"], x["tau"])) if info else None
    res = {"rows": rows, "sweep": sweep, "chosen": chosen, "measure_fails": chosen is None,
           "positives_site_cannot_reach": site_miss, "information_only_tau": info_choice}
    (EV / "calibration-scores.json").write_text(json.dumps(res, indent=1, sort_keys=True) + NL, encoding="utf-8",
                                                newline=NL)
    print(json.dumps({"items": len(rows), "measure_fails": chosen is None, "chosen": chosen,
                      "site_cannot_reach": site_miss, "information_only_tau": info_choice}, indent=1))
    for r in rows:
        if r["kind"] != "strict-distinct":
            print(f"{r['kind']:16s} {r['expected']:9s} site {r['s_site']:.3f} struct "
                  f"{'-' if r['s_struct'] is None else format(r['s_struct'], '.3f')} behav "
                  f"{'-' if r['s_behav'] is None else format(r['s_behav'], '.3f')}  {r['item']}")


if __name__ == "__main__":
    main()
