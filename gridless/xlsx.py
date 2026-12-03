"""Read an .xlsx file with the standard library only: zipfile and xml.etree.

    from gridless.xlsx import load, read, check
    wb = load("book.xlsx")            # a gridless.Workbook: values and formulas
    wb = load("book_unzipped/")       # the same file as a folder of its XML parts
    book = read("book.xlsx")          # the same, plus what the file said beside it
    book.cached                       # {(sheet, row, col): value the file stored for a formula}
    book.skipped                      # [(address, formula text, why)]: kept as their cached value
    report = check(book)              # recompute every formula, compare with the cached value
    report.same, report.total, report.different

What is read: sheets in workbook order, numbers, text (shared strings with
rich-text runs joined and phonetic runs dropped, inline strings, formula
strings), booleans, errors, ISO dates (t="d"), formulas, shared formulas
(expanded on the parse tree, never with a regex), the 1904 date flag.

What is not: styles beyond "is this a date", defined names, tables, array
formulas over several cells (the first cell gets the formula, the others keep
their cached value), data tables, charts, anything encrypted, .xls and .xlsb.

Two rules worth knowing:

- Parts are found through the relationships (_rels), never by a guessed name:
  a workbook is not obliged to live at xl/workbook.xml.
- The engine has one date system, 1900 (DESIGN, decision dc_44102d0fc6a0).  In
  a 1904 file a stored date is 1462 days smaller, so a number in a cell whose
  format shows a day or a year is moved by +1462 while loading.  Durations and
  plain numbers are left alone.  `book.date1904` says the file was such a file.

About `check`: a cached value only says something about the ENGINE when a real
spreadsheet program wrote it.  A file zipped by a test proves the reader.
"""
import os
import re
import zipfile
from datetime import date, datetime
from xml.etree import ElementTree as ET

from .parser import parse, to_formula
from .refs import MAX_COL, MAX_ROW, col_to_index, format_address
from .values import BLANK, REF, VALUE, CircularReference, ErrorValue, FormulaSyntaxError
from .workbook import Workbook

__all__ = ["load", "read", "check", "Book", "Report", "XlsxError", "shift_formula"]

DATE_SHIFT_1904 = 1462.0


class XlsxError(ValueError):
    """The file is not an .xlsx workbook we can read; the message says which part."""


class Book(object):
    """What `read` answers.  `.workbook` is ready to compute."""

    def __init__(self):
        self.workbook = None
        self.sheets = []         # names, in the order of the file
        self.date1904 = False
        self.cached = {}         # (sheet name, row, col) -> value stored beside a formula
        self.skipped = []        # (address, formula text, reason)
        self.error_codes = {}    # (sheet name, row, col) -> error text as stored ("#CALC!" too)
        self.formulas = 0        # formulas installed in the workbook


class Report(object):
    """What `check` answers: `same` of `total` formulas give the value the file stored."""

    def __init__(self):
        self.total = 0
        self.same = 0
        self.different = []      # (address, formula, cached, computed)

    def line(self):
        return "%d of %d cached values recomputed" % (self.same, self.total)


# -- XML helpers: the files use one main namespace, or its "strict" twin; we
# -- match on local names so both read the same.

def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _children(el, name):
    return [c for c in el if _local(c.tag) == name]


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _attr(el, name):
    """An attribute by local name: r:id is found as 'id' whatever the prefix maps to."""
    v = el.get(name)
    if v is not None:
        return v
    for k, v in el.attrib.items():
        if _local(k) == name:
            return v
    return None


def _truthy(text):
    return text is not None and text.strip().lower() in ("1", "true", "on")


_ESCAPE = re.compile(r"_x([0-9A-Fa-f]{4})_")


def _unescape(text):
    """'_x000D_' is how the format writes a character XML cannot carry."""
    if "_x" not in text:
        return text
    return _ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), text)


def _parse_xml(zf, name):
    try:
        data = zf.read(name)
    except KeyError:
        raise XlsxError("part missing from the file: %s" % name)
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise XlsxError("%s is not well-formed XML: %s" % (name, e))


def _resolve(base, target):
    """A relationship target, relative to the part that holds it, as a zip name."""
    if target.startswith("/"):
        parts = target[1:].split("/")
    else:
        parts = base.split("/")[:-1] + target.split("/")
    out = []
    for p in parts:
        if p == "..":
            if out:
                out.pop()
        elif p and p != ".":
            out.append(p)
    return "/".join(out)


def _rels(zf, part):
    """{id: (type, zip name)} for the relationships of a part ('' = the package)."""
    folder, _, name = part.rpartition("/")
    path = (folder + "/" if folder else "") + "_rels/" + name + ".rels"
    if path not in zf.namelist():
        return {}
    out = {}
    for r in _parse_xml(zf, path):
        if _local(r.tag) != "Relationship" or r.get("TargetMode") == "External":
            continue
        out[r.get("Id")] = (r.get("Type", ""), _resolve(part, r.get("Target", "")))
    return out


def _of_type(rels, kind):
    for typ, target in rels.values():
        if typ.endswith("/" + kind):
            return target
    return None


# -- shared strings ----------------------------------------------------------

def _string_item(el):
    """The text of an <si> or <is>: a plain <t>, or the <t> of every run <r>.
    Phonetic runs (<rPh>) are a reading aid, not content."""
    parts = []
    for c in el:
        name = _local(c.tag)
        if name == "t":
            parts.append(c.text or "")
        elif name == "r":
            for t in _children(c, "t"):
                parts.append(t.text or "")
    return _unescape("".join(parts))


def _shared_strings(zf, part):
    if part is None or part not in zf.namelist():
        return []
    return [_string_item(si) for si in _children(_parse_xml(zf, part), "si")]


# -- styles: only one question, "does this cell show a date?" ------------------

# Built-in formats that show a day, a month or a year (14-17, 22 everywhere;
# 27-31, 34-36 and 50-58 are the East Asian date formats).  18-21 and 45-47
# are times of day or durations: no calendar, no shift.
_BUILTIN_DATES = frozenset([14, 15, 16, 17, 22, 27, 28, 29, 30, 31, 34, 35, 36,
                            50, 51, 52, 53, 54, 55, 56, 57, 58])
_QUOTED = re.compile(r'"[^"]*"|\\.|\[[^\]]*\]|_.|\*.')


def _is_date_format(code):
    """A custom format shows a calendar date when, outside quotes and brackets,
    it holds a day or a year letter.  'm' alone is ambiguous (month or minute)
    and is not enough; 'General' holds none."""
    bare = _QUOTED.sub("", code).lower()
    return "d" in bare or "y" in bare


def _date_styles(zf, part):
    """The set of style indexes (the s attribute of a cell) that show a date."""
    if part is None or part not in zf.namelist():
        return frozenset()
    root = _parse_xml(zf, part)
    custom = {}
    fmts = _child(root, "numFmts")
    if fmts is not None:
        for f in _children(fmts, "numFmt"):
            try:
                custom[int(f.get("numFmtId"))] = f.get("formatCode", "")
            except (TypeError, ValueError):
                pass
    out = set()
    xfs = _child(root, "cellXfs")
    if xfs is not None:
        for i, xf in enumerate(_children(xfs, "xf")):
            try:
                n = int(xf.get("numFmtId", "0"))
            except ValueError:
                continue
            if n in custom:
                if _is_date_format(custom[n]):
                    out.add(i)
            elif n in _BUILTIN_DATES:
                out.add(i)
    return frozenset(out)


# -- formulas ----------------------------------------------------------------

_PREFIX = re.compile(r"_xl(?:fn|ws|udf)\.", re.I)


def _clean_formula(text):
    """Newer functions are stored as _xlfn.IFNA(...): the prefix is storage, not
    part of the name.  Text between double quotes is left untouched."""
    if "_xl" not in text.lower():
        return text
    parts = text.split('"')
    for i in range(0, len(parts), 2):
        parts[i] = _PREFIX.sub("", parts[i])
    return '"'.join(parts)


def _shift_corner(c, drow, dcol):
    row, col, abs_row, abs_col = c
    if row is not None and not abs_row:
        row += drow
        if not 1 <= row <= MAX_ROW:
            return None
    if col is not None and not abs_col:
        col += dcol
        if not 1 <= col <= MAX_COL:
            return None
    return (row, col, abs_row, abs_col)


def _shift(node, drow, dcol):
    kind = node[0]
    if kind == "ref":
        c = _shift_corner(node[2], drow, dcol)
        return ("err", REF) if c is None else ("ref", node[1], c)
    if kind == "range":
        a, b = _shift_corner(node[2], drow, dcol), _shift_corner(node[3], drow, dcol)
        return ("err", REF) if a is None or b is None else ("range", node[1], a, b)
    if kind == "call":
        return ("call", node[1], [_shift(a, drow, dcol) for a in node[2]])
    if kind == "un":
        return ("un", node[1], _shift(node[2], drow, dcol))
    if kind == "pct":
        return ("pct", _shift(node[1], drow, dcol))
    if kind == "bin":
        return ("bin", node[1], _shift(node[2], drow, dcol), _shift(node[3], drow, dcol))
    return node                       # num, str, bool, err, name, missing, array


def shift_formula(formula, drow, dcol):
    """The formula as it reads `drow` rows down and `dcol` columns right: what
    filling a cell down does.  Relative references move, $ ones stay, a
    reference pushed off the grid becomes #REF!.

        shift_formula("=A1+$B$1", 2, 0)  ->  "=A3+$B$1"
    """
    return to_formula(_shift(parse(formula), drow, dcol))


# -- cells -------------------------------------------------------------------

_REF = re.compile(r"^\$?([A-Za-z]{1,3})\$?(\d+)$")
_EPOCH = date(1899, 12, 30).toordinal()


def _cell_position(ref):
    m = _REF.match(ref)
    if not m:
        raise XlsxError("not a cell reference: %r" % (ref,))
    return int(m.group(2)), col_to_index(m.group(1))


def _iso_serial(text):
    """t="d": an ISO 8601 date or date-time, as a 1900-system serial."""
    text = text.strip().rstrip("Z")
    try:
        if "T" in text:
            d = datetime.fromisoformat(text)
            days = d.toordinal() - _EPOCH
            frac = (d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6) / 86400.0
        else:
            days, frac = date.fromisoformat(text).toordinal() - _EPOCH, 0.0
    except ValueError:
        return None
    if days < 61:                     # before 1 Mar 1900 the phantom 29 Feb shifts the count
        days -= 1
    return float(days) + frac


def _error(code):
    try:
        return ErrorValue.of(code)
    except (KeyError, ValueError):
        return VALUE                  # #SPILL!, #CALC!, #GETTING_DATA: not ours yet


def _value(c, strings, shift):
    """The stored value of a <c> element, as an engine value (BLANK if none)."""
    typ = c.get("t", "n")
    if typ == "inlineStr":
        el = _child(c, "is")
        return _string_item(el) if el is not None else BLANK
    v = _child(c, "v")
    if v is None or v.text is None:
        return "" if typ == "str" and v is not None else BLANK
    text = v.text
    if typ == "s":
        try:
            return strings[int(text)]
        except (ValueError, IndexError):
            raise XlsxError("cell %s points at shared string %r, which does not exist" % (c.get("r"), text))
    if typ == "str":
        return _unescape(text)
    if typ == "b":
        return text.strip() in ("1", "true")
    if typ == "e":
        return _error(text.strip())
    if typ == "d":
        n = _iso_serial(text)
        return text if n is None else n
    try:
        n = float(text)
    except ValueError:
        raise XlsxError("cell %s holds %r where a number is expected" % (c.get("r"), text))
    return n + shift if shift else n


def _read_sheet(book, wb, name, root, strings, date_styles):
    data = _child(root, "sheetData")
    if data is None:
        return
    shared = {}                       # si -> (row, col, formula text) of the master cell
    row_no = 0
    for row in _children(data, "row"):
        try:
            row_no = int(row.get("r")) if row.get("r") else row_no + 1
        except ValueError:
            raise XlsxError("sheet %s: row number %r" % (name, row.get("r")))
        col_no = 0
        for c in _children(row, "c"):
            if c.get("r"):            # r is optional: without it, cells follow one another
                r, col_no = _cell_position(c.get("r"))
            else:
                r, col_no = row_no, col_no + 1
            shift = 0.0
            if book.date1904 and c.get("t", "n") == "n":
                try:
                    if int(c.get("s", "0")) in date_styles:
                        shift = DATE_SHIFT_1904
                except ValueError:
                    pass
            value = _value(c, strings, shift)
            address = format_address(r, col_no, name)
            f = _child(c, "f")
            formula, why = None, None
            if f is not None:
                kind = f.get("t", "normal")
                text = _clean_formula(f.text or "")
                if kind == "dataTable":
                    why = "data table"
                elif kind == "shared":
                    si = f.get("si")
                    if text:
                        shared[si] = (r, col_no, "=" + text)
                        formula = "=" + text
                    elif si in shared:
                        mr, mc, master = shared[si]
                        try:
                            formula = shift_formula(master, r - mr, col_no - mc)
                        except FormulaSyntaxError as e:
                            formula, why = master, "shared formula not parsed: %s" % e
                    else:
                        why = "shared formula %s has no master cell" % si
                elif text:
                    formula = "=" + text
            if formula is not None and why is None:
                try:
                    wb.set(address, formula)
                    book.formulas += 1
                    book.cached[(name, r, col_no)] = value
                    if c.get("t") == "e":
                        v = _child(c, "v")
                        book.error_codes[(name, r, col_no)] = (v.text or "").strip() if v is not None else ""
                    continue
                except FormulaSyntaxError as e:
                    why = "not parsed: %s" % e
            if why is not None:
                book.skipped.append((address, formula, why))
            if value is not BLANK:
                wb.set_value(address, value)


# -- the public calls --------------------------------------------------------

class _Folder(object):
    """An .xlsx unzipped into a folder, read like the zip it came from: this is
    how a file saved by a real spreadsheet can live in a place that keeps text."""

    def __init__(self, root):
        self.root = root
        self._names = []
        for folder, _, files in os.walk(root):
            for f in files:
                rel = os.path.relpath(os.path.join(folder, f), root)
                self._names.append(rel.replace(os.sep, "/"))
        self._names.sort()

    def namelist(self):
        return self._names

    def read(self, name):
        if name not in self._names:
            raise KeyError(name)
        with open(os.path.join(self.root, *name.split("/")), "rb") as fh:
            return fh.read()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def read(source):
    """Read an .xlsx file into a `Book`.  `source`: a path, a binary file
    object, or a folder holding the unzipped parts of the file."""
    if isinstance(source, (str, bytes, os.PathLike)) and os.path.isdir(source):
        zf = _Folder(os.fspath(source))
    else:
        try:
            zf = zipfile.ZipFile(source)
        except zipfile.BadZipFile:
            raise XlsxError("not a zip container, so not an .xlsx file (an old .xls, or encrypted?)")
    with zf:
        main = _of_type(_rels(zf, ""), "officeDocument")
        if main is None:
            raise XlsxError("no workbook part named in _rels/.rels")
        root = _parse_xml(zf, main)
        rels = _rels(zf, main)
        book = Book()
        pr = _child(root, "workbookPr")
        book.date1904 = pr is not None and _truthy(pr.get("date1904"))
        strings = _shared_strings(zf, _of_type(rels, "sharedStrings"))
        date_styles = _date_styles(zf, _of_type(rels, "styles")) if book.date1904 else frozenset()
        sheets = _child(root, "sheets")
        entries = []
        for s in (_children(sheets, "sheet") if sheets is not None else []):
            typ, target = rels.get(_attr(s, "id"), ("", None))
            if target is None or not typ.endswith("/worksheet"):
                continue              # a chart sheet, a macro sheet: no cells
            entries.append((s.get("name"), target))
        if not entries:
            raise XlsxError("the workbook names no worksheet")
        wb = Workbook()
        # Workbook() is born with "Sheet1"; a file whose sheets are named otherwise must not keep it
        wb._sheets.clear()
        del wb._order[:]
        for name, _ in entries:       # every sheet first: a formula may point forward
            wb.add_sheet(name)
            book.sheets.append(name)
        for name, target in entries:
            _read_sheet(book, wb, name, _parse_xml(zf, target), strings, date_styles)
        book.workbook = wb
        return book


def load(source):
    """An .xlsx file as a `gridless.Workbook`, ready to compute."""
    return read(source).workbook


def _same(cached, got):
    """The rule of the corpus runner: numbers within 1e-9 relative, a boolean is
    never a number, text exact, an error equals the same error."""
    if isinstance(cached, bool) or isinstance(got, bool):
        return isinstance(cached, bool) and isinstance(got, bool) and cached == got
    if isinstance(cached, float) and isinstance(got, float):
        return abs(cached - got) <= 1e-9 * max(1.0, abs(cached), abs(got))
    if cached is BLANK or got is BLANK:
        # a formula answering "" is stored with no value at all
        return (cached is BLANK or cached == "") and (got is BLANK or got == "")
    return type(cached) is type(got) and cached == got


def check(source):
    """Recompute every formula of a file and compare with the value the file
    stored beside it.  `source`: a `Book`, a path or a file object."""
    book = source if isinstance(source, Book) else read(source)
    wb = book.workbook
    report = Report()
    for (sheet, row, col), cached in sorted(book.cached.items(),
                                            key=lambda kv: (book.sheets.index(kv[0][0]), kv[0][1], kv[0][2])):
        address = format_address(row, col, sheet)
        report.total += 1
        try:
            got = wb.get(address)
        except CircularReference:
            got = "circular reference"
        if _same(cached, got):
            report.same += 1
        else:
            report.different.append((address, wb.get_formula(address), cached, got))
    return report
