from hypothesis import given, strategies as st
from semantics import evaluate

@given(st.text(), st.lists(st.text()))
def test_law_empty_rules(val, rules):
    assert evaluate({'value': val, 'rules': []}) is True

@given(st.text(), st.lists(st.text()))
def test_law_idempotency(val, rules):
    assert evaluate({'value': val, 'rules': rules}) == evaluate({'value': val, 'rules': rules})

@given(st.text(), st.text())
def test_law_single_rule_repeat(val, r):
    assert evaluate({'value': val, 'rules': [r, r]}) == evaluate({'value': val, 'rules': [r]})