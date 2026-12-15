"""Ranges taller than TALL bands (more than 32 bands of 128 rows) are kept apart
in the index and always asked. A change in any row of such a range must reach
every formula that reads it: SUM, SUMIF, a chained cell, another sheet.
Rows 1 to 4224 make 33 bands."""
import unittest

from gridless import Workbook

LAST = 4224  # 33 bands of 128 rows


def column(sheet=""):
    return {"%sA%d" % (sheet, r): 1 for r in range(1, LAST + 1)}


class TallRanges(unittest.TestCase):

    def test_sum_change_last_row(self):
        wb = Workbook(dict(column(), B1="=SUM(A1:A%d)" % LAST))
        self.assertEqual(wb.get("B1"), LAST)
        wb.set("A%d" % LAST, 10)
        self.assertEqual(wb.get("B1"), LAST - 1 + 10)

    def test_sum_change_first_row(self):
        wb = Workbook(dict(column(), B1="=SUM(A1:A%d)" % LAST))
        wb.get("B1")
        wb.set("A1", 5)
        self.assertEqual(wb.get("B1"), LAST - 1 + 5)

    def test_sum_change_middle_row(self):
        wb = Workbook(dict(column(), B1="=SUM(A1:A%d)" % LAST))
        wb.get("B1")
        wb.set("A2000", 0)
        self.assertEqual(wb.get("B1"), LAST - 1)

    def test_several_changes_one_read(self):
        wb = Workbook(dict(column(), B1="=SUM(A1:A%d)" % LAST))
        wb.get("B1")
        for r in (128, 256, 4096, LAST):
            wb.set("A%d" % r, 2)
        self.assertEqual(wb.get("B1"), LAST - 4 + 8)

    def test_formula_set_after_data_without_a_read(self):
        wb = Workbook(column())
        wb.set("B1", "=SUM(A1:A%d)" % LAST)
        wb.set("A%d" % LAST, 10)
        self.assertEqual(wb.get("B1"), LAST - 1 + 10)

    def test_sumif_on_tall_range(self):
        wb = Workbook(dict(column(), B1='=SUMIF(A1:A%d,">1",A1:A%d)' % (LAST, LAST)))
        self.assertEqual(wb.get("B1"), 0)
        wb.set("A%d" % LAST, 5)
        self.assertEqual(wb.get("B1"), 5)

    def test_chained_cell_follows_tall_range(self):
        wb = Workbook(dict(column(), B1="=SUM(A1:A%d)" % LAST, C1="=B1*2"))
        wb.get("C1")
        wb.set("A%d" % LAST, 3)
        self.assertEqual(wb.get("C1"), 2 * (LAST - 1 + 3))

    def test_tall_range_on_another_sheet(self):
        wb = Workbook(column("Sheet2!"))
        wb.set("B1", "=SUM(Sheet2!A1:A%d)" % LAST)
        wb.get("B1")
        wb.set("Sheet2!A%d" % LAST, 9)
        self.assertEqual(wb.get("B1"), LAST - 1 + 9)


if __name__ == "__main__":
    unittest.main()
