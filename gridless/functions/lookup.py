"""Lookup and reference. A function returns one scalar in 0.1: INDEX with a
whole row or column (row 0 or column 0 on a 2-D range) is #VALUE! for now."""
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, REF, NA, NUM, is_error,
                             to_bool, compare)
from gridless.functions._util import scalar, num, grid, is_num
from gridless.functions import _criteria
from gridless.refs import parse_area, MAX_ROW, MAX_COL
import re

F = "lookup"


def _same(a, b):
    return not is_error(a) and compare(a, b) == 0 and _kind(a) == _kind(b)


def _kind(v):
    if isinstance(v, bool):
        return 2
    if isinstance(v, str):
        return 1
    return 0


def _exact(key, cells, wild=True):
    """Index of the first cell equal to key (text without case, wildcards)."""
    if wild and isinstance(key, str) and any(ch in key for ch in "*?~"):
        rx = _criteria.wildcard(key)
        for i, v in enumerate(cells):
            if isinstance(v, str) and rx.match(v):
                return i
        return None
    if key is BLANK:
        key = 0.0
    for i, v in enumerate(cells):
        if v is not BLANK and _same(v, key):
            return i
    return None


def _approx(key, cells):
    """Sorted ascending: the last cell <= key, among cells of the key's type."""
    if key is BLANK:
        key = 0.0
    best = None
    for i, v in enumerate(cells):
        if v is BLANK or is_error(v) or _kind(v) != _kind(key):
            continue
        if compare(v, key) <= 0:
            best = i
        else:
            break
    return best


def _approx_desc(key, cells):
    """Sorted descending: the last cell >= key."""
    best = None
    for i, v in enumerate(cells):
        if v is BLANK or is_error(v) or _kind(v) != _kind(key):
            continue
        if compare(v, key) >= 0:
            best = i
        else:
            break
    return best


def _mode(v, default):
    if v is None or v is BLANK:
        return default
    return to_bool(scalar(v))


@register("VLOOKUP", family=F, min_args=3, max_args=4)
def vlookup(key, table, col, approximate=None):
    key, col, approx = scalar(key), num(col), _mode(approximate, True)
    for v in (key, col, approx):
        if is_error(v):
            return v
    g = grid(table)
    col = int(col)
    if col < 1:
        return VALUE
    if col > (table.ncols if isinstance(table, RangeValue) else 1):
        return REF
    first = [row[0] for row in g]
    i = _approx(key, first) if approx else _exact(key, first)
    if i is None:
        return NA
    return g[i][col - 1] if col - 1 < len(g[i]) else BLANK


@register("HLOOKUP", family=F, min_args=3, max_args=4)
def hlookup(key, table, row, approximate=None):
    key, row, approx = scalar(key), num(row), _mode(approximate, True)
    for v in (key, row, approx):
        if is_error(v):
            return v
    g = grid(table)
    row = int(row)
    if row < 1:
        return VALUE
    if row > (table.nrows if isinstance(table, RangeValue) else 1):
        return REF
    first = g[0] if g else []
    i = _approx(key, first) if approx else _exact(key, first)
    if i is None:
        return NA
    return g[row - 1][i] if row - 1 < len(g) else BLANK


def _vector(rng):
    """A one-row or one-column range as a list; anything else is None."""
    g = grid(rng)
    if len(g) == 1:
        return list(g[0])
    if g and all(len(r) == 1 for r in g):
        return [r[0] for r in g]
    return None


@register("MATCH", family=F, min_args=2, max_args=3, refs=True)
def match(key, rng, match_type=None):
    key = scalar(key)
    if is_error(key):
        return key
    t = 1.0 if match_type is None or match_type is BLANK else num(match_type)
    if is_error(t):
        return t
    cells = _vector(rng)
    if cells is None:
        return NA
    if t == 0:
        i = _exact(key, cells)
    elif t > 0:
        i = _approx(key, cells)
    else:
        i = _approx_desc(key, cells)
    return NA if i is None else float(i + 1)


@register("XMATCH", family=F, min_args=2, max_args=3, refs=True)
def xmatch(key, rng, match_mode=None):
    key = scalar(key)
    if is_error(key):
        return key
    m = 0.0 if match_mode is None or match_mode is BLANK else num(match_mode)
    if is_error(m):
        return m
    cells = _vector(rng)
    if cells is None:
        return VALUE
    i = _xfind(key, cells, m)
    return NA if i is None else float(i + 1)


def _xfind(key, cells, mode):
    """0 exact, -1 exact or next smaller, 1 exact or next larger, 2 wildcard.
    The cells do not have to be sorted."""
    i = _exact(key, cells, wild=(mode == 2))
    if i is not None or mode in (0, 2):
        return i
    best = None
    for j, v in enumerate(cells):
        if v is BLANK or is_error(v) or _kind(v) != _kind(key):
            continue
        c = compare(v, key)
        if mode == -1 and c < 0 and (best is None or compare(v, cells[best]) > 0):
            best = j
        if mode == 1 and c > 0 and (best is None or compare(v, cells[best]) < 0):
            best = j
    return best


@register("XLOOKUP", family=F, min_args=3, max_args=5, lazy=True)
def xlookup(key, lookup, result, if_not_found=None, match_mode=None):
    """Lazy only for if_not_found, which is evaluated when nothing matches."""
    key, look, res = scalar(key()), lookup(), result()
    if is_error(key):
        return key
    for v in (look, res):
        if is_error(v):
            return v
    m = 0.0
    if match_mode is not None:
        mv = match_mode()
        if mv is not BLANK:
            m = num(mv)
            if is_error(m):
                return m
    cells, out = _vector(look), _vector(res)
    if cells is None or out is None:
        return VALUE
    if len(cells) != len(out):
        return VALUE
    i = _xfind(key, cells, m)
    if i is None:
        if if_not_found is not None:
            nf = if_not_found()
            if nf is not BLANK:
                return nf
        return NA
    return out[i]


@register("LOOKUP", family=F, min_args=2, max_args=3)
def lookup(key, vector, result=None):
    key = scalar(key)
    if is_error(key):
        return key
    g = grid(vector)
    if result is None or result is BLANK:
        if len(g) > 1 and all(len(r) > 1 for r in g) and len(g[0]) <= len(g):
            cells, out = [r[0] for r in g], [r[-1] for r in g]
        elif len(g) == 1 or len(g[0]) > len(g):
            cells, out = list(g[0]), list(g[-1])
        else:
            cells, out = [r[0] for r in g], [r[-1] for r in g]
    else:
        cells, out = _vector(vector), _vector(result)
        if cells is None or out is None:
            return NA
    i = _approx(key, cells)
    if i is None or i >= len(out):
        return NA
    return out[i]


@register("INDEX", family=F, min_args=2, max_args=3, refs=True)
def index(rng, row, column=None):
    r = num(row)
    c = 0.0 if column is None else num(column)
    if is_error(r):
        return r
    if is_error(c):
        return c
    r, c = int(r), int(c)
    g = grid(rng)
    nr = rng.nrows if isinstance(rng, RangeValue) else 1
    nc = rng.ncols if isinstance(rng, RangeValue) else 1
    if r < 0 or c < 0:
        return VALUE
    if column is None and nr == 1 and nc > 1:   # INDEX(row_vector, n)
        r, c = 1, r
    if r > nr or c > nc:
        return REF
    if (r == 0 and nr != 1) or (c == 0 and nc != 1):
        # docs/ARRAYS.md: row 0 is the whole column, column 0 the whole row
        rows = range(nr) if r == 0 else [r - 1]
        cols = range(nc) if c == 0 else [c - 1]
        src = rng if isinstance(rng, RangeValue) else RangeValue([[rng]])
        out = [[src.cell(i, j) for j in cols] for i in rows]
        if src.row is None:
            return RangeValue(out)
        return RangeValue(out, sheet=src.sheet, row=src.row + rows[0], col=src.col + cols[0])
    if r == 0:
        r = 1
    if c == 0:
        c = 1
    val = g[r - 1][c - 1] if (r - 1 < len(g) and c - 1 < len(g[r - 1])) else BLANK
    if isinstance(rng, RangeValue) and rng.row is not None:
        # INDEX of a reference answers the reference of that one cell (ROW(INDEX(B2:B9,3)) = 4);
        # where a value is wanted, a one-cell reference shows its value
        return RangeValue([[val]], sheet=rng.sheet, row=rng.row + r - 1, col=rng.col + c - 1)
    return val


@register("CHOOSE", family=F, min_args=2, lazy=True)
def choose(index_, *values):
    i = num(index_())
    if is_error(i):
        return i
    i = int(i)
    if i < 1 or i > len(values):
        return VALUE
    return values[i - 1]()


@register("ROWS", family=F, min_args=1, max_args=1, addr=True)      # the size, not the cells
def rows(rng):
    return float(rng.nrows) if isinstance(rng, RangeValue) else 1.0


@register("COLUMNS", family=F, min_args=1, max_args=1, addr=True)
def columns(rng):
    return float(rng.ncols) if isinstance(rng, RangeValue) else 1.0


def _col_name(c):
    out = ""
    while c > 0:
        c, r = divmod(c - 1, 26)
        out = chr(65 + r) + out
    return out


@register("ADDRESS", family=F, min_args=2, max_args=5)
def address(row, column, abs_num=None, a1=None, sheet=None):
    """abs_num 1 (default) $C$2, 2 C$2, 3 $C2, 4 C2. With a1 = FALSE the
    R1C1 style: R2C3, R2C[3], R[2]C3, R[2]C[3]."""
    r, c = num(row), num(column)
    k = 1.0 if abs_num is None or abs_num is BLANK else num(abs_num)
    for v in (r, c, k):
        if is_error(v):
            return v
    r, c, k = int(r), int(c), int(k)
    if not (1 <= r <= 1048576 and 1 <= c <= 16384 and 1 <= k <= 4):
        return VALUE
    style = True
    if a1 is not None and a1 is not BLANK:
        style = to_bool(scalar(a1))
        if is_error(style):
            return style
    if style:
        out = ("$" if k in (1, 3) else "") + _col_name(c) + ("$" if k in (1, 2) else "") + str(r)
    else:
        out = ("R%d" if k in (1, 2) else "R[%d]") % r + ("C%d" if k in (1, 3) else "C[%d]") % c
    if sheet is not None and sheet is not BLANK:
        name = scalar(sheet)
        if not isinstance(name, str):
            return VALUE
        plain = name.replace("_", "").isalnum() and not name[:1].isdigit()
        out = (name if plain else "'" + name.replace("'", "''") + "'") + "!" + out
    return out


# -- context functions: they need where the formula is, or build a reference ---
# (tk_84e0cca4de62.)  ROW, COLUMN, ROWS, COLUMNS and the base of OFFSET take
# their reference by address only (addr): its cells are not read, so =ROW(A1)
# written in A1 is not a loop.  INDIRECT and OFFSET answer a reference through
# the Context: what they point at becomes a precedent of the cell for that
# computation, and is found again at the next one.  They are NOT volatile.

_R1C1 = re.compile(r"^R(\[-?\d+\]|\d+)?C(\[-?\d+\]|\d+)?$", re.I)
_R1C1_ROW = re.compile(r"^R(\[-?\d+\]|\d+)$", re.I)
_R1C1_COL = re.compile(r"^C(\[-?\d+\]|\d+)$", re.I)


def _is_ref(v):
    return isinstance(v, RangeValue) and v.row is not None


@register("ROW", family=F, min_args=0, max_args=1, ctx=True, addr=True)
def row_(ctx, ref=None):
    """ROW() is the row of the formula's own cell; ROW(B5:C9) is the column
    array {5;6;7;8;9} (docs/ARRAYS.md), whose top left a cell shows."""
    if ref is None:
        return VALUE if ctx.row is None else float(ctx.row)
    if not _is_ref(ref):
        return VALUE
    if ref.nrows == 1:
        return float(ref.row)
    return RangeValue([[float(ref.row + i)] for i in range(ref.nrows)])


@register("COLUMN", family=F, min_args=0, max_args=1, ctx=True, addr=True)
def column_(ctx, ref=None):
    if ref is None:
        return VALUE if ctx.col is None else float(ctx.col)
    if not _is_ref(ref):
        return VALUE
    if ref.ncols == 1:
        return float(ref.col)
    return RangeValue([[float(ref.col + j) for j in range(ref.ncols)]])


def _r1c1_part(part, here):
    """'5' -> 5, '[2]' -> here + 2, '' -> here.  None when 'here' is needed and unknown."""
    if not part:
        return here
    if part[0] == "[":
        return None if here is None else here + int(part[1:-1])
    return int(part)


def _parse_r1c1_one(text, here_row, here_col):
    """Parse one R1C1 token: RnCm (cell), Rn (whole row), Cm (whole column).
    Returns (r1, c1, r2, c2) or None."""
    m = _R1C1.match(text)
    if m:
        r = _r1c1_part(m.group(1), here_row)
        c = _r1c1_part(m.group(2), here_col)
        if r is None or c is None:
            return None
        return (r, c, r, c)
    m = _R1C1_ROW.match(text)
    if m:
        r = _r1c1_part(m.group(1), here_row)
        if r is None:
            return None
        return (r, 1, r, MAX_COL)
    m = _R1C1_COL.match(text)
    if m:
        c = _r1c1_part(m.group(1), here_col)
        if c is None:
            return None
        return (1, c, MAX_ROW, c)
    return None


@register("INDIRECT", family=F, min_args=1, max_args=2, ctx=True)
def indirect(ctx, text, a1=None):
    """Text -> the reference it names: "B2", "$C$1:C4", "Sheet2!A1", "'My sheet'!A:B", "2:5".
    With a1 = FALSE the text is R1C1 style: "R2C3", "R[-1]C" (relative to the
    formula's cell).  Anything that is not a reference, a sheet that does not
    exist, a cell off the grid: #REF!."""
    t = scalar(text)
    if is_error(t):
        return t
    if not isinstance(t, str):
        return REF
    style = True
    if a1 is not None and a1 is not BLANK:
        style = to_bool(scalar(a1))
        if is_error(style):
            return style
    if not style:
        sheet, bang, rc = t.strip().rpartition("!")
        if ":" in rc:
            left, right = rc.split(":", 1)
            a = _parse_r1c1_one(left, ctx.row, ctx.col)
            b = _parse_r1c1_one(right, ctx.row, ctx.col)
            if a is None or b is None:
                return REF
            r1 = min(a[0], b[0])
            c1 = min(a[1], b[1])
            r2 = max(a[2], b[2])
            c2 = max(a[3], b[3])
        else:
            p = _parse_r1c1_one(rc, ctx.row, ctx.col)
            if p is None:
                return REF
            r1, c1, r2, c2 = p
        if sheet[:1] == "'" and sheet[-1:] == "'" and len(sheet) > 1:
            sheet = sheet[1:-1].replace("''", "'")
        return ctx.range(r1, c1, r2, c2, sheet if bang else None)
    try:
        sheet, r1, c1, r2, c2 = parse_area(t)
    except ValueError:
        return REF
    return ctx.range(r1, c1, r2, c2, sheet)


def _whole(v, default):
    """An OFFSET count: left out -> default; else truncated toward zero."""
    if v is None or v is BLANK:
        return default
    n = num(v)
    return n if is_error(n) else int(n)


@register("OFFSET", family=F, min_args=3, max_args=5, ctx=True, addr=1)
def offset(ctx, ref, rows, cols, height=None, width=None):
    """The reference `rows` down and `cols` right of ref, height x width cells
    (default: the size of ref).  A negative height or width counts back from
    the anchor; 0 or a result off the grid is #REF!.  ref must be a reference."""
    if not _is_ref(ref):
        return VALUE
    dr, dc = _whole(rows, 0), _whole(cols, 0)
    h, w = _whole(height, ref.nrows), _whole(width, ref.ncols)
    for v in (dr, dc, h, w):
        if is_error(v):
            return v
    if h == 0 or w == 0:
        return REF
    r1, c1 = ref.row + dr, ref.col + dc
    if h < 0:
        r1, h = r1 + h + 1, -h
    if w < 0:
        c1, w = c1 + w + 1, -w
    return ctx.range(r1, c1, r1 + h - 1, c1 + w - 1, ref.sheet)     # off the grid: #REF!


@register("FORMULATEXT", family=F, min_args=1, max_args=1, ctx=True, addr=True)
def formulatext(ctx, ref):
    """The formula of the (first) cell as text; #N/A when it holds none."""
    if not _is_ref(ref):
        return VALUE
    f = ctx.formula(ref.row, ref.col, ref.sheet)
    return NA if f is None else f
