"""Context functions: ROW, COLUMN, ROWS, COLUMNS, INDIRECT, OFFSET, ISREF,
ISFORMULA, FORMULATEXT, ADDRESS.  Through the public API only (Workbook,
evaluate).  The part that matters most is at the bottom: recalculation when
the target of an INDIRECT or an OFFSET changes."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gridless import NA, REF, VALUE, CircularReference, Workbook, evaluate

FRUIT = {"A1": 1, "A2": 2, "A3": 3, "A4": 4,
         "B1": "apple", "B2": "banana", "B3": "cherry", "B4": "date",
         "C1": 10, "C2": 20, "C3": 30, "C4": 40}


class PositionTest(unittest.TestCase):
    def test_row_column_of_a_reference(self):
        self.assertEqual(evaluate("=ROW(B5)"), 5.0)
        self.assertEqual(evaluate("=COLUMN(C1)"), 3.0)
        self.assertEqual(evaluate("=COLUMN(XFD1)"), 16384.0)
        self.assertEqual(evaluate("=ROW(B5:C9)"), 5.0)
        self.assertEqual(evaluate("=ROW(Sheet2!D7)", {"Sheet2!A1": 1}), 7.0)
        self.assertEqual(evaluate("=COLUMN(C:E)"), 3.0)

    def test_row_column_of_the_formula_itself(self):
        wb = Workbook({"C7": "=ROW()", "D7": "=COLUMN()", "E9": "=ROW()*10+COLUMN()"})
        self.assertEqual(wb.get("C7"), 7.0)
        self.assertEqual(wb.get("D7"), 4.0)
        self.assertEqual(wb.get("E9"), 95.0)

    def test_a_formula_in_no_cell_has_no_position(self):
        self.assertIs(evaluate("=ROW()"), VALUE)

    def test_not_a_reference(self):
        self.assertIs(evaluate("=ROW(5)"), VALUE)
        self.assertIs(evaluate('=COLUMN("A1")'), VALUE)
        self.assertIs(evaluate("=ROW(Nowhere!A1)"), REF)

    def test_asking_where_a_cell_is_does_not_read_it(self):
        # =ROW(A1) written in A1 is not a loop; neither is ROWS over oneself
        wb = Workbook({"A1": "=ROW(A1)", "B2": "=ROWS(A1:B7)+COLUMNS(A1:B7)", "C1": "=1/0", "D1": "=ROW(C1)"})
        self.assertEqual(wb.get("A1"), 1.0)
        self.assertEqual(wb.get("B2"), 9.0)
        self.assertEqual(wb.get("D1"), 1.0)          # the error in C1 is not its row

    def test_rows_columns(self):
        self.assertEqual(evaluate("=ROWS(A1:B7)"), 7.0)
        self.assertEqual(evaluate("=COLUMNS(A:C)"), 3.0)
        self.assertEqual(evaluate("=ROWS(A:A)"), 1048576.0)
        self.assertEqual(evaluate("=ROWS({1,2;3,4;5,6})"), 3.0)
        self.assertEqual(evaluate("=ROWS(A1)"), 1.0)


class IndirectTest(unittest.TestCase):
    def test_text_to_reference(self):
        self.assertEqual(evaluate('=INDIRECT("A1")', FRUIT), 1.0)
        self.assertEqual(evaluate('=INDIRECT("B"&2)', FRUIT), "banana")
        self.assertEqual(evaluate('=INDIRECT("$C$3")', FRUIT), 30.0)
        self.assertEqual(evaluate('=SUM(INDIRECT("C1:C4"))', FRUIT), 100.0)
        self.assertEqual(evaluate('=SUM(INDIRECT("C:C"))', FRUIT), 100.0)
        self.assertEqual(evaluate('=SUM(INDIRECT("2:3"))', FRUIT), 55.0)
        self.assertEqual(evaluate('=INDIRECT("Z99")', FRUIT), 0.0)      # an empty cell shows 0

    def test_other_sheet(self):
        cells = {"Data!A1": 5, "'My sheet'!B2": 7}
        self.assertEqual(evaluate('=INDIRECT("Data!A1")', cells), 5.0)
        self.assertEqual(evaluate('=INDIRECT("\'My sheet\'!B2")', cells), 7.0)
        self.assertIs(evaluate('=INDIRECT("Nowhere!A1")', cells), REF)

    def test_not_a_reference(self):
        self.assertIs(evaluate('=INDIRECT("not a ref")'), REF)
        self.assertIs(evaluate('=INDIRECT("XFE1")'), REF)
        self.assertIs(evaluate('=INDIRECT(5)'), REF)
        self.assertIs(evaluate('=INDIRECT("")'), REF)
        self.assertIs(evaluate('=INDIRECT(A1)'), REF)                     # A1 is empty
        self.assertIs(evaluate('=INDIRECT(1/0)').__class__, VALUE.__class__)

    def test_r1c1(self):
        self.assertEqual(evaluate('=INDIRECT("R2C3",FALSE)', FRUIT), 20.0)
        wb = Workbook(FRUIT)
        wb.set("D3", '=INDIRECT("R[-1]C[-1]",FALSE)')      # one up, one left of D3: C2
        wb.set("D4", '=INDIRECT("RC1",FALSE)')             # same row, column 1: A4
        self.assertEqual(wb.get("D3"), 20.0)
        self.assertEqual(wb.get("D4"), 4.0)
        self.assertIs(evaluate('=INDIRECT("A1",FALSE)', FRUIT), REF)

    def test_r1c1_ranges(self):
        # R1C1:R3C1 = A1:A3 in A1 notation
        self.assertEqual(evaluate('=SUM(INDIRECT("R1C1:R3C1",FALSE))', FRUIT), 6.0)
        # relative range: RC[-2]:R[2]C[-2] from C1 = A1:A3
        wb = Workbook(FRUIT)
        wb.set("C5", '=SUM(INDIRECT("RC[-2]:R[2]C[-2]",FALSE))')   # from C5: A5:A7 (empty)
        self.assertEqual(wb.get("C5"), 0.0)
        wb.set("A5", 10)
        self.assertEqual(wb.get("C5"), 10.0)

    def test_r1c1_whole_row(self):
        # R2 means the entire row 2
        self.assertEqual(evaluate('=SUM(INDIRECT("R2",FALSE))', FRUIT), 22.0)  # 2 + "banana"(0) + 20
        # relative whole row
        wb = Workbook(FRUIT)
        wb.set("D3", '=SUM(INDIRECT("R[-1]",FALSE))')  # row 2
        self.assertEqual(wb.get("D3"), 22.0)

    def test_r1c1_whole_column(self):
        # C1 means the entire column A
        self.assertEqual(evaluate('=SUM(INDIRECT("C1",FALSE))', FRUIT), 10.0)  # 1+2+3+4
        # column range C1:C2 = columns A:B
        self.assertEqual(evaluate('=COLUMNS(INDIRECT("C1:C2",FALSE))', FRUIT), 2.0)

    def test_r1c1_relative_whole_row(self):
        wb = Workbook(FRUIT)
        wb.set("D2", '=SUM(INDIRECT("R[-1]",FALSE))')  # row 1: 1 + "apple"(0) + 10 = 11
        self.assertEqual(wb.get("D2"), 11.0)

    def test_the_result_is_a_reference(self):
        self.assertEqual(evaluate('=ROW(INDIRECT("B5"))'), 5.0)
        self.assertEqual(evaluate('=COLUMNS(INDIRECT("A1:C2"))'), 3.0)
        self.assertIs(evaluate('=ISREF(INDIRECT("B5"))'), True)
        # the single-reference rule (decision dc_868a382e67eb) holds through INDIRECT:
        # a text cell reached by reference is not summed, and SQRT gets the scalar
        self.assertEqual(evaluate('=SUM(INDIRECT("A1"))', {"A1": "3"}), 0.0)
        self.assertEqual(evaluate('=SQRT(INDIRECT("A1"))', {"A1": 16}), 4.0)
        self.assertEqual(evaluate('=INDIRECT("A1")+INDIRECT("C2")', FRUIT), 21.0)

    def test_more_than_one_cell_where_one_is_expected(self):
        self.assertIs(evaluate('=INDIRECT("C1:C4")', FRUIT), VALUE)


class OffsetTest(unittest.TestCase):
    def test_documented(self):
        self.assertEqual(evaluate("=OFFSET(A1,1,1)", FRUIT), "banana")
        self.assertEqual(evaluate("=OFFSET(A1,3,2)", FRUIT), 40.0)
        self.assertEqual(evaluate("=SUM(OFFSET(A1,0,2,4,1))", FRUIT), 100.0)
        self.assertIs(evaluate("=OFFSET(A1,-1,0)", FRUIT), REF)
        self.assertIs(evaluate("=OFFSET(A1,0,-1)", FRUIT), REF)

    def test_size(self):
        self.assertEqual(evaluate("=SUM(OFFSET(A1:A2,2,0))", FRUIT), 7.0)        # keeps 2x1: A3:A4
        self.assertEqual(evaluate("=SUM(OFFSET(A1,0,0,,3))", {"A1": 1, "B1": 2, "C1": 4}), 7.0)
        self.assertEqual(evaluate("=SUM(OFFSET(C4,0,0,-2,1))", FRUIT), 70.0)     # counts back: C3:C4
        self.assertIs(evaluate("=OFFSET(A1,0,0,0,1)", FRUIT), REF)
        self.assertEqual(evaluate("=ROWS(OFFSET(A1,1,1,3,2))"), 3.0)
        self.assertEqual(evaluate("=ROW(OFFSET(B2,3,0))"), 5.0)
        self.assertEqual(evaluate("=OFFSET(A1,1.9,2.9)", FRUIT), 20.0)           # counts are truncated

    def test_base_must_be_a_reference(self):
        self.assertIs(evaluate("=OFFSET(5,1,1)"), VALUE)
        self.assertEqual(evaluate('=OFFSET(INDIRECT("A1"),1,2)', FRUIT), 20.0)
        self.assertEqual(evaluate("=OFFSET(Data!A1,1,0)", {"Data!A2": 9}), 9.0)

    def test_the_anchor_is_not_read(self):
        # the classic running total: the anchor is the formula's own cell
        wb = Workbook({"A1": "=SUM(OFFSET(A1,1,0,3,1))", "A2": 1, "A3": 2, "A4": 4})
        self.assertEqual(wb.get("A1"), 7.0)
        wb.set("A3", 10)
        self.assertEqual(wb.get("A1"), 15.0)

    def test_a_range_that_holds_its_own_cell_is_a_loop(self):
        wb = Workbook({"A1": "=SUM(OFFSET(A1,0,0,3,1))", "A2": 1})
        with self.assertRaises(CircularReference):
            wb.get("A1")
        wb = Workbook({"A1": '=INDIRECT("A1")'})
        with self.assertRaises(CircularReference):
            wb.get("A1")
        wb = Workbook({"A1": '=INDIRECT("B1")+1', "B1": '=INDIRECT("A1")+1'})
        with self.assertRaises(CircularReference):
            wb.get("A1")


class AboutTheReferenceTest(unittest.TestCase):
    def test_isref(self):
        self.assertIs(evaluate("=ISREF(A1)"), True)
        self.assertIs(evaluate("=ISREF(A1:B3)"), True)
        self.assertIs(evaluate("=ISREF(1)"), False)
        self.assertIs(evaluate('=ISREF("A1")'), False)
        self.assertIs(evaluate('=ISREF(INDIRECT("nope"))'), False)
        self.assertIs(evaluate("=ISREF(A1)", {"A1": "=1/0"}), True)     # a reference to an error is one

    def test_isformula_formulatext(self):
        wb = Workbook({"A1": "=1+1", "A2": 2, "B1": "=ISFORMULA(A1)", "B2": "=ISFORMULA(A2)",
                       "B3": "=ISFORMULA(A3)", "C1": "=FORMULATEXT(A1)", "C2": "=FORMULATEXT(A2)",
                       "D1": "=ISFORMULA(D1)"})
        self.assertIs(wb.get("B1"), True)
        self.assertIs(wb.get("B2"), False)
        self.assertIs(wb.get("B3"), False)
        self.assertEqual(wb.get("C1"), "=1+1")
        self.assertIs(wb.get("C2"), NA)
        self.assertIs(wb.get("D1"), True)            # about itself: no loop
        self.assertIs(evaluate("=ISFORMULA(5)"), VALUE)
        # it follows the cell: a value replaced by a formula, and back
        wb.set("A2", "=A1")
        self.assertIs(wb.get("B2"), True)
        self.assertEqual(wb.get("C2"), "=A1")
        wb.set("A1", 3)
        self.assertIs(wb.get("B1"), False)

    def test_address(self):
        self.assertEqual(evaluate("=ADDRESS(2,3)"), "$C$2")
        self.assertEqual(evaluate("=ADDRESS(2,3,4)"), "C2")
        self.assertEqual(evaluate("=ADDRESS(2,3,1,FALSE)"), "R2C3")
        self.assertEqual(evaluate("=ADDRESS(2,3,2,FALSE)"), "R2C[3]")
        self.assertEqual(evaluate("=ADDRESS(2,3,4,FALSE)"), "R[2]C[3]")
        self.assertEqual(evaluate('=ADDRESS(2,3,1,TRUE,"My sheet")'), "'My sheet'!$C$2")
        self.assertEqual(evaluate("=INDIRECT(ADDRESS(2,2,4))", FRUIT), "banana")
        self.assertEqual(evaluate("=ADDRESS(ROW(B5),COLUMN(B5),4)"), "B5")


class RecalculationTest(unittest.TestCase):
    """The dependency of an INDIRECT is known only when it runs."""

    def test_the_target_cell_changes(self):
        wb = Workbook({"A1": "B1", "B1": 5, "C1": "=INDIRECT(A1)*2"})
        self.assertEqual(wb.get("C1"), 10.0)
        wb.set("B1", 7)                              # nothing in C1's text mentions B1
        self.assertEqual(wb.get("C1"), 14.0)

    def test_the_text_changes_to_another_target(self):
        wb = Workbook({"A1": "B1", "B1": 5, "B2": 100, "C1": "=INDIRECT(A1)*2", "D1": "=C1+1"})
        self.assertEqual(wb.get("D1"), 11.0)
        wb.set("A1", "B2")
        self.assertEqual(wb.get("C1"), 200.0)
        self.assertEqual(wb.get("D1"), 201.0)        # and what depends on C1 follows
        wb.set("B2", 1)
        self.assertEqual(wb.get("D1"), 3.0)

    def test_the_old_target_is_forgotten(self):
        wb = Workbook({"A1": "B1", "B1": 5, "B2": 100, "C1": "=INDIRECT(A1)"})
        self.assertEqual(wb.get("C1"), 5.0)
        wb.set("A1", "B2")
        self.assertEqual(wb.get("C1"), 100.0)
        c1 = wb.sheet().cells[(1, 3)]
        wb.set("B1", 6)                              # C1 left B1: it must not go stale
        self.assertFalse(c1.stale)
        wb.set("B2", 101)
        self.assertTrue(c1.stale)
        self.assertEqual(wb.get("C1"), 101.0)
        # ... and the old target may now depend on C1 without a false loop
        wb.set("B1", "=C1+1")
        self.assertEqual(wb.get("B1"), 102.0)

    def test_the_target_is_a_formula_that_is_stale(self):
        wb = Workbook({"A1": 1, "B1": "=A1*10", "C1": '=INDIRECT("B1")+1', "D1": "=C1*2"})
        self.assertEqual(wb.get("D1"), 22.0)
        wb.set("A1", 2)                              # A1 -> B1 -> (run time) C1 -> D1
        self.assertEqual(wb.get("D1"), 42.0)
        self.assertEqual(wb.get("C1"), 21.0)

    def test_a_range_target(self):
        wb = Workbook({"A1": 1, "A2": 2, "A3": 3, "B1": "A1:A2", "C1": "=SUM(INDIRECT(B1))"})
        self.assertEqual(wb.get("C1"), 3.0)
        wb.set("A2", 20)
        self.assertEqual(wb.get("C1"), 21.0)
        wb.set("A3", 30)                             # outside A1:A2
        self.assertFalse(wb.sheet().cells[(1, 3)].stale)
        wb.set("B1", "A1:A3")
        self.assertEqual(wb.get("C1"), 51.0)
        wb.set("A3", 300)
        self.assertEqual(wb.get("C1"), 321.0)

    def test_a_cell_that_appears_in_the_target(self):
        wb = Workbook({"A1": '=INDIRECT("B5")'})
        self.assertEqual(wb.get("A1"), 0.0)
        wb.set("B5", 8)
        self.assertEqual(wb.get("A1"), 8.0)
        wb.clear("B5")
        self.assertEqual(wb.get("A1"), 0.0)

    def test_a_sheet_that_appears(self):
        wb = Workbook({"A1": '=INDIRECT("Later!A1")'})
        self.assertIs(wb.get("A1"), REF)
        wb.set("Later!A1", 3)
        self.assertEqual(wb.get("A1"), 3.0)

    def test_offset_whose_distance_is_a_cell(self):
        wb = Workbook({"A1": 1, "A2": 2, "A3": 3, "B1": 0, "C1": "=OFFSET(A1,B1,0)"})
        self.assertEqual(wb.get("C1"), 1.0)
        wb.set("B1", 2)
        self.assertEqual(wb.get("C1"), 3.0)
        wb.set("A3", 33)
        self.assertEqual(wb.get("C1"), 33.0)
        wb.set("A1", 11)                             # the anchor is not read: C1 stays as it is
        self.assertFalse(wb.sheet().cells[(1, 3)].stale)

    def test_a_long_chain_does_not_recurse(self):
        # each cell reaches the previous one by INDIRECT only: 20,000 deep
        n = 20000
        wb = Workbook({"A1": 1})
        for i in range(2, n + 1):
            wb.set("A%d" % i, '=INDIRECT("A%d")+1' % (i - 1))
        self.assertEqual(wb.get("A%d" % n), float(n))
        wb.set("A1", 5)
        self.assertEqual(wb.get("A%d" % n), float(n + 4))

    def test_a_range_of_stale_formulas(self):
        wb = Workbook({"A1": 1})
        for i in range(2, 301):
            wb.set("A%d" % i, "=A%d+1" % (i - 1))
        wb.set("B1", '=SUM(INDIRECT("A1:A300"))')
        self.assertEqual(wb.get("B1"), 45150.0)
        wb.set("A1", 2)
        self.assertEqual(wb.get("B1"), 45450.0)

    def test_recalculate_everything(self):
        wb = Workbook({"A1": "B1", "B1": 5, "C1": "=INDIRECT(A1)", "D1": "=OFFSET(C1,0,-2)"})
        wb.recalculate()
        self.assertEqual(wb.get("C1"), 5.0)
        self.assertEqual(wb.get("D1"), "B1")


class RunTimeRangeTest(unittest.TestCase):
    """A1:INDEX(...) builds the range when the formula runs; INDEX answers a reference."""

    def test_a_range_ending_in_index(self):
        self.assertEqual(evaluate("=SUM(A1:INDEX(A:A,3))", FRUIT), 6.0)
        self.assertEqual(evaluate("=SUM(A2:INDEX(A:A,4))", FRUIT), 9.0)

    def test_index_of_a_reference_answers_a_reference(self):
        self.assertEqual(evaluate("=ROW(INDEX(B2:B9,3))", FRUIT), 4.0)
        self.assertEqual(evaluate("=COLUMN(INDEX(B2:C4,2,2))", FRUIT), 3.0)
        self.assertEqual(evaluate("=INDEX(B2:B9,3)", FRUIT), "date")
        self.assertEqual(evaluate("=INDEX(A1:A4,2)+1", FRUIT), 3.0)

    def test_index_of_a_value_is_not_a_reference(self):
        self.assertEqual(evaluate("=INDEX({1,2;3,4},2,2)", {}), 4.0)
        self.assertIs(evaluate("=A1:INDEX({1,2},1,2)", FRUIT), VALUE)

    def test_out_of_the_range_is_ref(self):
        self.assertIs(evaluate("=SUM(A1:INDEX(A1:A4,9))", FRUIT), REF)

    def test_the_range_follows_the_cells_it_covers(self):
        wb = Workbook({"A1": 1, "A2": 2, "A3": 3, "A4": 4, "C1": "=SUM(A1:INDEX(A:A,3))"})
        self.assertEqual(wb.get("C1"), 6.0)
        wb.set("A3", 30)
        self.assertEqual(wb.get("C1"), 33.0)
        wb.set("A5", 500)                            # below the end: not in the range
        self.assertEqual(wb.get("C1"), 33.0)
        wb.set("A4", 40)                             # A4 is below the end, A1:A3: not read
        self.assertEqual(wb.get("C1"), 33.0)

    def test_the_end_moves_with_a_cell(self):
        wb = Workbook({"A1": 1, "A2": 2, "A3": 3, "A4": 4, "B1": 2, "C1": "=SUM(A1:INDEX(A1:A4,B1))"})
        self.assertEqual(wb.get("C1"), 3.0)
        wb.set("B1", 4)
        self.assertEqual(wb.get("C1"), 10.0)

    def test_the_formula_text_comes_back_unchanged(self):
        from gridless.parser import parse, to_formula
        for f in ("=SUM(A1:INDEX(A:A,3))", "=ROW(INDEX(B2:B9,3))", "=SUM($A$1:INDEX(A:A,$B$1))"):
            self.assertEqual(to_formula(parse(f)), f)


if __name__ == "__main__":
    unittest.main()
