"""SUM of a long column, and a column of running totals (Workbook._column_total).

    python -m pytest tests/test_running_totals.py -q
"""
import math
import os
import random
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gridless import Workbook, display


class RunningTotals(unittest.TestCase):
    def test_every_row(self):
        wb = Workbook()
        for r in range(1, 401):
            wb.set("A%d" % r, r)
            wb.set("B%d" % r, "=SUM(A$1:A%d)" % r)
        for r in (400, 1, 63, 64, 65, 128, 129, 300):
            self.assertEqual(wb.get("B%d" % r), r * (r + 1) / 2.0)

    def test_a_changed_cell(self):
        wb = Workbook()
        rnd = random.Random(1)
        cells = [rnd.randint(-50, 50) for _ in range(300)]
        for i, v in enumerate(cells):
            wb.set("A%d" % (i + 1), v)
        wb.set("C1", "=SUM(A1:A300)")
        wb.set("C2", "=SUM(A5:A200)")
        for _ in range(200):
            i = rnd.randrange(300)
            cells[i] = rnd.randint(-50, 50)
            wb.set("A%d" % (i + 1), cells[i])
            self.assertEqual(wb.get("C1"), sum(cells))
            self.assertEqual(wb.get("C2"), sum(cells[4:200]))

    def test_formulas_in_the_column(self):
        wb = Workbook()
        wb.set("D1", 2)
        for r in range(1, 151):
            wb.set("A%d" % r, "=D$1*%d" % r)
        wb.set("C1", "=SUM(A1:A150)")
        self.assertEqual(wb.get("C1"), 22650.0)
        wb.set("D1", 3)
        self.assertEqual(wb.get("C1"), 33975.0)

    def test_text_blanks_and_errors(self):
        wb = Workbook()
        for r in range(1, 101):
            wb.set("A%d" % r, 1)
        wb.set("C1", "=SUM(A1:A100)")
        wb.set("A10", "ten")
        wb.set("A11", True)
        wb.set("A12", None)
        self.assertEqual(wb.get("C1"), 97.0)
        wb.set("A90", "=1/0")
        self.assertEqual(display(wb.get("C1")), "#DIV/0!")
        wb.set("A90", 5)
        self.assertEqual(wb.get("C1"), 101.0)

    def test_exact(self):
        values = [1e16, 1.0, -1e16, 0.1] * 50
        wb = Workbook()
        for i, v in enumerate(values):
            wb.set("A%d" % (i + 1), v)
        self.assertEqual(wb.evaluate("=SUM(A1:A200)"), math.fsum(values))

    def test_time(self):
        wb = Workbook()
        for r in range(1, 3001):
            wb.set("A%d" % r, r)
            wb.set("B%d" % r, "=SUM(A$1:A%d)" % r)
        start = time.perf_counter()
        self.assertEqual(wb.get("B3000"), 4501500.0)
        for r in range(1, 3001):
            wb.get("B%d" % r)
        self.assertLess(time.perf_counter() - start, 5.0)


if __name__ == "__main__":
    unittest.main()
