from hypothesis import strategies as st

ARGS = st.fixed_dictionaries({"low": st.integers(-50, 50), "high": st.integers(-50, 50)})
VALUES = st.integers(-200, 200)


def law_inside_bounds(evaluate, args, value):
    r = evaluate(args, value)
    assert args["low"] <= r <= args["high"]


def law_idempotent(evaluate, args, value):
    r = evaluate(args, value)
    assert evaluate(args, r) == r
