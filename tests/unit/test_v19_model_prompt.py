"""v1.9 model-chooser prompt (docs/v19/DECISIONS.md V19-D21): offered gaps, combination limits, rejected answers."""

from __future__ import annotations

from repoforge.intent import chooser as CH
from repoforge.intent import menu as MN

GAPS = [{"gap_id": "a", "name": "Combine multiple argument validation rules", "scenario": "", "peers": ["x"]},
        {"gap_id": "b", "name": "support foreign enum values", "scenario": "", "peers": ["x"]},
        {"gap_id": "c", "name": "restrict values to custom enums", "scenario": "", "peers": ["x"]}]


def test_model_is_offered_the_gaps_a_new_operation_answers() -> None:
    assert [g["gap_id"] for g in CH.model_gaps(GAPS)] == ["b"]
    old = [GAPS[0], GAPS[2]]
    assert CH.model_gaps(old) == old  # no such gap open: all gaps, as before v1.9


def test_prompt_states_the_v19_limits() -> None:
    m = MN.menu(lambda _n: True, lambda _n: True)
    text = CH.prompt(m, CH.model_gaps(GAPS), [], [], "", "click")
    assert "extensions + pattern" in text and "units + value-map" in text
    assert "only with one of: config-key, config-section, default-extend;" in text
    assert "custom enums" not in text


def test_rejected_answers_are_listed() -> None:
    assert CH.rejected_note([]) == ""
    rej = [{"target": "type-arg", "gap": "a", "rules": ["strip", "pattern"], "why": f"choice: used {i}"}
           for i in range(10)]
    note = CH.rejected_note(rej)
    assert note.count("\n- ") == 8 and "used 9" in note and "used 1" not in note
