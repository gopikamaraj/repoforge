"""Pure-Python stand-in for ``hypothesis._native.internal.cathetus`` (see floats.py)."""

import math
from sys import float_info


def cathetus(h, a):
    if math.isnan(h):
        return math.nan
    if math.isinf(h):
        return math.nan if math.isinf(a) else math.inf
    h, a = abs(h), abs(a)
    if h < a:
        return math.nan
    if h > math.sqrt(float_info.max):
        if h > float_info.max / 2:
            b = math.sqrt(h - a) * math.sqrt(h / 2 + a / 2) * math.sqrt(2)
        else:
            b = math.sqrt(h - a) * math.sqrt(h + a)
    elif h < math.sqrt(float_info.min):
        b = math.sqrt(h - a) * math.sqrt(h + a)
    else:
        b = math.sqrt((h - a) * (h + a))
    return min(b, h)
