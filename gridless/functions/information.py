"""Information functions. They all receive errors (errors=True): asking what a
value is must not fail because the value is an error."""
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NA, is_error,
                             to_number)
from gridless.functions._util import is_num, scalar

_F = dict(family="information", min_args=1, max_args=1, errors=True)


@register("ISNUMBER", **_F)
def isnumber(v):
    return is_num(scalar(v))


@register("ISTEXT", **_F)
def istext(v):
    return isinstance(scalar(v), str)


@register("ISNONTEXT", **_F)
def isnontext(v):
    return not isinstance(scalar(v), str)


@register("ISLOGICAL", **_F)
def islogical(v):
    return isinstance(scalar(v), bool)


@register("ISBLANK", **_F)
def isblank(v):
    return scalar(v) is BLANK


@register("ISERROR", **_F)
def iserror(v):
    return is_error(scalar(v))


@register("ISERR", **_F)
def iserr(v):
    v = scalar(v)
    return is_error(v) and v is not NA


@register("ISNA", **_F)
def isna(v):
    return scalar(v) is NA


def _parity(v):
    n = to_number(scalar(v))
    if is_error(n):
        return n
    return int(abs(n)) % 2          # the fractional part is dropped first


@register("ISEVEN", **_F)
def iseven(v):
    p = _parity(v)
    return p if is_error(p) else p == 0


@register("ISODD", **_F)
def isodd(v):
    p = _parity(v)
    return p if is_error(p) else p == 1


@register("NA", family="information", min_args=0, max_args=0)
def na():
    return NA


@register("N", **_F)
def n(v):
    v = scalar(v)
    if is_error(v):
        return v
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    return float(v) if is_num(v) else 0.0   # text and blank are 0


@register("TYPE", **_F)
def type_(v):
    if isinstance(v, RangeValue) and not (v.nrows == 1 and v.ncols == 1):
        return 64.0
    v = scalar(v)
    if is_error(v):
        return 16.0
    if isinstance(v, bool):
        return 4.0
    if isinstance(v, str):
        return 2.0
    return 1.0                               # numbers and blanks


_CODES = {"#NULL!": 1, "#DIV/0!": 2, "#VALUE!": 3, "#REF!": 4, "#NAME?": 5,
          "#NUM!": 6, "#N/A": 7}


@register("ERROR.TYPE", **_F)
def error_type(v):
    v = scalar(v)
    if not is_error(v):
        return NA
    return float(_CODES.get(v.code, 0)) or NA


# -- about the reference itself, not its value (tk_84e0cca4de62) ---------------

@register("ISREF", family="information", min_args=1, max_args=1, errors=True, addr=True)
def isref(v):
    """TRUE for a reference: A1, A1:B2, and what INDIRECT or OFFSET answer.
    "A1" in quotes is text, FALSE; a broken reference (#REF!) is FALSE."""
    return isinstance(v, RangeValue) and v.row is not None


@register("ISFORMULA", family="information", min_args=1, max_args=1, ctx=True, addr=True)
def isformula(ctx, ref):
    """Does the (first) cell of the reference hold a formula?  Not a reference: #VALUE!."""
    if not (isinstance(ref, RangeValue) and ref.row is not None):
        return VALUE
    return ctx.formula(ref.row, ref.col, ref.sheet) is not None
