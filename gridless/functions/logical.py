"""Logical functions. IF, IFS, SWITCH, IFERROR and IFNA are lazy: they receive
zero-argument callables and call only the branch they return."""
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NA, is_error, to_bool,
                             compare)
from gridless.functions._util import is_num, scalar


def _truth(thunk):
    """Evaluate a condition: a bool, or the error to return."""
    v = scalar(thunk())
    if is_error(v):
        return v
    return to_bool(v)


@register("IF", family="logical", min_args=2, max_args=3, lazy=True)
def if_(cond, then, otherwise=None):
    c = _truth(cond)
    if is_error(c):
        return c
    if c:
        return then()
    return False if otherwise is None else otherwise()


@register("IFS", family="logical", min_args=2, lazy=True)
def ifs(*args):
    if len(args) % 2:
        return NA
    for i in range(0, len(args), 2):
        c = _truth(args[i])
        if is_error(c):
            return c
        if c:
            return args[i + 1]()
    return NA


@register("SWITCH", family="logical", min_args=3, lazy=True)
def switch(expr, *rest):
    v = scalar(expr())
    if is_error(v):
        return v
    pairs = len(rest) // 2
    for i in range(pairs):
        case = scalar(rest[2 * i]())
        if is_error(case):
            return case
        if compare(v, case) == 0:
            return rest[2 * i + 1]()
    if len(rest) % 2:
        return rest[-1]()
    return NA


@register("IFERROR", family="logical", min_args=2, max_args=2, lazy=True)
def iferror(value, fallback):
    v = value()
    if is_error(scalar(v)):
        return fallback()
    return v


@register("IFNA", family="logical", min_args=2, max_args=2, lazy=True)
def ifna(value, fallback):
    v = value()
    if scalar(v) is NA:
        return fallback()
    return v


def _logicals(args):
    """Booleans seen by AND/OR/XOR. In a range: numbers and booleans count,
    text and blanks are skipped. Direct: text "TRUE"/"FALSE" is converted,
    other text is #VALUE!. No logical value at all is #VALUE!."""
    out = []
    for a in args:
        if isinstance(a, RangeValue):
            for v in a.flat():
                if is_error(v):
                    return v
                if isinstance(v, bool) or is_num(v):
                    out.append(bool(v))
        elif a is BLANK:
            continue
        else:
            b = to_bool(a)
            if is_error(b):
                return b
            out.append(b)
    return out if out else VALUE


@register("AND", family="logical", min_args=1)
def and_(*args):
    vals = _logicals(args)
    return vals if is_error(vals) else all(vals)


@register("OR", family="logical", min_args=1)
def or_(*args):
    vals = _logicals(args)
    return vals if is_error(vals) else any(vals)


@register("XOR", family="logical", min_args=1)
def xor(*args):
    vals = _logicals(args)
    return vals if is_error(vals) else (sum(vals) % 2 == 1)


@register("NOT", family="logical", min_args=1, max_args=1)
def not_(x):
    b = to_bool(scalar(x))
    return b if is_error(b) else (not b)


@register("TRUE", family="logical", min_args=0, max_args=0)
def true_():
    return True


@register("FALSE", family="logical", min_args=0, max_args=0)
def false_():
    return False
