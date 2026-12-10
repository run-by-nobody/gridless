"""Evaluator, Workbook, recalculation.  The functions used here are registered
by the test itself under ZZ names, so this file does not depend on the library."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gridless
from gridless import (BLANK, DIV0, NA, NAME, NUM, REF, VALUE, CircularReference,
                      FormulaSyntaxError, RangeValue, Workbook, display, evaluate)
from gridless.functions import register
from gridless.values import is_error, is_number, to_bool, to_number

CALLS = []


@register("ZZSUM", family="math", min_args=1, refs=True, replace=True)
def zzsum(*args):
    total = 0.0
    for a in args:
        if isinstance(a, RangeValue):
            for v in a.flat():
                if is_error(v):
                    return v
                if is_number(v):
                    total += v
        else:
            n = to_number(a)
            if is_error(n):
                return n
            total += n
    return total


@register("ZZIF", family="logical", min_args=2, max_args=3, lazy=True, replace=True)
def zzif(cond, then, other=None):
    c = to_bool(cond())
    if is_error(c):
        return c
    if c:
        return then()
    return other() if other is not None else False


@register("ZZIFERROR", family="logical", min_args=2, max_args=2, lazy=True, replace=True)
def zziferror(value, fallback):
    v = value()
    return fallback() if is_error(v) else v


@register("ZZISERROR", family="information", min_args=1, max_args=1, errors=True, replace=True)
def zziserror(v):
    return is_error(v)


@register("ZZKIND", family="information", min_args=1, max_args=1, errors=True, arrays=True, replace=True)
def zzkind(v):
    return type(v).__name__


@register("ZZKINDREF", family="information", min_args=1, max_args=1, refs=True, replace=True)
def zzkindref(v):
    return "%s %dx%d" % (type(v).__name__, v.nrows, v.ncols) if isinstance(v, RangeValue) else type(v).__name__


@register("ZZCOUNTCALL", family="math", min_args=1, max_args=1, replace=True)
def zzcountcall(x):
    CALLS.append(x)
    return x


@register("ZZTICK", family="math", max_args=0, volatile=True, replace=True)
def zztick():
    CALLS.append("tick")
    return len(CALLS)


@register("ZZBUG", family="math", replace=True)
def zzbug():
    raise RuntimeError("a bug in a function")


@register("ZZROW", family="lookup", max_args=0, ctx=True, replace=True)
def zzrow(ctx):
    return ctx.row


@register("ZZINDIRECT", family="lookup", min_args=1, max_args=1, ctx=True, replace=True)
def zzindirect(ctx, text):
    return ctx.resolve(text)


class OperatorTest(unittest.TestCase):
    def check(self, formula, expected, cells=None):
        got = evaluate(formula, cells)
        self.assertEqual(type(got), type(expected), "%s -> %r" % (formula, got))
        self.assertEqual(got, expected, formula)

    def test_design_2_coercion(self):
        self.check('="3"+1', 4.0)
        self.check('="abc"+1', VALUE)
        self.check("=TRUE+1", 2.0)
        self.check("=A1+1", 1.0)
        self.check('=A1&"x"', "x")
        self.check('=1&"a"', "1a")
        self.check('=TRUE&""', "TRUE")
        self.check("=1/0", DIV0)
        self.check("=#N/A+1", NA)
        self.check("=1/0+#N/A", DIV0)
        self.check("=#N/A+1/0", NA)

    def test_text_that_reads_as_a_number(self):
        self.check('=" 3 "*2', 6.0)
        self.check('="1e3"+0', 1000.0)
        self.check('="50%"+0', 0.5)
        self.check('="-2"*-1', 2.0)
        self.check('=""+1', VALUE)          # empty TEXT is not blank
        self.check('="1,000"+1', VALUE)     # no thousands separator in 0.1
        self.check('="$3"+1', VALUE)

    def test_design_4_comparison(self):
        self.check('="3"=3', False)
        self.check('="a"="A"', True)
        self.check('="apple"<"Banana"', True)
        self.check('=10<"9"', True)
        self.check('="z"<FALSE', True)
        self.check("=A1=0", True)
        self.check('=A1=""', True)
        self.check("=A1=FALSE", True)
        self.check("=A1=B1", True)
        self.check("=0.1+0.2=0.3", True)
        self.check("=1<>2", True)
        self.check("=2>=2", True)
        self.check("=#N/A=#N/A", NA)

    def test_design_5_precedence(self):
        self.check("=-2^2", 4.0)
        self.check("=0-2^2", -4.0)
        self.check("=2^3^2", 64.0)
        self.check("=2^-1", 0.5)
        self.check("=50%", 0.5)
        self.check("=200*10%", 20.0)
        self.check("=1+2&3+4", "37")
        self.check('="a"&"b"="ab"', True)
        self.check("=1+2*3", 7.0)
        self.check('=--"3"', 3.0)
        self.check("=-A1^2", 9.0, {"A1": 3})

    def test_arithmetic_edges(self):
        self.check("=0^0", NUM)
        self.check("=0^-1", DIV0)
        self.check("=(-8)^(1/3)", NUM)  # ruling of 25 Nov, docs/DESIGN.md: negative base, fractional power
        self.check("=(-4)^0.5", NUM)
        self.check("=10^400", NUM)
        self.check("=1E308*10", NUM)
        self.check("=5-5", 0.0)

    def test_number_to_text(self):
        self.assertEqual(evaluate('=0.1+0.2&""'), "0.3")
        self.assertEqual(evaluate('=1E20&""'), "1E+20")
        self.assertEqual(evaluate('=1/3&""'), "0.333333333333333")
        self.assertEqual(evaluate('=100000&""'), "100000")
        self.assertEqual(evaluate('=-1.5&""'), "-1.5")

    def test_names_and_unknown_functions(self):
        self.check("=nothing", NAME)
        self.check("=NOSUCHFUNCTION(1)", NAME)

    def test_range_where_one_value_is_expected(self):
        cells = {"A1": 1, "A2": 2}
        # docs/ARRAYS.md A5: a computed array shows its top left (spill anchor);
        # a written range of several cells alone is still #VALUE! (spilling not done)
        self.check("=A1:A2+1", 2.0, cells)
        self.check("=A1:A2", VALUE, cells)
        self.check("=A1:A1+1", 2.0, cells)
        self.check("=-A1:A2", -1.0, cells)
        self.check("=SUM(A1:A2+1)", 5.0, cells)
        self.check("=SUM(A1:A2*{1,10})", 33.0, cells)       # 2x1 * 1x2 -> 2x2
        self.check("=SUM(IFERROR({1,2}+{1;2;3},0))", 21.0)   # 3x2: 2+3+3+4+4+5
        self.check("=INDEX({1,2}+{1,2,3},1,3)", NA)          # a side too short: #N/A there

    def test_blank_result_shows_zero(self):
        self.check("=A1", 0.0)

    def test_sheets(self):
        cells = {"A1": 1, "Sheet2!A1": 10, "'My sheet'!B2": 100}
        self.check("=A1+Sheet2!A1+'My sheet'!B2", 111.0, cells)
        self.check("=sheet2!A1", 10.0, cells)
        self.check("=Nowhere!A1", REF, cells)
        self.check("=ZZSUM(Nowhere!A1:A2)", REF, cells)
        self.check("=XFE1+1", NAME)

    def test_display(self):
        self.assertEqual(display(3.0), "3")
        self.assertEqual(display(True), "TRUE")
        self.assertEqual(display(NA), "#N/A")
        self.assertEqual(display(BLANK), "")
        self.assertEqual(display(0.1 + 0.2), "0.3")


class FunctionCallTest(unittest.TestCase):
    def test_range_is_not_a_typed_value(self):
        cells = {"A1": 1, "A2": "5", "A3": True}
        self.assertEqual(evaluate("=ZZSUM(A1:A3)", cells), 1.0)
        self.assertEqual(evaluate('=ZZSUM("5",TRUE,1)', cells), 7.0)
        self.assertEqual(evaluate('=ZZSUM("abc")', cells), VALUE)
        self.assertEqual(evaluate("=ZZSUM(A2)", cells), 0.0)       # refs=True: a cell, not a typed "5"
        self.assertEqual(evaluate("=ZZSUM(A1:A3,A1,10)", cells), 12.0)

    def test_single_reference_scalar_or_range(self):
        cells = {"A1": 7}
        self.assertEqual(evaluate("=ZZKIND(A1)", cells), "float")
        self.assertEqual(evaluate("=ZZKIND(B9)", cells), "_Blank")
        self.assertEqual(evaluate("=ZZKIND(A1:B2)", cells), "RangeValue")
        self.assertEqual(evaluate("=ZZKINDREF(A1)", cells), "RangeValue 1x1")
        self.assertEqual(evaluate("=ZZKINDREF(A1+0)", cells), "float")
        self.assertEqual(evaluate("=ZZKIND(,)", cells), VALUE)      # two arguments, one allowed

    def test_missing_argument_is_blank(self):
        self.assertEqual(evaluate("=ZZIF(FALSE,1,)"), 0.0)
        self.assertEqual(evaluate("=ZZKIND()"), VALUE)

    def test_error_propagates_without_calling(self):
        del CALLS[:]
        self.assertEqual(evaluate("=ZZCOUNTCALL(1/0)"), DIV0)
        self.assertEqual(CALLS, [])
        self.assertEqual(evaluate("=ZZSUM(1,#N/A,1/0)"), NA)        # leftmost
        self.assertEqual(evaluate("=ZZSUM(A1:A2)", {"A1": "=1/0", "A2": 1}), DIV0)   # in a range: the function decides
        # a single-cell ref passed as a 1x1 range still propagates before later args
        self.assertEqual(evaluate("=ZZSUM(A1,1/0)", {"A1": "=#N/A"}), NA)  # leftmost: #N/A before #DIV/0!

    def test_array_criteria_and_choose_lift(self):
        # docs/ARRAYS.md A3: an array given to a one-value argument lifts.  The
        # *IFS functions are variadic, so their lifting indexes (the criteria)
        # are resolved from the number of arguments; CHOOSE lifts on its index.
        cells = {"A1": "north", "A2": "south", "A3": "north", "A4": "north",
                 "B1": 12, "B2": 30, "B3": 8, "B4": 20,
                 "C1": 100, "C2": 250, "C3": 40, "C4": 60}
        # COUNTIFS with an array criterion: one count per criterion -> {3,1}
        self.assertEqual(evaluate('=SUM(COUNTIFS(A1:A4,{"north","south"}))', cells), 4.0)
        # SUMIFS likewise: {200,250}
        self.assertEqual(evaluate('=SUM(SUMIFS(C1:C4,A1:A4,{"north","south"}))', cells), 450.0)
        # a second scalar criterion stays whole while the array one lifts
        self.assertEqual(evaluate('=SUM(COUNTIFS(A1:A4,{"north","south"},B1:B4,">10"))', cells), 3.0)
        # CHOOSE({1,2},...) places the two columns side by side -> 70 + 450
        self.assertEqual(evaluate('=SUM(CHOOSE({1,2},B1:B4,C1:C4))', cells), 520.0)
        # a scalar index still returns the whole chosen range (unchanged)
        self.assertEqual(evaluate("=SUM(CHOOSE(2,B1:B2,C1:C2))", cells), 350.0)

    def test_errors_true_sees_errors(self):
        self.assertIs(evaluate("=ZZISERROR(1/0)"), True)
        self.assertIs(evaluate("=ZZISERROR(1)"), False)

    def test_lazy(self):
        self.assertEqual(evaluate("=ZZIF(A1=0,0,1/A1)", {"A1": 0}), 0.0)
        self.assertEqual(evaluate("=ZZIF(A1=0,0,1/A1)", {"A1": 4}), 0.25)
        self.assertEqual(evaluate('=ZZIFERROR(1/0,"none")'), "none")
        self.assertEqual(evaluate('=ZZIFERROR(5,1/0)'), 5.0)
        self.assertEqual(evaluate("=ZZIF(#N/A,1,2)"), NA)
        del CALLS[:]
        evaluate("=ZZIF(TRUE,1,ZZCOUNTCALL(2))")
        self.assertEqual(CALLS, [])

    def test_wrong_count_and_bugs(self):
        self.assertEqual(evaluate("=ZZIF(1)"), VALUE)
        self.assertEqual(evaluate("=ZZIF(1,2,3,4)"), VALUE)
        self.assertEqual(evaluate("=ZZBUG()"), VALUE)

    def test_function_names_ignore_case(self):
        self.assertEqual(evaluate("=zzsum(1,2)"), 3.0)

    def test_whole_column_is_trimmed(self):
        wb = Workbook({"A1": 1, "A2": 2, "A5": 5, "C9": 1})
        self.assertEqual(wb.evaluate("=ZZSUM(A:A)"), 8.0)
        self.assertEqual(wb.evaluate("=ZZKINDREF(A:A)"), "RangeValue 1048576x1")
        self.assertEqual(wb.evaluate("=ZZSUM(1:2)"), 3.0)

    def test_registering_twice_is_refused(self):
        with self.assertRaises(ValueError):
            register("ZZSUM", family="math")(lambda: 1)
        with self.assertRaises(ValueError):
            register("ZZNEW", family="cooking")(lambda: 1)

    def test_context(self):
        wb = Workbook({"B7": "=ZZROW()", "A1": 5, "A2": "A1", "A3": "=ZZINDIRECT(A2)+1"})
        self.assertEqual(wb.get("B7"), 7.0)
        self.assertEqual(wb.get("A3"), 6.0)
        wb.set("A1", 10)                 # a cell reached only through INDIRECT
        self.assertEqual(wb.get("A3"), 11.0)
        self.assertEqual(wb.evaluate('=ZZINDIRECT("not a ref")'), REF)


class WorkbookTest(unittest.TestCase):
    def test_design_6_example(self):
        wb = Workbook()
        wb.set("A1", 10)
        wb.set("A2", "=A1*2")
        wb.set("A3", "=ZZSUM(A1:A2)")
        self.assertEqual(wb.get("A3"), 30.0)
        wb.set("A1", 1)
        self.assertEqual(wb.get("A3"), 3.0)

    def test_values_are_normalised(self):
        wb = Workbook()
        wb.set("A1", 3)
        self.assertIs(type(wb.get("A1")), float)
        wb.set("A2", True)
        self.assertIs(wb.get("A2"), True)
        wb.set("A3", "=x")
        self.assertEqual(wb.get("A3"), NAME)
        wb.set_value("A4", "=x")
        self.assertEqual(wb.get("A4"), "=x")
        wb.set("A6", "=y", text=True)
        self.assertEqual(wb.get("A6"), "=y")
        wb.set("A5", NA)
        self.assertEqual(wb.get("A5"), NA)
        self.assertIs(wb.get("Z99"), BLANK)
        wb.set("A1", None)
        self.assertIs(wb.get("A1"), BLANK)
        self.assertEqual(wb.get_formula("A3"), "=x")
        self.assertIsNone(wb.get_formula("A2"))

    def test_bad_formula_changes_nothing(self):
        wb = Workbook({"A1": 5})
        self.assertRaises(FormulaSyntaxError, wb.set, "A1", "=1+")
        self.assertEqual(wb.get("A1"), 5.0)
        self.assertRaises(ValueError, wb.set, "not an address", 1)

    def test_each_cell_computed_once_and_only_when_needed(self):
        wb = Workbook({"A1": 1, "B1": "=ZZCOUNTCALL(A1)", "C1": "=B1+B1", "D1": "=ZZCOUNTCALL(100)"})
        del CALLS[:]
        self.assertEqual(wb.get("C1"), 2.0)
        self.assertEqual(CALLS, [1.0])                 # D1 was not asked for
        wb.get("C1")
        self.assertEqual(CALLS, [1.0])                 # nothing changed: nothing computed
        wb.set("A1", 2)
        self.assertEqual(wb.get("C1"), 4.0)
        self.assertEqual(CALLS, [1.0, 2.0])
        wb.recalculate()
        self.assertEqual(CALLS, [1.0, 2.0, 100.0])

    def test_order_through_a_diamond(self):
        wb = Workbook({"A1": 1, "B1": "=A1+1", "C1": "=A1*10", "D1": "=B1+C1"})
        self.assertEqual(wb.get("D1"), 12.0)
        wb.set("A1", 2)
        self.assertEqual(wb.get("D1"), 23.0)

    def test_range_dependency(self):
        wb = Workbook({"A1": 1, "A2": 2, "B1": "=ZZSUM(A1:A3)"})
        self.assertEqual(wb.get("B1"), 3.0)
        wb.set("A3", 4)                                # was empty, inside the range
        self.assertEqual(wb.get("B1"), 7.0)
        wb.set("A2", "=A1*5")
        self.assertEqual(wb.get("B1"), 10.0)
        wb.set("A1", None)
        self.assertEqual(wb.get("B1"), 4.0)

    def test_replacing_a_formula_drops_old_precedents(self):
        wb = Workbook({"A1": 1, "A2": 2, "B1": "=A1"})
        wb.set("B1", "=A2")
        del CALLS[:]
        wb.set("A1", 50)
        self.assertEqual(wb.get("B1"), 2.0)

    def test_long_chain_without_recursion(self):
        wb = Workbook()
        wb.set("A1", 1)
        for r in range(2, 5001):
            wb.set("A%d" % r, "=A%d+1" % (r - 1))
        self.assertEqual(wb.get("A5000"), 5000.0)
        wb.set("A1", 2)
        self.assertEqual(wb.get("A5000"), 5001.0)

    def test_circular(self):
        wb = Workbook({"A1": "=B1+1", "B1": "=A1+1", "C1": 5, "D1": "=C1*2"})
        with self.assertRaises(CircularReference) as cm:
            wb.get("A1")
        self.assertEqual(cm.exception.cells, ["Sheet1!A1", "Sheet1!B1", "Sheet1!A1"])
        self.assertIn("Sheet1!A1 -> Sheet1!B1 -> Sheet1!A1", str(cm.exception))
        self.assertEqual(wb.get("D1"), 10.0)           # the rest of the sheet still answers
        self.assertRaises(CircularReference, wb.recalculate)
        wb.set("B1", 1)                                # break the loop
        self.assertEqual(wb.get("A1"), 2.0)

    def test_circular_self_and_through_range(self):
        wb = Workbook({"A1": "=A1+1"})
        with self.assertRaises(CircularReference) as cm:
            wb.get("A1")
        self.assertEqual(cm.exception.cells, ["Sheet1!A1", "Sheet1!A1"])
        wb = Workbook({"A1": 1, "A3": "=ZZSUM(A1:A5)"})
        self.assertRaises(CircularReference, wb.get, "A3")
        wb = Workbook({"A1": "=ZZIF(TRUE,1,A1)"})      # DESIGN §7: written, so reported
        self.assertRaises(CircularReference, wb.get, "A1")
        self.assertRaises(CircularReference, evaluate, "=A1", {"A1": "=B1", "B1": "=A1"})

    def test_volatile(self):
        wb = Workbook({"A1": "=ZZTICK()", "B1": "=A1+0"})
        first = wb.get("B1")
        self.assertEqual(wb.get("B1"), first + 1)

    def test_sheet_created_later(self):
        wb = Workbook({"A1": "=Data!A1+1"})
        self.assertEqual(wb.get("A1"), REF)
        wb.set("Data!A1", 41)
        self.assertEqual(wb.get("A1"), 42.0)
        self.assertEqual(wb.sheets, ["Sheet1", "Data"])
        self.assertEqual(wb.get("data!a1"), 41.0)

    def test_module_entry_point(self):
        self.assertEqual(gridless.evaluate("=A1+B1", {"A1": 1, "B1": "=A1*2"}), 3.0)
        self.assertEqual(gridless.evaluate('=Sheet2!A1&"!"', {"Sheet2!A1": "hi"}), "hi!")
        self.assertEqual(display(gridless.evaluate("=1/3")), "0.333333333333333")


class RangeIndexTest(unittest.TestCase):
    """The index of ranges by bands of rows: who depends on a changed cell."""

    def test_a_change_reaches_only_the_formulas_that_read_the_cell(self):
        wb = Workbook()
        for r in range(1, 601):
            wb.set("A%d" % r, r)
        for i in range(60):                       # 60 formulas, each over its own ten rows
            wb.set("C%d" % (i + 1), "=ZZSUM(A%d:A%d)" % (i * 10 + 1, i * 10 + 10))
        wb.recalculate()
        wb.set("A205", 0)
        stale = sorted(k[1] for k in [("sheet1", r, 3) for r in range(1, 61)] if wb._cell(k).stale)
        self.assertEqual(stale, [21])              # C21 reads A201:A210, and nothing else does
        self.assertEqual(wb.get("C21"), sum(range(201, 211)) - 205)

    def test_one_cell_asks_its_band_not_the_whole_sheet(self):
        wb = Workbook()
        for i in range(400):
            wb.set("C%d" % (i + 1), "=ZZSUM(A%d:A%d)" % (i * 5 + 1, i * 5 + 5))
        asked = len(wb._bands["sheet1"].get(1000 // 128, ()))
        self.assertLess(asked, 40)                 # 400 formulas on the sheet, a few dozen in one band
        self.assertEqual(sorted(wb._dependents(("sheet1", 1000, 1))), [("sheet1", 200, 3)])

    def test_a_whole_column_is_always_asked(self):
        wb = Workbook({"A1": 1, "A5000": 2, "B1": "=ZZSUM(A:A)"})
        self.assertEqual(wb.get("B1"), 3)
        wb.set("A90000", 10)
        self.assertEqual(wb.get("B1"), 13)
        wb.set("A5000", None)
        self.assertEqual(wb.get("B1"), 11)

    def test_a_formula_that_changes_leaves_nothing_behind(self):
        wb = Workbook({"A1": 1, "A2": 2, "A300": 3, "B1": "=ZZSUM(A1:A2)"})
        self.assertEqual(wb.get("B1"), 3)
        wb.set("B1", "=ZZSUM(A299:A301)")
        self.assertEqual(wb.get("B1"), 3)
        self.assertEqual(wb._dependents(("sheet1", 1, 1)), [])
        wb.set("B1", 7)
        self.assertEqual(wb._bands["sheet1"].get(0, {}), {})
        self.assertEqual(wb._bands["sheet1"].get(2, {}), {})

    def test_changes_one_after_the_other_match_a_fresh_workbook(self):
        import random
        rng = random.Random(3)
        cells = {"A%d" % r: r for r in range(1, 101)}
        for i in range(20):
            r1 = rng.randint(1, 100)
            cells["C%d" % (i + 1)] = "=ZZSUM(A%d:A%d)" % (r1, rng.randint(r1, 100))
        cells["D1"] = "=ZZSUM(C1:C20)"
        wb = Workbook(dict(cells))
        for _ in range(200):
            wb.get("D1")
            a = "A%d" % rng.randint(1, 100)
            cells[a] = rng.randint(0, 50)
            wb.set(a, cells[a])
            fresh = Workbook(dict(cells))
            for k in ["C%d" % (i + 1) for i in range(20)] + ["D1"]:
                self.assertEqual(wb.get(k), fresh.get(k))


if __name__ == "__main__":
    unittest.main()
