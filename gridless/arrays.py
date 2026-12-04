"""Arrays: operators and scalar functions applied element by element.

Rules (docs/ARRAYS.md):
  A1  An array is a RangeValue of more than one cell: a range (A1:A3), an array
      constant ({1,2,3}) or a computed array (A1:A3*2).  A 1x1 one is its scalar.
  A2  An operator with an array on either side works element by element.
      Shapes broadcast: a side with ONE row is repeated down, a side with ONE
      column is repeated across; result = max rows x max cols; a position that
      exists in neither repetition of a side is #N/A.
  A3  A function argument is either an array parameter (SUM's numbers,
      INDEX's array, ...: listed in ARRAY_PARAMS) or a scalar parameter.  An
      array given to a scalar parameter calls the function once per element
      (lifting), with the same broadcasting; the result is a computed array.
  A4  Each element is computed alone: an error in one element is that
      element's result, never the whole array's (unless the function asks).
"""
from .values import BLANK, NA, RangeValue, normalize

ALL = "all"

# Which arguments (0-based) of a function take an array as a whole.  A function
# not listed takes only scalars: an array argument lifts it.  refs=True
# functions are aggregates and are never lifted unless listed with a set.
ARRAY_PARAMS = {
    # logical / text aggregates that are not refs=True
    "AND": ALL, "OR": ALL, "XOR": ALL,
    "CONCAT": ALL, "TEXTJOIN": ALL,
    # lookup and reference
    "INDEX": {0}, "MATCH": {1}, "XMATCH": {1},
    "VLOOKUP": {1}, "HLOOKUP": {1}, "LOOKUP": {1, 2}, "XLOOKUP": {1, 2, 3},
    "CHOOSE": lambda n: set(range(1, n)), "ROWS": ALL, "COLUMNS": ALL, "ROW": ALL, "COLUMN": ALL,
    "OFFSET": ALL, "INDIRECT": set(), "FORMULATEXT": ALL, "ADDRESS": set(),
    # information: TYPE of an array is 64, ISREF/ISFORMULA read the reference
    "TYPE": ALL, "ISREF": ALL, "ISFORMULA": ALL,
    # dates with a list of holidays
    "NETWORKDAYS": {2}, "WORKDAY": {2},
    "NETWORKDAYS.INTL": {3}, "WORKDAY.INTL": {3},
    # aggregates whose extra argument is a scalar: lifted on that one only
    "LARGE": {0}, "SMALL": {0},
    # the criteria of the *IF functions is one value: an array of criteria lifts
    "COUNTIF": {0}, "SUMIF": {0, 2}, "AVERAGEIF": {0, 2},
    # the *IFS functions are variadic: the ranges are whole arrays, the criteria
    # (one value each) lift when given an array.  COUNTIFS(rng,crit,rng,crit,...)
    # has its ranges at the even indexes; SUMIFS/AVERAGEIFS/MINIFS/MAXIFS put the
    # value range at 0 and the criteria ranges at the odd indexes.
    "COUNTIFS": lambda n: set(range(0, n, 2)),
    "SUMIFS": lambda n: {0} | set(range(1, n, 2)),
    "AVERAGEIFS": lambda n: {0} | set(range(1, n, 2)),
    "MINIFS": lambda n: {0} | set(range(1, n, 2)),
    "MAXIFS": lambda n: {0} | set(range(1, n, 2)),
}


def is_array(v):
    return isinstance(v, RangeValue) and not (v.nrows == 1 and v.ncols == 1)


def array_args(spec, n=None):
    """The set of argument indexes that take arrays, or ALL.  A variadic
    function may give a callable(n) -> set in ARRAY_PARAMS: it is resolved with
    the number of arguments of this call (the *IFS criteria, CHOOSE's index)."""
    p = getattr(spec, "arrays", None)
    if p is None:
        p = ARRAY_PARAMS.get(spec.name)
    if callable(p):
        p = p(n or 0)
    if p is None:
        return ALL if (spec.refs or spec.addr) else set()
    return p


def shape(v):
    if isinstance(v, RangeValue):
        return v.nrows, v.ncols
    return 1, 1


def _getter(v, rows, cols):
    """f(r, c) -> the element of v at that position of the broadcast result."""
    if not isinstance(v, RangeValue):
        return lambda r, c: v
    nr, nc = v.nrows, v.ncols

    def get(r, c):
        rr = 0 if nr == 1 else r
        cc = 0 if nc == 1 else c
        if rr >= nr or cc >= nc:
            return NA
        return v.cell(rr, cc)
    return get


def broadcast_shape(values):
    rows = cols = 1
    for v in values:
        r, c = shape(v)
        rows, cols = max(rows, r), max(cols, c)
    return rows, cols


def elementwise(fn, values):
    """Apply fn(*scalars) at each position of the broadcast of values."""
    rows, cols = broadcast_shape(values)
    gets = [_getter(v, rows, cols) for v in values]
    out = []
    for r in range(rows):
        line = []
        for c in range(cols):
            x = fn(*[g(r, c) for g in gets])
            if isinstance(x, RangeValue):
                x = x.cell(0, 0) if x.nrows == 1 and x.ncols == 1 else _first(x)
            line.append(normalize(x))
        out.append(line)
    return RangeValue(out)


def _first(v):
    # a nested array inside one element: keep its top left, as a spill anchor
    return v.cell(0, 0)


def anchor(v):
    """What the cell of a formula shows when the formula answers an array: the
    top left element (the anchor of a spill; spilling itself is not done)."""
    x = v.cell(0, 0)
    return x
