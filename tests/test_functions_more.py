"""Functions added after the first corpus run: each case is a documented one."""
import unittest
from fnhelp import call
from gridless.values import VALUE, NUM


class More(unittest.TestCase):
    def test_weeknum(self):
        d = lambda m, day: call("DATE", 2024, m, day)       # 1 Jan 2024 is a Monday
        self.assertEqual(call("WEEKNUM", d(1, 1)), 1.0)
        self.assertEqual(call("WEEKNUM", d(1, 6)), 1.0)
        self.assertEqual(call("WEEKNUM", d(1, 7)), 2.0)     # Sunday opens week 2
        self.assertEqual(call("WEEKNUM", d(1, 7), 2), 1.0)  # with Monday weeks it closes week 1
        self.assertEqual(call("WEEKNUM", d(12, 31)), 53.0)
        self.assertEqual(call("WEEKNUM", d(12, 30), 21), 1.0)   # ISO: belongs to 2025
        self.assertIs(call("WEEKNUM", d(1, 1), 5), NUM)

    def test_yearfrac(self):
        a, b = call("DATE", 2024, 1, 1), call("DATE", 2024, 7, 1)
        self.assertEqual(call("YEARFRAC", a, b), 0.5)
        self.assertEqual(call("YEARFRAC", b, a), 0.5)       # order does not matter
        self.assertAlmostEqual(call("YEARFRAC", a, b, 1), 182 / 366)
        self.assertAlmostEqual(call("YEARFRAC", a, b, 2), 182 / 360)
        self.assertAlmostEqual(call("YEARFRAC", a, b, 3), 182 / 365)
        self.assertEqual(call("YEARFRAC", a, b, 4), 0.5)
        self.assertIs(call("YEARFRAC", a, b, 5), NUM)

    def test_permut_address_text(self):
        self.assertEqual(call("PERMUT", 100, 3), 970200.0)
        self.assertIs(call("PERMUT", 2, 3), NUM)
        self.assertEqual(call("ADDRESS", 2, 3), "$C$2")
        self.assertEqual(call("ADDRESS", 2, 3, 2), "C$2")
        self.assertEqual(call("ADDRESS", 2, 3, 3), "$C2")
        self.assertEqual(call("ADDRESS", 2, 3, 4), "C2")
        self.assertEqual(call("ADDRESS", 1, 16384, 4), "XFD1")
        self.assertEqual(call("ADDRESS", 1, 1, 4, True, "My sheet"), "'My sheet'!A1")
        self.assertIs(call("ADDRESS", 0, 1), VALUE)
        self.assertEqual(call("TEXT", 5, "000"), "005")
        self.assertEqual(call("TEXT", -5, "000"), "-005")
        self.assertEqual(call("TEXT", 1.5, "00.00"), "01.50")
        self.assertEqual(call("TEXT", 5, "yyyy"), "1900")     # date codes (gridless/numfmt.py)


if __name__ == "__main__":
    unittest.main()
