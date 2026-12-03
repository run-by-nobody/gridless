"""Cell addresses: 'A1' <-> (row, col), both 1-based.  Grid limits are the
published ones: 1,048,576 rows by 16,384 columns (XFD)."""
import re

MAX_ROW = 1048576
MAX_COL = 16384

_SHEET_PART = r"(?:(?:'((?:[^']|'')+)'|([^'!]+))!)?"
_ADDR = re.compile(r"^" + _SHEET_PART + r"\$?([A-Za-z]{1,3})\$?(\d+)$")
_AREA = re.compile(r"^" + _SHEET_PART + r"\$?([A-Za-z]{1,3})\$?(\d+):\$?([A-Za-z]{1,3})\$?(\d+)$")
_COLS = re.compile(r"^" + _SHEET_PART + r"\$?([A-Za-z]{1,3}):\$?([A-Za-z]{1,3})$")
_ROWS = re.compile(r"^" + _SHEET_PART + r"\$?(\d+):\$?(\d+)$")
_PLAIN_SHEET = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
_LOOKS_LIKE_CELL = re.compile(r"^[A-Za-z]{1,3}\d+$")


def col_to_index(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def index_to_col(n):
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def in_grid(row, col):
    return 1 <= row <= MAX_ROW and 1 <= col <= MAX_COL


def _sheet_of(m):
    return m.group(1).replace("''", "'") if m.group(1) else m.group(2)


def parse_address(text):
    """'B3' -> (None, 3, 2); 'Sheet2!$B$3' -> ('Sheet2', 3, 2).  ValueError if not a cell."""
    m = _ADDR.match(text.strip())
    if not m:
        raise ValueError("not a cell address: %r" % (text,))
    row, col = int(m.group(4)), col_to_index(m.group(3))
    if not in_grid(row, col):
        raise ValueError("outside the grid: %r" % (text,))
    return _sheet_of(m), row, col


def parse_area(text):
    """'A1:B3' -> (None, 1, 1, 3, 2); a single cell gives a 1x1 area;
    'A:C' and '2:5' give whole columns and rows.  ValueError if not a reference."""
    text = text.strip()
    m = _COLS.match(text)
    if m:                                   # 'A:C' -> the whole columns
        c1, c2 = sorted((col_to_index(m.group(3)), col_to_index(m.group(4))))
        if c2 > MAX_COL:
            raise ValueError("outside the grid: %r" % (text,))
        return _sheet_of(m), 1, c1, MAX_ROW, c2
    m = _ROWS.match(text)
    if m:                                   # '2:5' -> the whole rows
        r1, r2 = sorted((int(m.group(3)), int(m.group(4))))
        if r1 < 1 or r2 > MAX_ROW:
            raise ValueError("outside the grid: %r" % (text,))
        return _sheet_of(m), r1, 1, r2, MAX_COL
    m = _AREA.match(text)
    if not m:
        sheet, row, col = parse_address(text)
        return sheet, row, col, row, col
    r1, c1 = int(m.group(4)), col_to_index(m.group(3))
    r2, c2 = int(m.group(6)), col_to_index(m.group(5))
    if not (in_grid(r1, c1) and in_grid(r2, c2)):
        raise ValueError("outside the grid: %r" % (text,))
    return _sheet_of(m), min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)


def quote_sheet(name):
    if _PLAIN_SHEET.match(name) and not _LOOKS_LIKE_CELL.match(name):
        return name
    return "'" + name.replace("'", "''") + "'"


def format_address(row, col, sheet=None):
    a = index_to_col(col) + str(row)
    return a if sheet is None else quote_sheet(sheet) + "!" + a
