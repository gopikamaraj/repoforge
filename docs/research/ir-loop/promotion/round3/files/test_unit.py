from semantics import evaluate

def test_not_empty_pass():
    assert evaluate({'value': 'abc', 'rules': ['NotEmpty']}) is True

def test_not_empty_fail():
    assert evaluate({'value': '', 'rules': ['NotEmpty']}) is False

def test_is_int_pass():
    assert evaluate({'value': '123', 'rules': ['is_int']}) is True

def test_is_int_fail():
    assert evaluate({'value': 'abc', 'rules': ['is_int']}) is False

def test_chain_pass():
    assert evaluate({'value': '123', 'rules': ['NotEmpty', 'is_int']}) is True

def test_chain_fail():
    assert evaluate({'value': '', 'rules': ['NotEmpty', 'is_int']}) is False