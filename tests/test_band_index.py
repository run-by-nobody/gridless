"""Range band index: a change on the last row of a range must reach the range,
at every multiple of BAND (row 128, 256, ...). The range (row-1)//BAND filing
and the changed-cell lookup must use the same band."""
import unittest

from gridless import Workbook


class BandBoundary(unittest.TestCase):

    def test_last_row_on_band_boundary_recalculates(self):
        for r in (128, 256, 384, 1024):
            with self.subTest(row=r):
                wb = Workbook({"A%d" % r: 1, "B1": "=SUM(A%d:A%d)" % (r - 8, r)})
                self.assertEqual(wb.get("B1"), 1)
                wb.set("A%d" % r, 10)
                self.assertEqual(wb.get("B1"), 10)

    def test_row_one_earlier_still_works(self):
        wb = Workbook({"A127": 1, "B1": "=SUM(A120:A127)"})
        wb.get("B1")
        wb.set("A127", 10)
        self.assertEqual(wb.get("B1"), 10)


if __name__ == "__main__":
    unittest.main()
