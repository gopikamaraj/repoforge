"""Stage 8: does the engine predict real features? A back-test against a target's own later releases.

Inputs: the target's gap ranking at an earlier pin (Stage 5 run on that fit) and the target's real feature entries
for the later releases (a code-selected list, committed before this stage). The model matches each entry to one
capability of the target's domains **by id** (or ``none``); a match is by capability, never by name. Then:

* recall@k: entries whose capability is among the top k gaps;
* every match and miss with its reason: no capability in the world graph (extraction missed it, or no peer has
  it), the capability is not a gap at that pin (the fit says full/partial/undetermined: an absence check or the
  model's verdict), rejected by policy, or ranked below k;
* baselines with the same budget: the enumerator's shapes (via the committed range labels: an entry counts only
  if it is in the enumerator's range) and a seeded random order of the domain's capabilities;
* the leakage filter: a match counts only if some peer evidence for it carries a date before the release that added
  the feature (``DocsEvidence.date``); without dated evidence the filtered recall counts nothing.
"""

from __future__ import annotations

import random
from typing import Any

from repoforge.world.llm import WorldModel

SYSTEM = ("You match changelog entries of a library to a catalogue of behaviours. Answer with one JSON object that "
          "matches the schema, nothing else. Use only ids from the list, or 'none' when no listed behaviour is what "
          "the entry adds.")


def match_entries(m: WorldModel, entries: list[dict[str, Any]], caps: list[Any], tag: str,
                  batch: int = 5) -> tuple[dict[str, str], int]:
    ids = [c.id for c in caps]
    lines = "\n".join(f"{c.id}: {c.name} - then {c.rule.then[:100]}" for c in caps)
    out: dict[str, str] = {}
    bad = 0
    for i in range(0, len(entries), batch):
        chunk = entries[i:i + batch]
        props = {e["id"]: {"type": "string", "enum": ids + ["none"]} for e in chunk}
        prompt = ("Behaviours:\n" + lines + "\n\nChangelog entries (each adds a feature to the library):\n" +
                  "\n".join(f"[{e['id']}] {e['text'][:400]}" for e in chunk) +
                  "\n\nFor each entry, give the id of the behaviour the entry adds, or 'none'.")
        schema = {"type": "object", "required": sorted(props), "additionalProperties": False, "properties": props}

        def check(d: Any, props: dict = props) -> str | None:
            miss = [k for k in props if d.get(k) not in props[k]["enum"]]
            return f"missing or unknown ids for {miss[:3]}" if miss else None

        ans = m.ask(stage="s8", purpose=f"match:{tag}:{chunk[0]['id']}", system=SYSTEM, prompt=prompt, schema=schema,
                    check=check, max_tokens=80 + 60 * len(chunk))
        bad += (ans.tries - 1) if ans.ok else ans.tries
        for e in chunk:
            out[e["id"]] = (ans.data or {}).get(e["id"], "none") if ans.ok else "none"
    return out, bad


def recall(order: list[str], matched: dict[str, str], ks: tuple[int, ...] = (10, 30, 100)) -> dict[str, Any]:
    pos = {c: i + 1 for i, c in enumerate(order)}
    res = {}
    for k in ks:
        hits = sorted(e for e, c in matched.items() if c != "none" and pos.get(c, 10**9) <= k)
        res[f"@{k}"] = {"hits": len(hits), "of": len(matched), "recall": round(len(hits) / len(matched), 4) if matched
                        else 0.0, "entries": hits}
    return res


def random_order(cap_ids: list[str], seed: int) -> list[str]:
    o = sorted(cap_ids)
    random.Random(seed).shuffle(o)
    return o


def reasons(matched: dict[str, str], gap_rank: dict[str, int], fit_status: dict[str, str], rejected: set[str],
            k: int) -> dict[str, dict[str, Any]]:
    out = {}
    for e, c in sorted(matched.items()):
        if c == "none":
            out[e] = {"capability": None, "result": "miss", "why": "no capability in the world graph (extraction "
                                                                    "missed it, or no peer has it)"}
        elif c in rejected:
            out[e] = {"capability": c, "result": "miss", "why": "rejected by the effect policy"}
        elif c not in gap_rank:
            st = fit_status.get(c, "not fitted")
            out[e] = {"capability": c, "result": "miss",
                      "why": f"not a gap at the pin (fit status: {st}; absence check or verdict)"}
        elif gap_rank[c] > k:
            out[e] = {"capability": c, "result": "miss", "why": f"ranked {gap_rank[c]}, below {k}"}
        else:
            out[e] = {"capability": c, "result": "hit", "rank": gap_rank[c]}
    return out
