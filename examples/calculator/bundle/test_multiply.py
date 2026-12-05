from calculator import multiply


def test_multiply():
    assert multiply(3, 4) == 12


def test_multiply_by_zero():
    assert multiply(3, 0) == 0


def test_negative_values():
    assert multiply(-3, 4) == -12
