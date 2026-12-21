"""Defined names: Workbook.define(name, reference).  Standard library only."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gridless import Workbook  # noqa: E402
from gridless.values import NAME  # noqa: E402


class DefinedNamesTest(unittest.TestCase):
    def test_redefining_a_name_changes_formulas_that_use_it(self):
        wb = Workbook()
        wb.set("B1", 5)
        wb.set("B2", 10)
        wb.define("rate", "Sheet1!$B$1")
        wb.set("C1", "=rate*2")
        self.assertEqual(wb.get("C1"), 10)
        wb.define("rate", "Sheet1!$B$2")
        self.assertEqual(wb.get("C1"), 20)

    def test_a_changed_cell_is_seen_through_the_name(self):
        wb = Workbook()
        wb.define("rate", "Sheet1!$B$1")
        wb.set("C1", "=rate+1")
        wb.set("B1", 4)
        self.assertEqual(wb.get("C1"), 5)
        wb.set("B1", 9)
        self.assertEqual(wb.get("C1"), 10)

    def test_name_as_argument_to_a_range_function(self):
        wb = Workbook()
        wb.define("data", "Sheet1!A1:A3")
        for i, v in enumerate([1, 2, 3], 1):
            wb.set("A%d" % i, v)
        wb.set("C1", "=SUM(data)")
        self.assertEqual(wb.get("C1"), 6)
        wb.set("A2", 20)
        self.assertEqual(wb.get("C1"), 24)

    def test_unknown_name_is_name_error(self):
        wb = Workbook()
        wb.set("C1", "=missing+1")
        self.assertEqual(wb.get("C1"), NAME)

    def test_bad_names_are_refused(self):
        wb = Workbook()
        for bad in ["A1", "XFD1", "TRUE", "rate ", "a b", "x*2", ""]:
            with self.assertRaises(ValueError, msg=bad):
                wb.define(bad, "Sheet1!$B$1")

    def test_target_must_be_a_reference(self):
        wb = Workbook()
        with self.assertRaises(ValueError):
            wb.define("ok", "1+2")
        with self.assertRaises(ValueError):
            wb.define("ok", "SUM(A1:A3)")


if __name__ == "__main__":
    unittest.main()
