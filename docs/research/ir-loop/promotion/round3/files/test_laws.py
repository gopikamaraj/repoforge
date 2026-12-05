from hypothesis import given, strategies as st
from semantics import evaluate

@given(st.text(), st.lists(st.text()))
def test_law_empty_rules_always_true(val, rules):
    assert evaluate({'value': val, 'rules': []}) is True

@given(st.text(), st.lists(st.text()))
def test_law_idempotency(val, rules):
    res1 = evaluate({'value': val, 'rules': rules})
    res2 = evaluate({'value': val, 'rules': rules})
    assert res1 == res2

@given(st.text(), st.text())
def test_law_single_rule_repeat(val, r):
    res1 = evaluate({'value': val, 'rules': [r, r]})
    res2 = evaluate({'value': val, 'rules': [r]})
    assert res1 == res2