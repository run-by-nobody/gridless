"""The sheet model and recalculation.

A Workbook is a set of named sheets; a sheet is a sparse dict (row, col) -> cell.
A cell holds a value or a formula.  When a formula is set, its tree is read once
for the cells and ranges it mentions: its precedents.  Setting a cell marks
everything that depends on it as stale; get() computes stale cells precedents
first, each once, without recursion (a chain of 100,000 cells is fine).
A loop raises CircularReference naming its cells.

Finding who depends on a cell must not read every formula of the sheet: the
ranges are indexed by bands of rows.  A range is filed under each band it
crosses, and a changed cell asks only its own band.  A range that crosses many
bands (a whole column) is kept apart and always asked.
"""
from .arrays import is_array
from .evaluator import Context, _corners, evaluate_array, shown
from .functions import REGISTRY
from .parser import parse
from .tokenizer import tokenize
from .refs import MAX_COL, MAX_ROW, format_address, parse_address
from .values import (BLANK, SPILL, CircularReference, ErrorValue, RangeValue,
                     normalize)

DEFAULT_SHEET = "Sheet1"
BAND = 128               # rows per band of the index of ranges
TALL = 32                # a range over more bands than this is kept apart


def _is_word(name):
    """True when the whole text is one bare word the tokenizer reads as a name (not a cell, a number, TRUE...)."""
    toks = tokenize(name)
    return len(toks) == 2 and toks[0][0] == "NAME" and toks[0][1] == name


def _bands(r1, r2):
    """The bands a range of rows crosses, or None for a tall one."""
    first, last = (r1 - 1) // BAND, (r2 - 1) // BAND
    return None if last - first >= TALL else range(first, last + 1)


class _Pending(BaseException):
    """A formula being computed read, through its Context (INDIRECT, OFFSET),
    cells that are stale.  The computation is abandoned, those cells are
    computed first, then it starts again: no recursion, however long the chain.
    (BaseException: it must cross the 'except Exception' around functions.)"""

    def __init__(self, keys):
        BaseException.__init__(self)
        self.keys = keys


class _Cell(object):
    __slots__ = ("value", "formula", "tree", "stale", "cells", "areas", "volatile",
                 "dcells", "dareas", "owner", "spill")

    def __init__(self):
        self.value = BLANK
        self.formula = None      # the text, with its '='
        self.tree = None
        self.stale = False
        self.cells = ()          # precedents: keys (sheet, row, col)
        self.areas = ()          # precedents: (sheet, r1, c1, r2, c2)
        self.dcells = ()         # the same, found while computing (INDIRECT, OFFSET):
        self.dareas = ()         # forgotten and found again at every computation
        self.volatile = False
        self.owner = None        # a spill cell: the key of the formula whose array fills it
        self.spill = ()          # a formula whose array spills: the keys it fills (not its own)


class Sheet(object):
    """One sheet.  Use the Workbook to write; .name and .used() are for reading."""

    def __init__(self, name):
        self.name = name
        self.key = name.lower()
        self.cells = {}
        self._extent = None

    def extent(self):
        """(last used row, last used column); (0, 0) for an empty sheet."""
        if self._extent is None:
            mr = mc = 0
            for r, c in self.cells:
                if r > mr:
                    mr = r
                if c > mc:
                    mc = c
            self._extent = (mr, mc)
        return self._extent

    def used(self):
        """Addresses of the cells that hold something, row by row."""
        return [format_address(r, c) for r, c in sorted(self.cells)]


def _precedents(tree, home):
    """(cells, areas) a tree mentions; sheet names lower-cased, None -> home."""
    cells, areas = set(), []
    stack = [tree]
    while stack:
        n = stack.pop()
        kind = n[0]
        if kind == "ref":
            cells.add(((n[1].lower() if n[1] else home), n[2][0], n[2][1]))
        elif kind == "range":
            areas.append(((n[1].lower() if n[1] else home),) + _corners(n))
        elif kind == "span":
            # the start cell is static; the area up to the end is found at run time
            cells.add(((n[1].lower() if n[1] else home), n[2][0], n[2][1]))
            stack.append(n[3])
        elif kind == "bin":
            stack.append(n[2])
            stack.append(n[3])
        elif kind == "un":
            stack.append(n[2])
        elif kind == "pct":
            stack.append(n[1])
        elif kind == "call":
            spec = REGISTRY.get(n[1])
            skip = spec.addr if spec is not None else 0
            for i, a in enumerate(n[2]):
                # an address-only argument (ROW(A1), OFFSET(A1,..)) is not read
                if not (i < skip and a[0] in ("ref", "range")):
                    stack.append(a)
    return cells, areas


class Workbook(object):
    """wb = Workbook(); wb.set("A1", 1); wb.set("A2", "=A1*2"); wb.get("A2") -> 2.0

    set(address, content)   content: number, text, bool, None (clears the cell),
                            an ErrorValue, or text beginning with '=' (a formula)
    set(address, "=x", text=True)   or set_value(address, "=x"): never a formula, the text stays text
    get(address)            the value; BLANK for an empty cell
    get_formula(address)    the formula text, or None
    evaluate(formula)       a formula that lives in no cell
    Addresses: "A1", "$A$1", "Sheet2!B1", "'My sheet'!B1".  A sheet named in
    set() is created; the default sheet is "Sheet1".
    """

    def __init__(self, cells=None):
        self._sheets = {}
        self._order = []
        self._single = {}        # cell key -> set of formula keys that mention it
        self._areas = {}         # sheet key -> {formula key: [(r1, c1, r2, c2), ...]}
        self._bands = {}         # sheet key -> {band: {formula key: how many of its ranges}}
        self._tall = {}          # sheet key -> {formula key: how many tall ranges}
        self._volatile = set()
        self._names = {}         # lower-cased name -> the parsed reference it stands for
        self._path = []          # cells being computed, for loop detection
        self._computing = 0      # > 0 while a cell's formula is being evaluated
        self._onpath = {}
        self.add_sheet(DEFAULT_SHEET)
        if cells:
            for address, content in cells.items():
                self.set(address, content)

    # -- sheets ---------------------------------------------------------------

    @property
    def sheets(self):
        return [self._sheets[k].name for k in self._order]

    def add_sheet(self, name):
        key = name.lower()
        if key in self._sheets:
            return self._sheets[key]
        sh = Sheet(name)
        self._sheets[key] = sh
        self._order.append(key)
        # formulas that pointed at this missing sheet were #REF!: compute them again
        for other in self._sheets.values():
            for cell in other.cells.values():
                if cell.tree is not None:
                    cell.stale = True
        return sh

    def sheet(self, name=None):
        sh = self._find_sheet(name or self._sheets[self._order[0]].name)
        if sh is None:
            raise KeyError("no sheet named %r" % (name,))
        return sh

    def _find_sheet(self, name):
        return self._sheets.get(name.lower())

    def _locate(self, address, sheet, create):
        name, row, col = parse_address(address)
        name = name or sheet or self._sheets[self._order[0]].name
        sh = self._find_sheet(name)
        if sh is None:
            if not create:
                raise KeyError("no sheet named %r" % (name,))
            sh = self.add_sheet(name)
        return sh, row, col

    # -- writing --------------------------------------------------------------

    def set(self, address, content, sheet=None, text=False):
        """text=True stores the content as text even if it begins with '='."""
        if not text and isinstance(content, str) and len(content) > 1 and content.startswith("="):
            tree = parse(content)                    # FormulaSyntaxError: nothing is changed
            sh, row, col = self._locate(address, sheet, True)
            self._install(sh, row, col, BLANK, content, tree)
        else:
            self.set_value(address, content, sheet)

    def set_value(self, address, value, sheet=None):
        value = normalize(value)
        if isinstance(value, RangeValue):
            raise TypeError("a cell holds one value, not a range")
        sh, row, col = self._locate(address, sheet, True)
        if value is BLANK:
            self._remove(sh, row, col)
        else:
            self._install(sh, row, col, value, None, None)

    def define(self, name, target):
        """A defined name: wb.define("rate", "Sheet1!$B$1"), then "=rate*2" reads that cell.

        target is a cell or a range, written as a reference (no formula).  Names ignore
        case and cannot look like a cell (A1, XFE1 are cells).  A name is read each time
        its formula is computed, so defining it again changes every formula that uses it.
        Raises ValueError for a bad name or a target that is not a reference."""
        if not _is_word(name):
            raise ValueError("not a name: %r" % (name,))
        tree = parse("=" + target)
        if tree[0] not in ("ref", "range"):
            raise ValueError("a name must refer to a cell or a range: %r" % (target,))
        self._names[name.lower()] = tree
        self._refresh_volatile()

    def clear(self, address, sheet=None):
        self.set_value(address, None, sheet)

    def _file(self, sk, fkey, rect, n):
        """File (n = 1) or unfile (n = -1) one range of a formula in the index."""
        bands = _bands(rect[0], rect[2])
        if bands is None:
            where = [self._tall.setdefault(sk, {})]
        else:
            idx = self._bands.setdefault(sk, {})
            where = [idx.setdefault(b, {}) for b in bands]
        for d in where:
            left = d.get(fkey, 0) + n
            if left > 0:
                d[fkey] = left
            else:
                d.pop(fkey, None)

    def _forget(self, key, cell):
        for k in cell.cells:
            s = self._single.get(k)
            if s is not None:
                s.discard(key)
                if not s:
                    del self._single[k]
        for sk in set(a[0] for a in cell.areas) | set(a[0] for a in cell.dareas):
            d = self._areas.get(sk)
            if d is not None:
                for rect in d.pop(key, ()):          # static and dynamic ranges alike
                    self._file(sk, key, rect, -1)
        cell.cells, cell.areas = (), ()
        self._forget_dynamic(key, cell)
        self._volatile.discard(key)

    def _forget_dynamic(self, key, cell):
        if cell.dcells:
            for k in cell.dcells:
                s = self._single.get(k)
                if s is not None:
                    s.discard(key)
                    if not s:
                        del self._single[k]
            cell.dcells = ()
        if cell.dareas:
            for a in cell.dareas:
                rects = self._areas.get(a[0], {}).get(key)
                if rects is not None and a[1:] in rects:
                    rects.remove(a[1:])
                    self._file(a[0], key, a[1:], -1)
                    if not rects:
                        del self._areas[a[0]][key]
            cell.dareas = ()

    def _unspill(self, key, cell):
        """Remove the cells a formula's array filled (only those still its own)."""
        if not cell.spill:
            return
        sh = self._sheets[key[0]]
        for rc in cell.spill:
            sc = sh.cells.get(rc)
            if sc is not None and sc.owner == key:
                del sh.cells[rc]
                sh._extent = None
                self._mark_dependents((key[0], rc[0], rc[1]))
        cell.spill = ()

    def _release(self, key, cell):
        """A user writes into a spill cell: its formula must answer again (#SPILL!)."""
        if cell.owner is None:
            return
        owner_key = cell.owner
        cell.owner = None
        owner = self._cell(owner_key)
        if owner is not None:
            owner.stale = True
            self._mark_dependents(owner_key)

    def _install(self, sh, row, col, value, formula, tree):
        key = (sh.key, row, col)
        cell = sh.cells.get((row, col))
        if cell is None:
            cell = sh.cells[(row, col)] = _Cell()
            sh._extent = None
        else:
            self._release(key, cell)
            if tree is None:
                # a value replaces the formula: its array goes now; a new formula keeps
                # the cells it filled until it is computed, so their readers still see them
                self._unspill(key, cell)
            self._forget(key, cell)
        cell.value, cell.formula, cell.tree = value, formula, tree
        cell.volatile = False
        cell.stale = tree is not None
        if tree is not None:
            cells, areas = _precedents(tree, sh.key)
            cell.cells, cell.areas = cells, areas
            for k in cells:
                self._single.setdefault(k, set()).add(key)
            for a in areas:
                self._areas.setdefault(a[0], {}).setdefault(key, []).append(a[1:])
                self._file(a[0], key, a[1:], 1)
        self._mark_dependents(key)

    def _remove(self, sh, row, col):
        key = (sh.key, row, col)
        cell = sh.cells.pop((row, col), None)
        if cell is None:
            return
        sh._extent = None
        self._release(key, cell)
        self._unspill(key, cell)
        self._forget(key, cell)
        self._mark_dependents(key)

    def _dependents(self, key):
        out = list(self._single.get(key, ()))
        cell = self._cell(key)
        if cell is not None and cell.spill:
            # the cells an array fills change with the array: their readers go stale too
            for rc in cell.spill:
                out.extend(self._dependents((key[0], rc[0], rc[1])))
        areas = self._areas.get(key[0])
        if areas:
            row, col = key[1], key[2]
            near = self._bands.get(key[0], {}).get((row - 1) // BAND, ())
            tall = self._tall.get(key[0], ())
            for fkey in (list(near) + list(tall) if tall else near):
                for r1, c1, r2, c2 in areas.get(fkey, ()):
                    if r1 <= row <= r2 and c1 <= col <= c2:
                        out.append(fkey)
                        break
        return out

    def _cell(self, key):
        sh = self._sheets.get(key[0])
        return None if sh is None else sh.cells.get((key[1], key[2]))

    def _mark_dependents(self, key):
        stack = [key]
        while stack:
            for d in self._dependents(stack.pop()):
                cell = self._cell(d)
                if cell is not None and not cell.stale:
                    cell.stale = True
                    stack.append(d)

    def _dynamic_dep(self, key, sh, r1, c1, r2, c2, read=True):
        """Cells read through the Context (INDIRECT, OFFSET) become precedents of
        the cell being computed, until its next computation.  If some of them are
        stale and a computation is running, it is abandoned (_Pending) and comes
        back after them.  read=False: only the dependency (ISFORMULA reads no value)."""
        cell = self._cell(key) if key is not None else None
        if cell is None:
            return
        if (r1, c1) == (r2, c2):
            k = (sh.key, r1, c1)
            if k == key:
                if read:
                    raise self._loop(key)    # INDIRECT("A1") written in A1
                return                       # asking about oneself (ISFORMULA) is no dependency
            if k not in cell.cells and k not in cell.dcells:
                if not cell.dcells:
                    cell.dcells = set()
                cell.dcells.add(k)
                self._single.setdefault(k, set()).add(key)
            if read and self._computing:
                p = sh.cells.get((r1, c1))
                if p is not None and p.stale:
                    raise _Pending([k])
        else:
            a = (sh.key, r1, c1, r2, c2)
            if a not in cell.areas and a not in cell.dareas:
                if not cell.dareas:
                    cell.dareas = []
                cell.dareas.append(a)
                self._areas.setdefault(sh.key, {}).setdefault(key, []).append(a[1:])
                self._file(sh.key, key, a[1:], 1)
            if read and self._computing:
                if sh.key == key[0] and r1 <= key[1] <= r2 and c1 <= key[2] <= c2:
                    raise self._loop(key)    # the range holds the cell that asks
                stale = [(sh.key, rc[0], rc[1]) for rc, p in sh.cells.items()
                         if p.stale and r1 <= rc[0] <= r2 and c1 <= rc[1] <= c2]
                if stale:
                    stale.sort()
                    raise _Pending(stale)

    def _still_stale(self, keys):
        for k in keys:
            p = self._cell(k)
            if p is not None and p.stale:
                yield k

    # -- reading --------------------------------------------------------------

    def get(self, address, sheet=None):
        sh, row, col = self._locate(address, sheet, False)
        self._refresh_volatile()
        return self._read(sh, row, col)

    def get_formula(self, address, sheet=None):
        sh, row, col = self._locate(address, sheet, False)
        cell = sh.cells.get((row, col))
        return None if cell is None else cell.formula

    def evaluate(self, formula, sheet=None):
        """Compute a formula that lives in no cell, on the default (or given) sheet."""
        tree = parse(formula)
        self._refresh_volatile()
        return shown(evaluate_array(tree, Context(self, self.sheet(sheet))))

    def recalculate(self):
        """Compute every stale cell now.  Cells outside a loop are computed even
        when a loop exists; then the first CircularReference found is raised."""
        self._refresh_volatile()
        first = None
        for sk in self._order:
            sh = self._sheets[sk]
            for (row, col), cell in list(sh.cells.items()):
                if cell.stale:
                    try:
                        self._ensure((sk, row, col))
                    except CircularReference as e:
                        first = first or e
        if first is not None:
            raise first

    def _refresh_volatile(self):
        for key in list(self._volatile):
            cell = self._cell(key)
            if cell is not None and not cell.stale:
                cell.stale = True
                self._mark_dependents(key)

    def _read(self, sh, row, col):
        cell = sh.cells.get((row, col))
        if cell is None:
            return BLANK
        if cell.stale:
            self._ensure((sh.key, row, col))
        elif cell.owner is not None:
            owner = self._cell(cell.owner)
            if owner is not None and owner.stale:
                self._ensure(cell.owner)
                cell = sh.cells.get((row, col))
                return BLANK if cell is None else cell.value
        return cell.value

    def _range(self, sh, r1, c1, r2, c2):
        """RangeValue of a rectangle.  Whole columns/rows keep their declared
        size but store only the used part of the sheet."""
        nrows, ncols = r2 - r1 + 1, c2 - c1 + 1
        er, ec = r2, c2
        if r2 == MAX_ROW or c2 == MAX_COL:
            mr, mc = sh.extent()
            if r2 == MAX_ROW:
                er = min(r2, max(mr, r1 - 1))
            if c2 == MAX_COL:
                ec = min(c2, max(mc, c1 - 1))
        cells, read = sh.cells, self._read
        rows = []
        for r in range(r1, er + 1):
            line = []
            for c in range(c1, ec + 1):
                cell = cells.get((r, c))
                if cell is None:
                    line.append(BLANK)
                elif cell.stale or cell.owner is not None:
                    line.append(read(sh, r, c))
                else:
                    line.append(cell.value)
            rows.append(line)
        return RangeValue(rows, sheet=sh.name, row=r1, col=c1, nrows=nrows, ncols=ncols)

    # -- recalculation --------------------------------------------------------

    def _stale_precedents(self, key):
        cell = self._cell(key)
        for k in list(cell.cells):
            p = self._cell(k)
            if p is not None:
                if p.owner is not None:
                    # a spill cell is as stale as the formula that fills it
                    if self._stale_key(p.owner):
                        yield p.owner
                elif p.stale:
                    yield k
        for sk, r1, c1, r2, c2 in list(cell.areas):
            sh = self._sheets.get(sk)
            if sh is None:
                continue
            if (r2 - r1 + 1) * (c2 - c1 + 1) <= len(sh.cells):
                coords = ((r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1))
            else:
                coords = [rc for rc in sh.cells if r1 <= rc[0] <= r2 and c1 <= rc[1] <= c2]
            for rc in coords:
                p = sh.cells.get(rc)
                if p is not None:
                    if p.owner is not None:
                        if self._stale_key(p.owner):
                            yield p.owner
                    elif p.stale:
                        yield (sk, rc[0], rc[1])

    def _stale_key(self, key):
        o = self._cell(key)
        return o is not None and o.stale

    def _name(self, key):
        return format_address(key[1], key[2], self._sheets[key[0]].name)

    def _loop(self, key):
        start = self._onpath[key]
        return CircularReference([self._name(k) for k in self._path[start:]] + [self._name(key)])

    def _ensure(self, key):
        """Compute a stale cell after its stale precedents: an explicit stack,
        so depth is not limited by Python's recursion."""
        cell = self._cell(key)
        if cell is None or not cell.stale:
            return
        path, onpath = self._path, self._onpath
        if key in onpath:
            raise self._loop(key)
        base = len(path)
        try:
            onpath[key] = len(path)
            path.append(key)
            stack = [(key, self._stale_precedents(key))]
            while stack:
                k, pending = stack[-1]
                deeper = None
                for p in pending:
                    if p in onpath:
                        raise self._loop(p)
                    deeper = p
                    break
                if deeper is not None:
                    onpath[deeper] = len(path)
                    path.append(deeper)
                    stack.append((deeper, self._stale_precedents(deeper)))
                    continue
                try:
                    self._compute(k)
                except _Pending as e:
                    # k read stale cells at run time: they go first, then k again
                    stack[-1] = (k, self._still_stale(e.keys))
                    continue
                stack.pop()
                path.pop()
                del onpath[k]
        finally:
            for k in path[base:]:
                onpath.pop(k, None)
            del path[base:]

    def _compute(self, key):
        sh = self._sheets[key[0]]
        cell = sh.cells.get((key[1], key[2]))
        if cell is None or cell.tree is None:
            return
        self._forget_dynamic(key, cell)
        ctx = Context(self, sh, key[1], key[2], key)
        self._computing += 1
        try:
            whole = evaluate_array(cell.tree, ctx)
        finally:
            self._computing -= 1
        self._unspill(key, cell)
        value = shown(whole)
        if is_array(whole) and not whole.is_reference:
            value = self._spill(key, cell, sh, whole, value)
        cell.value = value
        cell.stale = False
        if ctx.volatile:
            cell.volatile = True
            self._volatile.add(key)

    def _spill(self, key, cell, sh, arr, first):
        """Fill the cells next to a formula's cell with its array (docs/ARRAYS.md A6).
        The cell keeps the top left; when another cell is in the way, the answer is
        #SPILL! and nothing is filled.  Returns what the formula's cell shows."""
        r0, c0 = key[1], key[2]
        if r0 + arr.nrows - 1 > MAX_ROW or c0 + arr.ncols - 1 > MAX_COL:
            return SPILL
        rcs = [(r0 + i, c0 + j) for i in range(arr.nrows) for j in range(arr.ncols)
               if i or j]
        blockers = [rc for rc in rcs if rc in sh.cells]
        if blockers:
            # the answer depends on those cells: when one is cleared, this formula is computed again
            cell.dcells = tuple((sh.key,) + rc for rc in rcs)
            for k in cell.dcells:
                self._single.setdefault(k, set()).add(key)
            return SPILL
        for i in range(arr.nrows):
            for j in range(arr.ncols):
                if i or j:
                    v = arr.rows[i][j]
                    sc = _Cell()
                    sc.value = 0.0 if v is BLANK else v
                    sc.owner = key
                    sh.cells[(r0 + i, c0 + j)] = sc
        sh._extent = None
        cell.spill = tuple(rcs)
        for rc in rcs:
            self._mark_dependents((key[0], rc[0], rc[1]))
        return first


def evaluate(formula, cells=None, sheet=None):
    """One call: a formula and the cells it reads -> its value.

        evaluate("=A1+B1", {"A1": 1, "B1": "=A1*2"})         # 3.0
        evaluate("=Sheet2!A1&\"!\"", {"Sheet2!A1": "hi"})    # 'hi!'

    Returns a float, str, bool or ErrorValue.  Raises FormulaSyntaxError when the
    text is not a formula and CircularReference when the cells loop.
    gridless.display(value) gives the canonical text of the result.
    """
    return Workbook(cells).evaluate(formula, sheet)
