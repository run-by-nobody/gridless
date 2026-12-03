"""Helpers shared by the family modules. Not functions of the spreadsheet."""
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN, ROUND_UP
from gridless.values import (BLANK, RangeValue, VALUE, NUM, is_error,
                             to_number)


def is_num(v):
    """A real number cell: float (or int), never a boolean."""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def numbers(args):
    """The numbers an aggregate (SUM, AVERAGE, MIN...) sees.

    In a range: only number cells count; text, booleans and blanks are skipped;
    the first error is returned. As a direct argument: text and booleans are
    converted (text that is not a number is #VALUE!); an empty argument is 0.
    (These functions are registered with refs=True, so a reference to an empty
    cell arrives as a 1x1 range and is skipped, not counted as 0.)
    Returns a list of floats, or an ErrorValue.
    """
    out = []
    for a in args:
        if isinstance(a, RangeValue):
            for v in a.flat():
                if is_error(v):
                    return v
                if is_num(v):
                    out.append(float(v))
        elif a is BLANK:
            out.append(0.0)       # an argument left empty, as in SUM(1,)
        else:
            n = to_number(a)
            if is_error(n):
                return n
            out.append(n)
    return out


def scalar(v):
    """A 1x1 range is its cell; a larger range has no single value: #VALUE!."""
    if isinstance(v, RangeValue):
        if v.nrows == 1 and v.ncols == 1:
            return v.cell(0, 0)
        return VALUE
    return v


def num(v):
    """to_number of a scalar argument (a 1x1 range is accepted)."""
    return to_number(scalar(v))


def nums(*vs):
    """Convert several scalar arguments: (list, None) or (None, error)."""
    out = []
    for v in vs:
        n = num(v)
        if is_error(n):
            return None, n
        out.append(n)
    return out, None


def finite(x):
    """A result that overflowed or is not a number is #NUM!."""
    if x != x or x in (float("inf"), float("-inf")):
        return NUM
    return x


_MODES = {"half": ROUND_HALF_UP, "down": ROUND_DOWN, "up": ROUND_UP}


def round_dec(x, digits, mode="half"):
    """Round on the decimal writing of x (so 2.675 -> 2.68).

    half: half away from zero. down: toward zero. up: away from zero.
    """
    digits = int(digits)
    if x == 0 or x != x:
        return x
    try:
        d = Decimal(repr(float(x)))
        return float(d.quantize(Decimal(1).scaleb(-digits),
                                rounding=_MODES[mode]))
    except Exception:
        return x


def snap(q):
    """Remove float noise from a quotient before FLOOR/CEILING (0.6/0.2 = 3)."""
    r = round(q)
    return float(r) if abs(q - r) < 1e-9 else q


def grid(v):
    """Any argument as rows of scalars: a scalar is a 1x1 grid."""
    if isinstance(v, RangeValue):
        return v.rows
    return [[v]]
