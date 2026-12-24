"""The six value types of Gridless and the coercion rules between them.

number = float (always), text = str, boolean = bool, blank = BLANK,
error = ErrorValue, range = RangeValue.  Nothing else crosses a function
boundary.  bool is tested BEFORE float everywhere: Python says True == 1.
"""
import math
import re
from decimal import Decimal


class _Blank(object):
    """The value of an empty cell.  One instance only: BLANK."""
    __slots__ = ()
    _inst = None

    def __new__(cls):
        if cls._inst is None:
            cls._inst = object.__new__(cls)
        return cls._inst

    def __repr__(self):
        return "BLANK"

    def __bool__(self):
        return False


BLANK = _Blank()


class ErrorValue(object):
    """A spreadsheet error value such as #DIV/0!.  Compare with ==."""
    __slots__ = ("code",)

    def __init__(self, code):
        self.code = code

    @staticmethod
    def of(code):
        """The singleton for a code: ErrorValue.of("#N/A") is NA.  KeyError if unknown."""
        return ERRORS[code.upper()]

    def __eq__(self, other):
        return isinstance(other, ErrorValue) and other.code == self.code

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(("ErrorValue", self.code))

    def __repr__(self):
        return self.code

    __str__ = __repr__


NULL = ErrorValue("#NULL!")
DIV0 = ErrorValue("#DIV/0!")
VALUE = ErrorValue("#VALUE!")
REF = ErrorValue("#REF!")
NAME = ErrorValue("#NAME?")
NUM = ErrorValue("#NUM!")
NA = ErrorValue("#N/A")
SPILL = ErrorValue("#SPILL!")     # a computed array whose neighbour cells are not free
ERRORS = dict((e.code, e) for e in (NULL, DIV0, VALUE, REF, NAME, NUM, NA, SPILL))


class FormulaError(Exception):
    """Raise inside a function to return an error value: raise FormulaError(NA)."""

    def __init__(self, error):
        Exception.__init__(self, error.code)
        self.error = error


class FormulaSyntaxError(ValueError):
    """The text is not a formula.  .pos is the offset of the problem."""

    def __init__(self, message, pos=None):
        ValueError.__init__(self, message if pos is None else "%s (at %d)" % (message, pos))
        self.pos = pos


class CircularReference(Exception):
    """Cells that depend on themselves.  .cells names the loop in order, the
    first cell repeated at the end: ['Sheet1!A1', 'Sheet1!B1', 'Sheet1!A1']."""

    def __init__(self, cells):
        Exception.__init__(self, "circular reference: " + " -> ".join(cells))
        self.cells = list(cells)


class RangeValue(object):
    """A rectangle of scalars: .rows is a list of lists (row by row).

    .nrows / .ncols are the DECLARED size.  For a whole column or row (A:A, 1:3)
    .rows holds only the used part of the sheet; .cell() outside it is BLANK.
    When it comes from a reference, .sheet, .row and .col give the top left
    cell (1-based); they are None for an array constant or a computed array.
    """
    __slots__ = ("rows", "nrows", "ncols", "sheet", "row", "col")

    def __init__(self, rows, sheet=None, row=None, col=None, nrows=None, ncols=None):
        self.rows = [list(r) for r in rows]
        self.nrows = len(self.rows) if nrows is None else nrows
        self.ncols = (len(self.rows[0]) if self.rows else 0) if ncols is None else ncols
        self.sheet = sheet
        self.row = row
        self.col = col

    @property
    def is_reference(self):
        return self.row is not None

    def flat(self):
        """Every stored value, row by row, as a list."""
        return [v for r in self.rows for v in r]

    def cell(self, r, c):
        """The value at row r, column c, both 0-based.  BLANK outside the stored part."""
        if 0 <= r < len(self.rows) and 0 <= c < len(self.rows[r]):
            return self.rows[r][c]
        return BLANK

    def __iter__(self):
        return iter(self.rows)

    def __len__(self):
        return self.nrows * self.ncols

    def __eq__(self, other):
        return isinstance(other, RangeValue) and other.rows == self.rows

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return "RangeValue(%r)" % (self.rows,)


def is_error(v):
    return isinstance(v, ErrorValue)


def is_number(v):
    """A real number value (a boolean is NOT a number)."""
    return isinstance(v, float) and not isinstance(v, bool)


def normalize(v):
    """Bring a Python value returned by a function or given by a caller into
    the six types: int -> float, None -> BLANK, nan/inf -> #NUM!, list -> RangeValue."""
    if isinstance(v, bool) or isinstance(v, str):
        return v
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return NUM
        return v
    if isinstance(v, int):
        try:
            return float(v)
        except OverflowError:
            return NUM
    if v is None or v is BLANK:
        return BLANK
    if isinstance(v, (ErrorValue, RangeValue)):
        return v
    if isinstance(v, (list, tuple)):
        rows = v if v and isinstance(v[0], (list, tuple)) else [v]
        return RangeValue([[normalize(x) for x in r] for r in rows])
    raise TypeError("not a spreadsheet value: %r" % (v,))


_NUM_TEXT = re.compile(r"^\s*([+-]?)\s*(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)\s*(%?)\s*$")


def text_to_number(s):
    """'3' -> 3.0, ' -1.5e3 ' -> -1500.0, '50%' -> 0.5; None when the text
    does not read as a number ('' included)."""
    m = _NUM_TEXT.match(s)
    if not m:
        return None
    try:
        x = float(m.group(2))
    except ValueError:
        return None
    if math.isinf(x):
        return None
    if m.group(1) == "-":
        x = -x
    if m.group(3):
        x /= 100.0
    return x


def to_number(v):
    """Coercion to a number.  RETURNS an ErrorValue when impossible (never raises):
    "3" -> 3.0, "abc" -> VALUE, True -> 1.0, BLANK -> 0.0, an error -> itself."""
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, float):
        return v
    if v is BLANK:
        return 0.0
    if isinstance(v, str):
        x = text_to_number(v)
        return VALUE if x is None else x
    if isinstance(v, ErrorValue):
        return v
    if isinstance(v, int):
        return float(v)
    return VALUE          # a range where one value is expected


def number_to_text(x):
    """Shortest text of a number, 15 significant digits: 1.0 -> '1',
    0.1+0.2 -> '0.3', 1e20 -> '1E+20'."""
    if x == 0:
        return "0"
    s = "%.15g" % x
    if "e" in s:
        mant, exp = s.split("e")
        e = int(exp)
        if -10 < e < 0:
            return format(Decimal(s), "f")
        return "%sE%s%02d" % (mant, "+" if e >= 0 else "-", abs(e))
    return s


def to_text(v):
    """Coercion to text (what & does).  An error comes back as itself."""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, str):
        return v
    if isinstance(v, float):
        return number_to_text(v)
    if v is BLANK:
        return ""
    if isinstance(v, ErrorValue):
        return v
    if isinstance(v, int):
        return number_to_text(float(v))
    return VALUE


def to_bool(v):
    """Coercion to a boolean: number -> (x != 0), 'TRUE'/'false' text -> bool,
    other text -> VALUE, blank -> False, an error -> itself."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (float, int)):
        return v != 0
    if v is BLANK:
        return False
    if isinstance(v, str):
        u = v.strip().upper()
        if u == "TRUE":
            return True
        if u == "FALSE":
            return False
        return VALUE
    if isinstance(v, ErrorValue):
        return v
    return VALUE


def _rank(v):
    if isinstance(v, bool):
        return 2
    if isinstance(v, str):
        return 1
    return 0


def compare(a, b):
    """-1, 0 or 1.  Never coerces across types: number < text < boolean.
    Text ignores case.  Blank takes the type of the other side.  Numbers are
    compared on 15 significant digits, so 0.1+0.2 = 0.3 is TRUE."""
    if a is BLANK and b is BLANK:
        return 0
    if a is BLANK:
        a = False if isinstance(b, bool) else ("" if isinstance(b, str) else 0.0)
    if b is BLANK:
        b = False if isinstance(a, bool) else ("" if isinstance(a, str) else 0.0)
    ra, rb = _rank(a), _rank(b)
    if ra != rb:
        return -1 if ra < rb else 1
    if ra == 1:
        a, b = a.casefold(), b.casefold()
    elif ra == 0 and a != b:
        a, b = float("%.15g" % a), float("%.15g" % b)    # numbers compare on 15 significant digits
    return (a > b) - (a < b)


def display(v):
    """The one canonical text of a result, for comparing and printing:
    3.0 -> '3', True -> 'TRUE', NA -> '#N/A', BLANK -> '', text unchanged."""
    if isinstance(v, RangeValue):
        return "{" + ";".join(",".join(_in_array(x) for x in r) for r in v.rows) + "}"
    if isinstance(v, ErrorValue):
        return v.code
    return to_text(v)


def _in_array(v):
    if isinstance(v, str):
        return '"' + v.replace('"', '""') + '"'
    return display(v)
