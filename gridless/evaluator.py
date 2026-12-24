"""Tree -> value.  A tree walker: no eval, no code generation.

Rules implemented here (docs/DESIGN.md):
  §2  operators coerce: "3"+1 = 4, TRUE+1 = 2, blank = 0 or "", errors win (left first)
  §4  comparison never coerces across types
  §6  a range where ONE value is expected is #VALUE! (a 1x1 range gives its cell)
  §8  a scalar error argument is returned without calling the function, unless
      the function asked for errors (errors=True) or is lazy
"""
from .arrays import anchor, array_args, elementwise, is_array
from .functions import REGISTRY
from .refs import MAX_COL, MAX_ROW, parse_area
from .values import (BLANK, DIV0, NAME, NUM, REF, VALUE, CircularReference,
                     ErrorValue, FormulaError, RangeValue, compare, normalize,
                     to_number, to_text)


class Context(object):
    """Where a formula is being computed.  Functions registered with ctx=True
    receive it as their first argument.

    .workbook            the Workbook
    .sheet               name of the sheet of the formula
    .row, .col           its cell, 1-based (None for wb.evaluate, which lives in no cell)
    .value(row, col, sheet=None)             the value of a cell
    .range(r1, c1, r2, c2, sheet=None)       a RangeValue
    .resolve("Sheet2!A1:B3")                 the same from text; #REF! if it is not a reference
    .formula(row, col, sheet=None)           the formula text of a cell, or None
    Cells read this way become precedents of the formula's cell FOR THIS
    COMPUTATION: the workbook forgets them when the cell is computed again, so a
    formula whose INDIRECT text changed stops depending on its old target.
    .range() always answers a reference (RangeValue with .sheet .row .col), 1x1 included.
    """
    __slots__ = ("workbook", "_sheet", "row", "col", "key", "volatile")

    def __init__(self, workbook, sheet, row=None, col=None, key=None):
        self.workbook = workbook
        self._sheet = sheet
        self.row = row
        self.col = col
        self.key = key
        self.volatile = False

    @property
    def sheet(self):
        return self._sheet.name

    def _find(self, sheet):
        return self._sheet if sheet is None else self.workbook._find_sheet(sheet)

    def value(self, row, col, sheet=None):
        sh = self._find(sheet)
        if sh is None or not (1 <= row <= MAX_ROW and 1 <= col <= MAX_COL):
            return REF
        self.workbook._dynamic_dep(self.key, sh, row, col, row, col)
        return self.workbook._read(sh, row, col)

    def range(self, r1, c1, r2, c2, sheet=None):
        sh = self._find(sheet)
        if sh is None or not (1 <= r1 <= r2 <= MAX_ROW and 1 <= c1 <= c2 <= MAX_COL):
            return REF
        self.workbook._dynamic_dep(self.key, sh, r1, c1, r2, c2)
        return self.workbook._range(sh, r1, c1, r2, c2)

    def formula(self, row, col, sheet=None):
        sh = self._find(sheet)
        if sh is None or not (1 <= row <= MAX_ROW and 1 <= col <= MAX_COL):
            return None
        self.workbook._dynamic_dep(self.key, sh, row, col, row, col, False)
        cell = sh.cells.get((row, col))
        return None if cell is None else cell.formula

    def resolve(self, text):
        try:
            sheet, r1, c1, r2, c2 = parse_area(text)
        except ValueError:
            return REF
        if (r1, c1) == (r2, c2):
            return self.value(r1, c1, sheet)
        return self.range(r1, c1, r2, c2, sheet)


def evaluate_tree(tree, ctx):
    """The value of a formula's tree as a cell shows it: one scalar.
    A range of more than one cell is #VALUE! (no array formulas in 0.1);
    a blank result is 0, as a formula that points at an empty cell shows 0."""
    return shown(evaluate_array(tree, ctx))


def evaluate_array(tree, ctx):
    """The whole value of a formula's tree: an array is left whole (a computed
    array spills into the cells next to its cell; see Workbook._compute)."""
    return _ev(tree, ctx)


def shown(v):
    """What a cell shows for the value v of its formula (docs/ARRAYS.md A5)."""
    if is_array(v) and not v.is_reference:
        v = anchor(v)          # the cell shows the top left; the rest spills
    v = _one(v)
    return 0.0 if v is BLANK else v


def _one(v):
    if isinstance(v, RangeValue):
        if v.nrows == 1 and v.ncols == 1:
            return v.cell(0, 0)
        return VALUE
    return v


def _corners(node):
    """(r1, c1, r2, c2) of a range node, whole columns/rows widened to the grid."""
    (ra, ca), (rb, cb) = node[2][:2], node[3][:2]
    if ra is None:
        ra, rb = 1, MAX_ROW
    if ca is None:
        ca, cb = 1, MAX_COL
    return min(ra, rb), min(ca, cb), max(ra, rb), max(ca, cb)


def _ev(node, ctx):
    kind = node[0]
    if kind == "num" or kind == "str" or kind == "bool" or kind == "err":
        return node[1]
    if kind == "ref":
        sh = ctx._find(node[1])
        if sh is None:
            return REF
        return ctx.workbook._read(sh, node[2][0], node[2][1])
    if kind == "bin":
        return _binary(node[1], node[2], node[3], ctx)
    if kind == "call":
        return _call(node[1], node[2], ctx)
    if kind == "range":
        sh = ctx._find(node[1])
        if sh is None:
            return REF
        r1, c1, r2, c2 = _corners(node)
        return ctx.workbook._range(sh, r1, c1, r2, c2)
    if kind == "span":
        return _span(node, ctx)
    if kind == "un":
        v = _ev(node[2], ctx)
        if is_array(v):
            return elementwise(lambda x: _unary(node[1], x), [v])
        return _unary(node[1], _one(v))
    if kind == "pct":
        v = _ev(node[1], ctx)
        if is_array(v):
            return elementwise(_percent, [v])
        return _percent(_one(v))
    if kind == "array":
        return node[1]
    if kind == "missing":
        return BLANK
    if kind == "name":
        return _name(node[1], ctx)
    raise ValueError("unknown node %r" % (kind,))


def _name(name, ctx):
    """A defined name answers what its reference answers; an unknown name is #NAME?."""
    if name.lower() not in ctx.workbook._names:
        return NAME
    return _ev(_name_tree(name, ctx), ctx)


def _name_tree(name, ctx):
    """The reference a defined name stands for.  The formula is marked volatile: a name
    can be defined again at any time, so the formula is read again each recalculation."""
    ctx.volatile = True
    return ctx.workbook._names[name.lower()]


def _span(node, ctx):
    """A1:INDEX(...): the rectangle from the cell to the bottom right of the
    reference the function answers.  The area is found at run time, as INDIRECT's
    is, so it is a precedent that follows the cells it covers."""
    sh = ctx._find(node[1])
    if sh is None:
        return REF
    end = _argument(node[3], ctx, True)
    if isinstance(end, ErrorValue):
        return end
    if not (isinstance(end, RangeValue) and end.row is not None):
        return VALUE            # the function answers a value, not a reference
    if (end.sheet or "").lower() != sh.name.lower():
        return VALUE
    r1, c1 = node[2][0], node[2][1]
    r2, c2 = end.row + end.nrows - 1, end.col + end.ncols - 1
    return ctx.range(min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2), sh.name)


def _unary(op, x):
    x = to_number(x)
    if isinstance(x, ErrorValue):
        return x
    return -x if op == "-" else x


def _percent(x):
    x = to_number(x)
    if isinstance(x, ErrorValue):
        return x
    return x / 100.0


def _power(a, b):
    if a == 0:
        if b == 0:
            return NUM
        if b < 0:
            return DIV0
        return 0.0
    if a < 0 and b != int(b):
        # DESIGN §5: fractional power of a negative number is #NUM!
        return NUM
    try:
        return a ** b
    except (OverflowError, ZeroDivisionError):
        return NUM


def _binary(op, left, right, ctx):
    a = _ev(left, ctx)
    if isinstance(a, ErrorValue):
        return a
    b = _ev(right, ctx)
    if is_array(a) or is_array(b):
        # docs/ARRAYS.md A2: element by element, shapes broadcast
        return elementwise(lambda x, y: _scalar_binary(op, x, y), [a, b])
    return _scalar_binary(op, _one(a), _one(b))


def _scalar_binary(op, a, b):
    if isinstance(a, ErrorValue):
        return a
    if isinstance(b, ErrorValue):
        return b
    if op == "&":
        return to_text(a) + to_text(b)
    if op in ("+", "-", "*", "/", "^"):
        a = to_number(a)
        if isinstance(a, ErrorValue):
            return a
        b = to_number(b)
        if isinstance(b, ErrorValue):
            return b
        if op == "+":
            r = a + b
        elif op == "-":
            r = a - b
        elif op == "*":
            r = a * b
        elif op == "/":
            if b == 0:
                return DIV0
            r = a / b
        else:
            r = _power(a, b)
        return normalize(r)
    c = compare(a, b)
    if op == "=":
        return c == 0
    if op == "<>":
        return c != 0
    if op == "<":
        return c < 0
    if op == "<=":
        return c <= 0
    if op == ">":
        return c > 0
    return c >= 0


def _argument(node, ctx, refs, addr=False):
    """An argument as a function receives it: not flattened, a range stays a
    RangeValue; a single reference is its scalar, or a 1x1 RangeValue for refs=True.
    addr: a written reference arrives as its address only, no cell is read.
    A function that answers a reference of one cell (INDIRECT, OFFSET) follows
    the same rule as a written A1: its scalar, unless the caller has refs or addr."""
    kind = node[0]
    if kind == "name" and node[1].lower() in ctx.workbook._names:
        node = _name_tree(node[1], ctx)     # a defined name passed on is the reference it names
        kind = node[0]
    if addr and (kind == "ref" or kind == "range"):
        sh = ctx._find(node[1])
        if sh is None:
            return REF
        if kind == "ref":
            return RangeValue([], sheet=sh.name, row=node[2][0], col=node[2][1], nrows=1, ncols=1)
        r1, c1, r2, c2 = _corners(node)
        return RangeValue([], sheet=sh.name, row=r1, col=c1, nrows=r2 - r1 + 1, ncols=c2 - c1 + 1)
    if kind == "ref" and refs:
        sh = ctx._find(node[1])
        if sh is None:
            return REF
        row, col = node[2][0], node[2][1]
        return ctx.workbook._range(sh, row, col, row, col)
    v = _ev(node, ctx)
    if (kind == "call" and not refs and not addr and isinstance(v, RangeValue)
            and v.row is not None and v.nrows == 1 and v.ncols == 1):
        return v.cell(0, 0)
    return v


class _Thunk(object):
    """A lazy argument: call it to get its value; computed once."""
    __slots__ = ("node", "ctx", "refs", "addr", "done", "result")

    def __init__(self, node, ctx, refs, addr=False):
        self.node = node
        self.ctx = ctx
        self.refs = refs
        self.addr = addr
        self.done = False
        self.result = None

    def __call__(self):
        if not self.done:
            self.result = _argument(self.node, self.ctx, self.refs, self.addr)
            self.done = True
        return self.result


def _call(name, arg_nodes, ctx):
    spec = REGISTRY.get(name)          # the tokenizer upper-cased the name
    if spec is None:
        return NAME
    n = len(arg_nodes)
    if n < spec.min_args or (spec.max_args is not None and n > spec.max_args):
        return VALUE
    if spec.volatile:
        ctx.volatile = True
    if spec.lazy:
        args = [_Thunk(a, ctx, spec.refs, i < spec.addr) for i, a in enumerate(arg_nodes)]
        takes = array_args(spec, len(args))
        if args and takes != "all" and 0 not in takes and is_array(args[0]()):
            # docs/ARRAYS.md A3: IF(A1:A3>1, ...) is computed once per element;
            # every branch is then needed, so every branch is computed.
            values = [t() for t in args]
            return elementwise(lambda *xs: _apply(spec, ctx, [_const(x) for x in xs]), values)
    else:
        args = []
        for i, a in enumerate(arg_nodes):
            v = _argument(a, ctx, spec.refs, i < spec.addr)
            if isinstance(v, ErrorValue) and not spec.errors:
                return v
            # §8 leftmost: a single-cell ref passed as a 1x1 range still
            # carries a scalar error that must be caught before later args.
            if (not spec.errors and isinstance(v, RangeValue)
                    and v.nrows == 1 and v.ncols == 1):
                cell = v.cell(0, 0)
                if isinstance(cell, ErrorValue):
                    return cell
            args.append(v)
        takes = array_args(spec, len(args))
        if takes != "all":
            lift = [i for i, v in enumerate(args) if i not in takes and is_array(v)]
            if lift:
                return _lifted(spec, ctx, args, lift)
    return _apply(spec, ctx, args)


def _const(x):
    return lambda: x


def _lifted(spec, ctx, args, lift):
    """docs/ARRAYS.md A3/A4: call the function once per element of the lifted
    arguments; an error element is that element's answer."""
    def one(*xs):
        a = list(args)
        for i, x in zip(lift, xs):
            if isinstance(x, ErrorValue) and not spec.errors:
                return x
            a[i] = x
        return _apply(spec, ctx, a)
    return elementwise(one, [args[i] for i in lift])


def _apply(spec, ctx, args):
    try:
        result = spec.fn(ctx, *args) if spec.ctx else spec.fn(*args)
        return normalize(result)
    except (CircularReference, RecursionError, KeyboardInterrupt):
        raise
    except FormulaError as e:
        return e.error
    except ZeroDivisionError:
        return DIV0
    except Exception:
        # A Python exception escaping a function is a bug of that function:
        # the sheet shows #VALUE! and the corpus shows the case as failing.
        return VALUE
