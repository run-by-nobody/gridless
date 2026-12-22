"""Call a registered function the way contract 2 says the evaluator does.

Used by tests/test_functions_*.py so the library is tested without the parser:
argument count, error propagation on scalars, thunks for lazy functions,
int -> float on the way out.
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from gridless.values import BLANK, RangeValue, VALUE, NAME, is_error  # noqa: E402
from gridless.functions import REGISTRY  # noqa: E402


def _cv(v):
    if v is None:
        return BLANK
    if isinstance(v, int) and not isinstance(v, bool):
        return float(v)
    return v


def R(*rows):
    """A range from rows: R([1, 2], [3, 4]). ints become floats, None is blank."""
    return RangeValue([[_cv(v) for v in row] for row in rows])


def col(*values):
    """A one-column range."""
    return R(*[[v] for v in values])


def call(name, *args):
    spec = REGISTRY.get(name.upper())
    if spec is None:
        return NAME
    args = [_cv(a) for a in args]
    if len(args) < spec.min_args or (spec.max_args is not None
                                     and len(args) > spec.max_args):
        return VALUE
    if spec.ctx:
        args = [None] + args   # no workbook here: a sum range that is not a reference is used as it is
    if spec.lazy:
        out = spec.fn(*[(lambda a=a: a) for a in args])
    else:
        if not spec.errors:
            for a in args:
                if is_error(a):
                    return a
        out = spec.fn(*args)
    if isinstance(out, int) and not isinstance(out, bool):
        out = float(out)
    return out
