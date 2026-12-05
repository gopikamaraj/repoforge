from semantics import evaluate

def test_not_empty():
    assert evaluate({'value': 'a', 'rules': ['NotEmpty']}) is True
    assert evaluate({'value': '', 'rules': ['NotEmpty']}) is False

def test_is_int():
    assert evaluate({'value': '123', 'rules': ['is_int']}) is True
    assert evaluate({'value': 'abc', 'rules': ['is_int']}) is False

def test_chain():
    assert evaluate({'value': '123', 'rules': ['NotEmpty', 'is_int']}) is True
    assert evaluate({'value': '', 'rules': ['NotEmpty', 'is_int']}) is False