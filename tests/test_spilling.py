"""Spilling: a computed array fills the cells next to its formula's cell.
Standard library only.  Task tk_b5fa95b60c61."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from gridless.values import BLANK, SPILL, ErrorValue  # noqa: E402
from gridless.workbook import Workbook  # noqa: E402


class SpillTest(unittest.TestCase):

    def test_sequence_fills_the_cells_below(self):
        wb = Workbook()
        wb.set("A1", "=SEQUENCE(3)")
        self.assertEqual([wb.get("A1"), wb.get("A2"), wb.get("A3")], [1.0, 2.0, 3.0])
        self.assertIs(wb.get("A4"), BLANK)

    def test_a_blocked_spill_is_spill_and_fills_nothing(self):
        wb = Workbook()
        wb.set("A2", 5)
        wb.set("A1", "=SEQUENCE(3)")
        self.assertEqual(wb.get("A1"), SPILL)
        self.assertEqual(wb.get("A2"), 5.0)
        self.assertIs(wb.get("A3"), BLANK)

    def test_clearing_the_blocker_makes_the_spill_come_back(self):
        wb = Workbook()
        wb.set("A2", 5)
        wb.set("A1", "=SEQUENCE(3)")
        wb.clear("A2")
        self.assertEqual(wb.get("A1"), 1.0)
        self.assertEqual(wb.get("A2"), 2.0)
        self.assertEqual(wb.get("A3"), 3.0)

    def test_a_reader_of_a_spill_cell_follows_its_formula(self):
        wb = Workbook()
        wb.set("A1", "=SEQUENCE(2)")
        wb.set("D1", "=A2*100")
        self.assertEqual(wb.get("A1"), 1.0)          # the array is computed first
        self.assertEqual(wb.get("D1"), 200.0)
        wb.set("A1", "=SEQUENCE(2,1,5)")
        self.assertEqual(wb.get("D1"), 600.0)

    def test_a_reader_written_before_its_array_follows_it(self):
        # documented gap (docs/ARRAYS.md): reading D1 while A1 is still stale and A2 is
        # empty answers 0 until A1 is computed; once A1 is, D1 is marked stale and follows
        wb = Workbook()
        wb.set("D1", "=A2*100")
        wb.set("A1", "=SEQUENCE(2)")
        self.assertEqual(wb.get("A1"), 1.0)
        self.assertEqual(wb.get("D1"), 200.0)

    def test_shrinking_the_array_empties_the_old_cells(self):
        wb = Workbook()
        wb.set("A1", "=SEQUENCE(3)")
        wb.set("A1", "=SEQUENCE(1,1,7)")
        self.assertEqual(wb.get("A1"), 7.0)
        self.assertIs(wb.get("A2"), BLANK)
        self.assertIs(wb.get("A3"), BLANK)

    def test_writing_into_a_spill_cell_blocks_it(self):
        wb = Workbook()
        wb.set("A1", "=SEQUENCE(3)")
        wb.set("A2", 99)
        self.assertEqual(wb.get("A1"), SPILL)
        self.assertEqual(wb.get("A2"), 99.0)

    def test_a_range_reference_does_not_spill(self):
        # docs/ARRAYS.md A5: a written range alone stays #VALUE!
        wb = Workbook({"B1": 1, "B2": 2})
        wb.set("A1", "=B1:B2")
        self.assertEqual(wb.get("A1"), ErrorValue.of("#VALUE!"))
        self.assertIs(wb.get("A2"), BLANK)

    def test_the_cell_outside_the_grid_is_spill(self):
        wb = Workbook()
        wb.set("A1048576", "=SEQUENCE(2)")
        self.assertEqual(wb.get("A1048576"), SPILL)

    def test_spilled_values_are_summed_by_a_range(self):
        wb = Workbook()
        wb.set("A1", "=SEQUENCE(4)")
        wb.set("C1", "=SUM(A1:A4)")
        self.assertEqual(wb.get("C1"), 10.0)


if __name__ == "__main__":
    unittest.main()
