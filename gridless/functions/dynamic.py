"""Functions that answer an array (docs/ARRAYS.md): TRANSPOSE, MMULT, MDETERM,
SEQUENCE, SORT, UNIQUE, FILTER.  A cell shows the top left of the answer;
spilling into neighbour cells is not done yet."""
from gridless.functions import register
from gridless.values import (BLANK, NA, RangeValue, VALUE, compare, is_error,
                             to_bool, to_number)
from ._util import is_num, num


def _rows(v):
    """Any argument as a full rectangle of scalars (declared size)."""
    if isinstance(v, RangeValue):
        return [[v.cell(i, j) for j in range(v.ncols)] for i in range(v.nrows)]
    return [[v]]


def _numeric(v):
    """The rectangle as floats; #VALUE! if a cell is blank, text or boolean."""
    out = []
    for r in _rows(v):
        line = []
        for x in r:
            if is_error(x):
                return x
            if not is_num(x):
                return VALUE
            line.append(float(x))
        out.append(line)
    return out


@register("TRANSPOSE", family="lookup", min_args=1, max_args=1, arrays=True)
def transpose(a):
    g = _rows(a)
    return RangeValue([list(col) for col in zip(*g)])


@register("MMULT", family="math", min_args=2, max_args=2, arrays=True)
def mmult(a, b):
    x, y = _numeric(a), _numeric(b)
    for m in (x, y):
        if not isinstance(m, list):
            return m
    if len(x[0]) != len(y):
        return VALUE
    return RangeValue([[sum(x[i][k] * y[k][j] for k in range(len(y)))
                        for j in range(len(y[0]))] for i in range(len(x))])


@register("MDETERM", family="math", min_args=1, max_args=1, arrays=True)
def mdeterm(a):
    m = _numeric(a)
    if not isinstance(m, list):
        return m
    n = len(m)
    if any(len(r) != n for r in m):
        return VALUE
    m = [list(r) for r in m]
    det = 1.0
    for c in range(n):            # Gaussian elimination with partial pivoting
        p = max(range(c, n), key=lambda i: abs(m[i][c]))
        if m[p][c] == 0:
            return 0.0
        if p != c:
            m[c], m[p] = m[p], m[c]
            det = -det
        det *= m[c][c]
        for i in range(c + 1, n):
            f = m[i][c] / m[c][c]
            for j in range(c, n):
                m[i][j] -= f * m[c][j]
    return round(det, 9) if abs(det - round(det)) < 1e-9 else det


@register("SEQUENCE", family="lookup", min_args=1, max_args=4)
def sequence(rows, columns=None, start=None, step=None):
    vals = []
    for v, default in ((rows, None), (columns, 1.0), (start, 1.0), (step, 1.0)):
        if v is None or v is BLANK:
            vals.append(default)
            continue
        x = num(v)
        if is_error(x):
            return x
        vals.append(x)
    r, c, s, d = int(vals[0]), int(vals[1]), vals[2], vals[3]
    if r < 1 or c < 1:
        return VALUE
    return RangeValue([[s + d * (i * c + j) for j in range(c)] for i in range(r)])


@register("SORT", family="lookup", min_args=1, max_args=4, arrays=(0,))
def sort_(a, sort_index=None, order=None, by_col=None):
    g = _rows(a)
    idx = 1 if sort_index in (None, BLANK) else to_number(sort_index)
    o = 1 if order in (None, BLANK) else to_number(order)
    bc = False if by_col in (None, BLANK) else to_bool(by_col)
    for x in (idx, o, bc):
        if is_error(x):
            return x
    idx, o = int(idx), int(o)
    if o not in (1, -1):
        return VALUE
    if bc:
        g = [list(c) for c in zip(*g)]
    if idx < 1 or idx > len(g[0]):
        return VALUE
    import functools
    key = functools.cmp_to_key(lambda p, q: compare(p[idx - 1], q[idx - 1]))
    g = sorted(g, key=key, reverse=(o == -1))
    if bc:
        g = [list(c) for c in zip(*g)]
    return RangeValue(g)


@register("UNIQUE", family="lookup", min_args=1, max_args=3, arrays=(0,))
def unique(a, by_col=None, exactly_once=None):
    bc = False if by_col in (None, BLANK) else to_bool(by_col)
    once = False if exactly_once in (None, BLANK) else to_bool(exactly_once)
    for x in (bc, once):
        if is_error(x):
            return x
    g = _rows(a)
    if bc:
        g = [list(c) for c in zip(*g)]
    groups = []                    # [row, count], first appearance order
    for row in g:
        for grp in groups:
            if len(grp[0]) == len(row) and all(compare(p, q) == 0 for p, q in zip(grp[0], row)):
                grp[1] += 1
                break
        else:
            groups.append([row, 1])
    out = [r for r, n in groups if not once or n == 1]
    if not out:
        return VALUE          # spreadsheets answer #CALC!, not one of our seven errors yet
    if bc:
        out = [list(c) for c in zip(*out)]
    return RangeValue(out)


@register("FILTER", family="lookup", min_args=2, max_args=3, arrays=True)
def filter_(a, include, if_empty=None):
    g = _rows(a)
    inc = _rows(include)
    nr, nc = len(g), len(g[0])
    if len(inc) == nr and len(inc[0]) == 1:
        keep = [x for x in (r[0] for r in inc)]
        by_row = True
    elif len(inc) == 1 and len(inc[0]) == nc:
        keep = inc[0]
        by_row = False
    else:
        return VALUE
    flags = []
    for x in keep:
        if is_error(x):
            return x
        b = to_bool(x) if x is not BLANK else False
        if is_error(b):
            return VALUE
        flags.append(b)
    if by_row:
        out = [r for r, f in zip(g, flags) if f]
    else:
        out = [[x for x, f in zip(r, flags) if f] for r in g]
        if not out[0]:
            out = []
    if not out:
        return VALUE if if_empty is None else if_empty   # #CALC! in spreadsheets
    return RangeValue(out)
