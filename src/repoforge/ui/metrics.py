"""Every number the product pages show, with the file it came from and how it was computed.

A metric is ``{"id", "value", "display", "source", "how"}``. ``value`` is None when the source is missing or its
format changed; the page then shows "not measured yet" instead of a number. Nothing here is typed in by hand: each
function reads a committed file (``sources.py``) when the page renders.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from repoforge.ui import factory_data, mdparse
from repoforge.ui import sources as S

PITCH = "research/phase5:PITCH_NUMBERS.md"
P = {n: f"docs/research/phase{n}/PHASE{n}_RESULTS.md" for n in range(5)}
P[5] = "research/phase5:docs/research/phase5/PHASE5_RESULTS.md"

REGISTRY: dict[str, Callable[[], dict[str, Any]]] = {}


def metric(mid: str) -> Callable[[Callable[[], dict[str, Any]]], Callable[[], dict[str, Any]]]:
    def deco(fn: Callable[[], dict[str, Any]]) -> Callable[[], dict[str, Any]]:
        REGISTRY[mid] = fn
        return fn
    return deco


def M(value: Any, display: str | None, source: str, how: str, **extra: Any) -> dict[str, Any]:  # noqa: N802
    return {"value": value, "display": display if value is not None else None, "source": source, "how": how, **extra}


def _rx(src: str, pattern: str, flags: int = 0) -> re.Match[str] | None:
    t = S.read_text(src)
    return re.search(pattern, t, flags) if t else None


def _frac(a: int, b: int) -> dict[str, Any]:
    return {"num": a, "den": b, "ratio": a / b if b else None}


# ---------------------------------------------------------------- tasks and provenance

@metric("tasks.accepted_new_behaviour")
def _m1() -> dict[str, Any]:
    m = _rx(PITCH, r"## Accepted tasks with new behaviour:\s*(\d+)")
    return M(int(m.group(1)) if m else None, m.group(1) if m else None, PITCH,
             "the heading 'Accepted tasks with new behaviour' in the Phase 5 pitch numbers")


@metric("prov.no_model_code")
def _m2() -> dict[str, Any]:
    m = _rx(PITCH, r"(\d+) of (\d+) references \((\d+)%\) contain no model-written code")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None,
             f"{m.group(1)} of {m.group(2)}" if m else None, PITCH,
             "the sentence 'N of M references contain no model-written code' in the Phase 5 pitch numbers")


RELEASE_SET = "tasks/SUBMISSION_SET.md"
RELEASE_PITCH = "PITCH_NUMBERS.md"


@metric("release.counted")
def _r1() -> dict[str, Any]:
    m = _rx(RELEASE_SET, r"\*\*(\d+) counted tasks\*\* and \*\*(\d+) reference examples\*\*")
    return M(int(m.group(1)) if m else None, m.group(1) if m else None, RELEASE_SET,
             "the opening line of the submission set ('N counted tasks and M reference examples')",
             references=int(m.group(2)) if m else None)


@metric("release.no_model_code")
def _r2() -> dict[str, Any]:
    m = _rx(RELEASE_PITCH, r"(\d+) of the (\d+) counted references \((\d+)%\) contain no model-written code")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None,
             f"{m.group(1)} of {m.group(2)}" if m else None, RELEASE_PITCH,
             "the sentence 'N of the M counted references contain no model-written code' in the release pitch numbers")


@metric("release.identical")
def _r3() -> dict[str, Any]:
    m = _rx("evidence/VALIDATION_SUMMARY.md", r"(\d+) of (\d+) built twice identically")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None,
             f"{m.group(1)} of {m.group(2)}" if m else None, "evidence/VALIDATION_SUMMARY.md",
             "the line 'N of M built twice identically' in the release validation summary, which cites "
             "docs/release/evidence/build-twice-release.json (package files, image file trees and Harbor verdicts compared)")


@metric("prov.split")
def _m3() -> dict[str, Any]:
    t = S.read_text(PITCH) or ""
    tab = mdparse.table_under(t, r"Provenance")
    rows = {mdparse.plain(d.get("Source", "")).split(":")[0].strip().lower(): int(mdparse.plain(d.get("Count", "0")) or 0)
            for d in mdparse.as_dicts(tab)} if tab else None
    return M(rows or None, ", ".join(f"{k} {v}" for k, v in (rows or {}).items()), PITCH,
             "the provenance table (Source, Count) in the Phase 5 pitch numbers")


def _computed_tasks() -> dict[str, Any]:
    return factory_data.tasks()


@metric("tasks.packages")
def _m4() -> dict[str, Any]:
    t = _computed_tasks()
    n = len(t["tasks"])
    return M(n, str(n), "src/repoforge/ui/content/submission.yaml (task_sets)",
             "count of the tasks in the configured task sets, excluding the listed duplicates")


@metric("tasks.accepted")
def _m5() -> dict[str, Any]:
    t = _computed_tasks()
    n = sum(1 for c in t["tasks"] if (c.get("verdict") or "").upper() == "ACCEPTED")
    return M(n, f"{n} of {len(t['tasks'])}", "the Harbor evidence named per task set in content/submission.yaml",
             "tasks whose latest Harbor validation verdict is ACCEPTED")


@metric("tasks.excluded")
def _m6() -> dict[str, Any]:
    t = _computed_tasks()
    n = len(t["excluded"])
    return M(n, str(n), "src/repoforge/ui/content/submission.yaml (exclude)", "tasks excluded as duplicates")


@metric("validation.wrong_killed")
def _m7() -> dict[str, Any]:
    v = factory_data.validation()
    return M(_frac(v["killed"], v["wrong_total"]) if v["wrong_total"] else None, f"{v['killed']} of {v['wrong_total']}",
             "the Harbor evidence per task (factory reports and validation.json)",
             "wrong-solution runs with reward below 1.0 (Participant Guide rule 6), over the wrong-solution runs of the 21 packages listed (53 of the 60 belong to the 18 counted tasks)")


@metric("validation.repeat_equal")
def _m8() -> dict[str, Any]:
    v = factory_data.validation()
    return M(_frac(v["repeat_ok"], v["repeat_n"]) if v["repeat_n"] else None, f"{v['repeat_ok']} of {v['repeat_n']}",
             "the Harbor evidence per task", "tasks whose oracle repeat gave reward 1, as the first oracle run did")


@metric("validation.accepted_ratio")
def _m9() -> dict[str, Any]:
    v = factory_data.validation()
    return M(_frac(v["accepted"], v["n"]) if v["n"] else None, f"{v['accepted']} of {v['n']}",
             "the Harbor evidence per task", "verdict ACCEPTED over counted tasks")


# ---------------------------------------------------------------- cost and replay

@metric("cost.model_usd")
def _m10() -> dict[str, Any]:
    m = _rx(P[3], r"\$0 \(local\)")
    return M(0 if m else None, "$0" if m else None, P[3],
             "rebuilding and validating the release makes no model calls (recorded sessions: model_calls 0); the research track's own calls ran on local Ollama models (Phase 3 cost table '$0 (local)'); paid Gemini drafted two model-led tasks and claude-cli one during development (DISCLOSURE.md)")


@metric("cost.phase5_calls")
def _m11() -> dict[str, Any]:
    m = _rx(PITCH, r"(\d[\d,]*) local-model calls for the whole of Phase 5, against a cap of (\d[\d,]*)")
    return M(int(m.group(1).replace(",", "")) if m else None, f"{m.group(1)} of {m.group(2)}" if m else None, PITCH,
             "the Cost section of the Phase 5 pitch numbers")


@metric("cost.phase3_calls")
def _m12() -> dict[str, Any]:
    m = _rx(P[3], r"\*\*Calls:\*\*\s*(\d+) of the (\d+)-call budget")
    return M(int(m.group(1)) if m else None, f"{m.group(1)} of {m.group(2)}" if m else None, P[3], "Phase 3 header")


@metric("replay.phase4")
def _m13() -> dict[str, Any]:
    t = S.read_text(P[4]) or ""
    tab = mdparse.table_under(t, r"^Replay results")
    for d in mdparse.as_dicts(tab):
        if "Total" in d.get("Run", ""):
            a = int(mdparse.plain(d.get("Accepted patches", "0")))
            b = mdparse.fraction(mdparse.plain(d.get("Byte-identical rebuild from the decision log (no model)", "")) + "/1")
            same = int(re.match(r"\d+", mdparse.plain(d.get("Byte-identical rebuild from the decision log (no model)", ""))).group(0))
            return M(_frac(same, a), f"{same}/{a}", P[4], "the Total row of Phase 4's 'Replay results' table")
    return M(None, None, P[4], "the Total row of Phase 4's 'Replay results' table")


@metric("replay.phase5")
def _m14() -> dict[str, Any]:
    t = S.read_text(PITCH) or ""
    tab = mdparse.table_under(t, r"^Replay")
    a = b = 0
    for d in mdparse.as_dicts(tab):
        f = mdparse.fraction(d.get("Rebuilt identical", ""))
        if f:
            a, b = a + f[0], b + f[1]
    return M(_frac(a, b) if b else None, f"{a}/{b}", PITCH, "the sum of the Replay table rows in the Phase 5 pitch numbers")


@metric("p3.repro")
def _m15() -> dict[str, Any]:
    m = _rx(P[3], r"Only (\d+)/(\d+) produced the identical patch")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[3],
             "Phase 3, 'Determinism, split in two': patches byte-identical across two runs of the writer")


# ---------------------------------------------------------------- coverage of real history

@metric("rq1.phase0")
def _m16() -> dict[str, Any]:
    m = _rx(P[0], r"(\d+)/(\d+) = (\d+)% encodable")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[0],
             "Phase 0 gate table, RQ1: the repository's real commits fully encodable")


@metric("rq1.phase1_dev")
def _m17() -> dict[str, Any]:
    m = _rx(P[1], r"Dev encodable[^|]*\|\s*\*\*(\d+)/(\d+)")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[1],
             "Phase 1 targets: dev commits encodable after the catalogue grew")


@metric("rq1.phase1_heldout")
def _m18() -> dict[str, Any]:
    m = _rx(P[1], r"Held-out encodable[^|]*\|\s*\*\*(\d+)/(\d+)")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[1],
             "Phase 1 targets: held-out commits encodable")


@metric("rq1.phase2_b3")
def _m19() -> dict[str, Any]:
    m = _rx(P[2], r"\*\*B3\*\*[^|]*\|[^|]*\|\s*\*\*(\d+)/(\d+)\*\*")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[2],
             "Phase 2 held-out curve, batch B3, overall first attempt")


@metric("calibration.oracle")
def _m20() -> dict[str, Any]:
    m = _rx(P[0], r"(\d+)/(\d+) after the fix")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[0],
             "Phase 0 golden calibration: generated tests agreeing with two hand-written implementations")


@metric("p0.mutant_kill")
def _m21() -> dict[str, Any]:
    m = _rx(P[0], r"(\d+)/(\d+) = \*\*(\d+)%\*\* of compiled mutants killed")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[0],
             "Phase 0 gate table: compiled spec mutants killed by the generated tests")


# ---------------------------------------------------------------- Phase 4: the advisor

@metric("p4.site_recall_e1_heldout")
def _m22() -> dict[str, Any]:
    m = _rx(P[4], r"E1 held-out 100% \((\d+)/(\d+)\)")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[4],
             "Phase 4 targets: E1 held-out site recall (the true site is in the listed sites)")


@metric("p4.combo_e1_heldout")
def _m23() -> dict[str, Any]:
    m = _rx(P[4], r"E1 held-out \*\*(\d+)/(\d+)\*\*")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[4],
             "Phase 4 combination recall: a passing candidate exists in 300 generator-order checks (E1 held-out)")


@metric("p4.accept_e1_heldout")
def _m24() -> dict[str, Any]:
    m = _rx(P[4], r"\| E1 \| \*\*\d+/\d+\*\* \| \d+/\d+ \| \d+/\d+ \| \*\*(\d+)/(\d+)\*\*")
    return M(_frac(int(m.group(1)), int(m.group(2))) if m else None, f"{m.group(1)}/{m.group(2)}" if m else None, P[4],
             "Phase 4 'Model vs heuristic vs random', E1 held-out, model")


def _mhr(col: int, label: str) -> Callable[[], dict[str, Any]]:
    def fn() -> dict[str, Any]:
        t = S.read_text(P[4]) or ""
        tab = mdparse.table_under(t, r"Model vs heuristic vs random")
        for r in (tab or {}).get("rows") or []:
            if "Total" in r[0]:
                f = mdparse.fraction(mdparse.plain(r[col]))
                return M(_frac(*f) if f else None, f"{f[0]}/{f[1]}" if f else None, P[4],
                         f"the Total row of Phase 4's 'Model vs heuristic vs random' table, {label}")
        return M(None, None, P[4], f"Phase 4 'Model vs heuristic vs random', {label}")
    return fn


for _i, (_k, _l) in enumerate([("dev_model", "dev, model"), ("dev_heuristic", "dev, heuristic"),
                               ("dev_random", "dev, random"), ("heldout_model", "held-out, model"),
                               ("heldout_heuristic", "held-out, heuristic")], start=1):
    REGISTRY[f"p4.mhr.{_k}"] = _mhr(_i, _l)


@metric("p4.calls")
def _m25() -> dict[str, Any]:
    m = _rx(P[4], r"(\d+) model calls;")
    return M(int(m.group(1)) if m else None, m.group(1) if m else None, P[4], "Phase 4 answer channel: model calls")


@metric("p4.cap_hits")
def _m26() -> dict[str, Any]:
    m = _rx(P[4], r"Output-cap hits[^|]*\|\s*(\d+) of ([\d,]+) calls")
    return M(int(m.group(1)) if m else None, f"{m.group(1)} of {m.group(2)}" if m else None, P[4],
             "Phase 4 targets: answers cut at the output cap")


@metric("p3.cap_share")
def _m27() -> dict[str, Any]:
    m = _rx(P[3], r"(\d+)% of calls ran into the output cap")
    return M(int(m.group(1)) if m else None, f"{m.group(1)}%" if m else None, P[3], "Phase 3 headline")


# ---------------------------------------------------------------- the ladder (computed from the contracts)

@metric("ladder.reference")
def _m28() -> dict[str, Any]:
    t = _computed_tasks()
    counts: dict[str, int] = {r: 0 for r in factory_data.RUNGS}
    for c in t["tasks"]:
        p = next((x for x in c["provenance"] if x["artefact"] == "reference"), None)
        r = (p or {}).get("rungs") or ["human"]
        counts[r[-1] if "search" not in r else "search"] += 1
    n = sum(counts.values())
    return M(counts, ", ".join(f"{k} {v}" for k, v in counts.items() if v), "contract.toml [extensions.repoforge_ir] "
             "of every counted task (Step 2 and Step 3 contracts: their authorship note)",
             f"reference patch rung per counted task ({n} tasks); 'deterministic+search' counts as search unless every "
             "hole of the newest pipeline run was filled by a binding")


@metric("ladder.artefacts")
def _m29() -> dict[str, Any]:
    t = _computed_tasks()
    counts: dict[str, int] = {r: 0 for r in factory_data.RUNGS}
    for c in t["tasks"]:
        for p in c["provenance"]:
            for r in p.get("rungs") or ["human"]:
                counts[r] += 1
    return M(counts, ", ".join(f"{k} {v}" for k, v in counts.items() if v), "contract.toml of every counted task",
             "rungs over the five artefacts (spec, reference, tests, instruction, wrong patches) of every counted task; "
             "an artefact made by two rungs counts once for each")


@metric("ladder.code_share")
def _m30() -> dict[str, Any]:
    """Correctness artefacts (tests and instruction: what decides right answers) made by code."""
    t = _computed_tasks()
    n = by_code = 0
    for c in t["tasks"]:
        for p in c["provenance"]:
            if p["artefact"] in ("tests", "instruction"):
                n += 1
                by_code += int(p.get("rungs") == ["code"])
    return M(_frac(by_code, n) if n else None, f"{by_code} of {n}", "contract.toml of every counted task",
             "tests and instructions whose provenance is deterministic (code), over all counted tasks")


_ALL: dict[str, dict[str, Any]] = {}


def compute(ids: list[str] | None = None) -> dict[str, dict[str, Any]]:
    if ids is None and _ALL:
        return dict(_ALL)
    out = {}
    for mid in ids or sorted(REGISTRY):
        fn = REGISTRY.get(mid)
        if fn is None:
            out[mid] = {"value": None, "display": None, "source": None, "how": "unknown metric id"}
            continue
        try:
            out[mid] = {"id": mid, **fn()}
        except Exception as exc:  # noqa: BLE001 - a broken source shows as "not measured yet", with the reason
            out[mid] = {"id": mid, "value": None, "display": None, "source": None, "how": f"error: {type(exc).__name__}"}
    if ids is None:
        _ALL.update(out)
    return out
