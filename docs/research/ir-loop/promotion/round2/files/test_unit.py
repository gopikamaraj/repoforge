from semantics import evaluate

def test_int_range_pass():
    assert evaluate({'value': '3', 'rules': ['is_int', 'range(1,5)']}) is True

def test_int_range_fail_val():
    assert evaluate({'value': '10', 'rules': ['is_int', 'range(1,5)']}) is False

def test_int_range_fail_type():
    assert evaluate({'value': 'abc', 'rules': ['is_int', 'range(1,5)']}) is False

def test_regex_pass():
    assert evaluate({'value': 'data.txt', 'rules': ['NotEmpty', 'Regex(\\.\\txt$)']}) is True

def test_empty_fail():
    assert evaluate({'value': '', 'rules': ['NotEmpty']}) is False