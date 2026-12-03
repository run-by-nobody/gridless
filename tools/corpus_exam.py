#!/usr/bin/env python3
"""The whole corpus as spreadsheet files, so a real spreadsheet can grade it.

    python tools/corpus_exam.py write exam/            # exam/exam_01.xlsx ... + exam/MANIFEST.txt
    python tools/corpus_exam.py grade saved/           # the same files after a real program saved them
    python tools/corpus_exam.py grade saved/exam_03.xlsx

What a person does in between (no code):
    open each exam_NN.xlsx in Excel, LibreOffice Calc or Google Sheets,
    let it calculate, save it as .xlsx (same name), and hand the files back.

Layout: one sheet per corpus case, named by the case id.  The cells of the case
sit at their own addresses; the formula of the case sits in RESULT_CELL (ZZ999,
far from every range the corpus reads, whole columns and rows included, and
inside the grid of Google Sheets).  150 sheets per file: Google Sheets refuses
more than 200.

Three rules that make the stored answers worth something:
- No answer of ours is written in the file: formula cells carry no <v>, and
  the workbook asks for a full calculation on load.  A program that only
  displays the file therefore shows nothing, it cannot echo us.
- Every formula is written as a one-cell array formula (t="array"), the
  closest a file can say to our rule "an array answer shows its top left"
  (docs/ARRAYS.md).  Without it, a program reading SUM(IF(A1:A3>1,...)) as an
  old-style formula intersects the range instead of looping over it.
- Functions added to spreadsheets after 2007 are stored with their _xlfn.
  prefix (FILTER and SORT also _xlws.), as programs write them: without it
  Excel opens CONCAT or NORM.DIST as #NAME?.  The list is FUTURE below, written
  from memory of the file format; a name missing from it shows as #NAME? in
  the graded file, which `grade` reports as such.

Left out, and listed by `write` with the reason: cases that use another sheet
(their sheet names would collide with the case sheets), cases whose answer
changes when the formula moves into a cell, volatile functions.  A case with
"steps" is graded on its first answer only.

`grade` prints, for the files given:
    N of M cases: the spreadsheet gives the corpus answer
    K of M cases: the spreadsheet gives the engine's answer
and every case where the three disagree.  These numbers mean something only
for files a real spreadsheet program saved; `write --echo` puts our own
answers in the files to test this tool, and `grade` then says so.
"""
import argparse
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from gridless import CircularReference, ErrorValue, Workbook  # noqa: E402
from gridless.values import BLANK  # noqa: E402
import run_corpus  # noqa: E402

RESULT_CELL = "ZZ999"
RESULT_POS = (999, 702)
PER_FILE = 150
ECHO_MARK = "gridless-echo"      # docProps title of a file whose answers are ours

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOCREL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKGREL = "http://schemas.openxmlformats.org/package/2006/relationships"
CTYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
XLSX_SHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"

# Functions that a file stores as _xlfn.NAME (added in Excel 2010 or later).
# Functions folded into 2007 from the Analysis ToolPak (EDATE, WORKDAY,
# SUMIFS, IFERROR, XIRR...) carry no prefix.
FUTURE = set("""
AGGREGATE ACOT ACOTH ARABIC BASE BETA.DIST BETA.INV BINOM.DIST BINOM.DIST.RANGE BINOM.INV
BITAND BITLSHIFT BITOR BITRSHIFT BITXOR BYCOL BYROW CEILING.MATH CEILING.PRECISE CHISQ.DIST
CHISQ.DIST.RT CHISQ.INV CHISQ.INV.RT CHISQ.TEST CHOOSECOLS CHOOSEROWS COMBINA CONCAT
CONFIDENCE.NORM CONFIDENCE.T COT COTH COVARIANCE.P COVARIANCE.S CSC CSCH DAYS DECIMAL DROP
ECMA.CEILING ERF.PRECISE ERFC.PRECISE EXPAND EXPON.DIST F.DIST F.DIST.RT F.INV F.INV.RT F.TEST
FILTERXML FLOOR.MATH FLOOR.PRECISE FORECAST.ETS FORECAST.LINEAR FORMULATEXT GAMMA GAMMA.DIST
GAMMA.INV GAMMALN.PRECISE GAUSS HSTACK HYPGEOM.DIST IFNA IFS IMCOSH IMCOT IMCSC IMCSCH IMSEC
IMSECH IMSINH IMTAN ISFORMULA ISOMITTED ISO.CEILING ISOWEEKNUM LAMBDA LET LOGNORM.DIST
LOGNORM.INV MAKEARRAY MAP MAXIFS MINIFS MODE.MULT MODE.SNGL MUNIT NEGBINOM.DIST
NETWORKDAYS.INTL NORM.DIST NORM.INV NORM.S.DIST NORM.S.INV NUMBERVALUE PDURATION
PERCENTILE.EXC PERCENTILE.INC PERCENTRANK.EXC PERCENTRANK.INC PERMUTATIONA PHI POISSON.DIST
QUARTILE.EXC QUARTILE.INC RANDARRAY RANK.AVG RANK.EQ REDUCE RRI SCAN SEC SECH SEQUENCE SHEET
SHEETS SKEW.P SORTBY STDEV.P STDEV.S SWITCH T.DIST T.DIST.2T T.DIST.RT T.INV T.INV.2T T.TEST
TAKE TEXTAFTER TEXTBEFORE TEXTJOIN TEXTSPLIT TOCOL TOROW UNICHAR UNICODE UNIQUE VALUETOTEXT
ARRAYTOTEXT VAR.P VAR.S VSTACK WEBSERVICE WEIBULL.DIST WORKDAY.INTL WRAPCOLS WRAPROWS XLOOKUP
XMATCH XOR
""".split())
WORKSHEET_FUTURE = {"FILTER", "SORT"}          # stored as _xlfn._xlws.NAME
VOLATILE = re.compile(r"(?<![A-Za-z0-9_.])(RAND|RANDBETWEEN|RANDARRAY|NOW|TODAY)\s*\(", re.I)
_CALL = re.compile(r"(?<![A-Za-z0-9_.])([A-Za-z][A-Za-z0-9_.]*)\s*\(")


def file_formula(formula):
    """'=CONCAT(A1,"x")' -> '_xlfn.CONCAT(A1,"x")': the text a file stores
    (no leading =, prefixes added, string literals untouched)."""
    text = formula[1:] if formula.startswith("=") else formula
    parts = text.split('"')
    for i in range(0, len(parts), 2):          # even parts are outside quotes
        def add(m):
            name = m.group(1).upper()
            if name in WORKSHEET_FUTURE:
                return "_xlfn._xlws." + m.group(0)
            if name in FUTURE:
                return "_xlfn." + m.group(0)
            return m.group(0)
        parts[i] = _CALL.sub(add, parts[i])
    return '"'.join(parts)


def _esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _value_xml(addr, v):
    """A case cell -> <c> element.  Formulas (text starting with =) become array formulas."""
    if isinstance(v, dict) and "error" in v:
        return '<c r="%s" t="e"><v>%s</v></c>' % (addr, _esc(v["error"]))
    if isinstance(v, dict) and "text" in v:
        v = {"_text": v["text"]}
    if isinstance(v, bool):
        return '<c r="%s" t="b"><v>%d</v></c>' % (addr, 1 if v else 0)
    if isinstance(v, (int, float)):
        return '<c r="%s"><v>%s</v></c>' % (addr, repr(float(v)) if isinstance(v, float) else str(v))
    if v is None:
        return ""
    if isinstance(v, str) and v.startswith("="):
        return _formula_xml(addr, v, None)
    text = v["_text"] if isinstance(v, dict) else v
    return '<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (addr, _esc(text))


def _formula_xml(addr, formula, echo):
    """A one-cell array formula with no stored answer, or with `echo` (ours) when testing."""
    f = '<f t="array" ref="%s">%s</f>' % (addr, _esc(file_formula(formula)))
    if echo is None:
        return '<c r="%s">%s</c>' % (addr, f)
    if isinstance(echo, bool):
        return '<c r="%s" t="b">%s<v>%d</v></c>' % (addr, f, 1 if echo else 0)
    if isinstance(echo, float):
        return '<c r="%s">%s<v>%r</v></c>' % (addr, f, echo)
    if isinstance(echo, ErrorValue):
        return '<c r="%s" t="e">%s<v>%s</v></c>' % (addr, f, echo.code)
    if isinstance(echo, str):
        return '<c r="%s" t="str">%s<v>%s</v></c>' % (addr, f, _esc(echo))
    return '<c r="%s">%s</c>' % (addr, f)


def _split(addr):
    m = re.match(r"^\$?([A-Za-z]{1,3})\$?(\d+)$", addr)
    from gridless.refs import col_to_index
    return int(m.group(2)), col_to_index(m.group(1).upper())


def _engine_value(case):
    """What our engine answers when the formula sits in RESULT_CELL, as in the file."""
    wb = Workbook()
    for addr, v in (case.get("cells") or {}).items():
        run_corpus.set_cell(wb, addr, v)
    try:
        wb.set(RESULT_CELL, case["formula"])
        return wb.get(RESULT_CELL)
    except CircularReference:
        return CircularReference
    except Exception as e:  # noqa: BLE001 - the case still goes in the file
        return "crash: %s" % type(e).__name__


def why_left_out(case):
    cells = case.get("cells") or {}
    if "!" in case["formula"] or any("!" in a for a in cells):
        return "uses another sheet"
    if VOLATILE.search(case["formula"]) or any(isinstance(v, str) and VOLATILE.search(v) for v in cells.values()):
        return "volatile function"
    if isinstance(case.get("expect"), dict) and "circular" in case["expect"]:
        return "expects a circular reference (a program warns instead of storing a value)"
    for a in cells:
        if not re.match(r"^\$?[A-Za-z]{1,3}\$?\d+$", a):
            return "cell address %r" % a
        if _split(a) == RESULT_POS:
            return "uses the result cell"
    here = _engine_value(case)
    ok_in_cell = here is not CircularReference and run_corpus.matches(case["expect"], here, case.get("tol"))
    ok_alone = run_corpus.run_case(case)[0]
    if ok_in_cell != ok_alone:
        return "the engine's answer changes when the formula moves into a cell"
    return None


def _sheet_xml(case, echo):
    rows = {}
    for addr, v in (case.get("cells") or {}).items():
        r, c = _split(addr)
        rows.setdefault(r, []).append((c, _value_xml(addr.replace("$", "").upper(), v)))
    rows.setdefault(RESULT_POS[0], []).append(
        (RESULT_POS[1], _formula_xml(RESULT_CELL, case["formula"], echo)))
    out = []
    for r in sorted(rows):
        cells = "".join(x for _, x in sorted(rows[r]))
        out.append('<row r="%d">%s</row>' % (r, cells))
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (MAIN, "".join(out))


def write_file(path, cases, echo=False):
    n = len(cases)
    ct = ['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
          '<Default Extension="xml" ContentType="application/xml"/>',
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>']
    ct += ['<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="%s"/>' % (i, XLSX_SHEET) for i in range(1, n + 1)]
    rels = "".join('<Relationship Id="rId%d" Type="%s/worksheet" Target="worksheets/sheet%d.xml"/>' % (i, DOCREL, i)
                   for i in range(1, n + 1))
    sheets = "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (_esc(c["id"]), i, i)
                     for i, c in enumerate(cases, 1))
    title = ECHO_MARK if echo else "Gridless corpus exam"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="%s">%s</Types>' % (CTYPES, "".join(ct)))
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">'
                   '<Relationship Id="rId1" Type="%s/officeDocument" Target="xl/workbook.xml"/>'
                   '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                   '</Relationships>' % (PKGREL, DOCREL))
        z.writestr("docProps/core.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                   'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>%s</dc:title></cp:coreProperties>' % title)
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="%s" xmlns:r="%s"><sheets>%s</sheets><calcPr calcId="0" fullCalcOnLoad="1"/></workbook>'
                   % (MAIN, DOCREL, sheets))
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">%s</Relationships>' % (PKGREL, rels))
        for i, c in enumerate(cases, 1):
            e = _engine_value(c) if echo else None
            if e is BLANK or e is CircularReference or (isinstance(e, str) and e.startswith("crash")):
                e = None
            z.writestr("xl/worksheets/sheet%d.xml" % i, _sheet_xml(c, e))


def cmd_write(outdir, per_file=PER_FILE, echo=False, families=None):
    cases, problems = run_corpus.load_cases(families)
    if problems:
        print("corpus problems: %d (fix them first)" % len(problems))
    keep, left = [], []
    for c in cases:
        why = why_left_out(c)
        (left.append((c["id"], why)) if why else keep.append(c))
    os.makedirs(outdir, exist_ok=True)
    files = []
    for k in range(0, len(keep), per_file):
        name = "exam_%02d.xlsx" % (k // per_file + 1)
        write_file(os.path.join(outdir, name), keep[k:k + per_file], echo)
        files.append((name, keep[k]["id"], keep[min(k + per_file, len(keep)) - 1]["id"]))
    with open(os.path.join(outdir, "MANIFEST.txt"), "w", encoding="utf-8") as fh:
        fh.write("Gridless corpus exam: %d of %d cases in %d files, %d per file at most.\n"
                 % (len(keep), len(cases), len(files), per_file))
        fh.write("The answer of each case is in cell %s of the sheet named by its id.\n" % RESULT_CELL)
        fh.write("%s\n\n" % ("ECHO: these files hold OUR answers; they test the tool, not the engine."
                             if echo else "No answer is stored: a spreadsheet must calculate."))
        for name, a, b in files:
            fh.write("%s  %s .. %s\n" % (name, a, b))
        fh.write("\nLeft out (%d):\n" % len(left))
        for cid, why in left:
            fh.write("%s  %s\n" % (cid, why))
    print("wrote %d files in %s: %d of %d cases, %d left out (MANIFEST.txt says why)"
          % (len(files), outdir, len(keep), len(cases), len(left)))
    return len(keep), len(cases), left


def _is_echo(path):
    if os.path.isdir(path):
        core = os.path.join(path, "docProps", "core.xml")
        return os.path.exists(core) and ECHO_MARK in open(core, encoding="utf-8", errors="replace").read()
    with zipfile.ZipFile(path) as z:
        try:
            return ECHO_MARK in z.read("docProps/core.xml").decode("utf-8", "replace")
        except KeyError:
            return False


def _is_unzipped(path):
    return os.path.isdir(path) and os.path.exists(os.path.join(path, "[Content_Types].xml"))


def find_files(paths):
    """.xlsx files, and folders holding an unzipped .xlsx (the workshop keeps no zip)."""
    out = []
    for p in paths:
        if _is_unzipped(p) or not os.path.isdir(p):
            out.append(p)
            continue
        for q in sorted(os.listdir(p)):
            full = os.path.join(p, q)
            if q.lower().endswith(".xlsx") or _is_unzipped(full):
                out.append(full)
    return out


def _raw_results(path):
    """{sheet name: (stored value, error code or None)} of RESULT_CELL, read with the xlsx reader."""
    from gridless import xlsx
    book = xlsx.read(path)
    out = {}
    for name in book.sheets:
        key = (name, RESULT_POS[0], RESULT_POS[1])
        if key in book.cached:
            stored, code = book.cached[key], book.error_codes.get(key)
            if code is not None:
                try:
                    stored = ErrorValue.of(code)
                except (KeyError, ValueError):
                    stored = code          # #CALC!, #SPILL!: never equal to one of ours
            out[name] = (stored, code)
    return out


def cmd_grade(paths):
    files = find_files(paths)
    cases = {c["id"]: c for c in run_corpus.load_cases()[0]}
    total = with_corpus = with_engine = 0
    echo = any(_is_echo(f) for f in files)
    rows, by_auth, blank = [], {}, 0
    for f in files:
        for cid, (stored, code) in _raw_results(f).items():
            c = cases.get(cid)
            if c is None:
                rows.append("%s: sheet %s is no corpus case any more" % (os.path.basename(f), cid))
                continue
            if stored is BLANK:
                blank += 1             # no value stored: nobody calculated this sheet
                continue
            total += 1
            a = run_corpus.authority(c)
            by_auth.setdefault(a, [0, 0])[1] += 1
            ok_c = run_corpus.matches(c["expect"], stored, c.get("tol"))
            ours = _engine_value(c)
            same = run_corpus.matches(_as_expect(ours), stored, c.get("tol")) if ours is not CircularReference else False
            with_corpus += ok_c
            with_engine += same
            by_auth[a][0] += ok_c
            if not (ok_c and same):
                shown = code if code else run_corpus.show(stored)
                rows.append("%-18s file %-22s corpus %-22s engine %s" % (
                    cid, shown, run_corpus.show(c["expect"]), run_corpus.show(ours)))
    for r in rows:
        print(r)
    if blank:
        print("%d cases have no stored answer: the file was not calculated and saved by a spreadsheet" % blank)
    if echo:
        print("ECHO FILES: the stored answers are the engine's own; these lines test the tool, not the engine.")
    print("by authority of the corpus answer: " + ", ".join(
        "%s %d of %d" % (a, n, m) for a, (n, m) in sorted(by_auth.items())))
    print("%d of %d cases: the spreadsheet gives the engine's answer" % (with_engine, total))
    print("%d of %d cases: the spreadsheet gives the corpus answer" % (with_corpus, total))
    return with_corpus, with_engine, total


def _as_expect(v):
    """An engine value -> the JSON form the corpus uses, to reuse its comparison."""
    if isinstance(v, ErrorValue):
        return {"error": v.code}
    if v is BLANK:
        return None
    return v


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("outdir")
    w.add_argument("--per-file", type=int, default=PER_FILE)
    w.add_argument("--echo", action="store_true", help="store our answers: tests the tool only")
    w.add_argument("families", nargs="*")
    g = sub.add_parser("grade")
    g.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "write":
        cmd_write(a.outdir, a.per_file, a.echo, a.families or None)
    else:
        cmd_grade(a.paths)


if __name__ == "__main__":
    main()
