import math
import unittest
from fnhelp import call, R, col
from gridless.values import VALUE, NA, DIV0, NUM


class Sums(unittest.TestCase):
    def test_sum_range_vs_typed(self):
        self.assertEqual(call("SUM", "3", True), 4.0)
        self.assertEqual(call("SUM", col("3", True, 2)), 2.0)   # text and booleans in cells: skipped
        self.assertEqual(call("SUM", R(["3"])), 0.0)            # SUM(A1) with A1 = "3"
        self.assertIs(call("SUM", "abc"), VALUE)
        self.assertIs(call("SUM", col(1, NA, DIV0)), NA)        # first error of the range
        self.assertAlmostEqual(call("SUM", 0.1, 0.2), 0.3)
        self.assertEqual(call("PRODUCT", col(2, "x", 3), 2), 12.0)
        self.assertEqual(call("SUMSQ", 3, 4), 25.0)

    def test_sumproduct(self):
        self.assertEqual(call("SUMPRODUCT", col(1, 2, 3), col(4, 5, 6)), 32.0)
        self.assertEqual(call("SUMPRODUCT", col(1, "x"), col(4, 5)), 4.0)   # text counts as 0
        self.assertIs(call("SUMPRODUCT", col(1, 2), col(1, 2, 3)), VALUE)

    def test_sumif(self):
        a, b = col(5, 10, 15, "x", None), col(1, 2, 3, 4, 5)
        self.assertEqual(call("SUMIF", a, ">=10"), 25.0)
        self.assertEqual(call("SUMIF", a, 10), 10.0)
        self.assertEqual(call("SUMIF", a, ">=10", b), 5.0)
        self.assertEqual(call("SUMIF", a, "x", b), 4.0)
        self.assertEqual(call("SUMIF", a, "", b), 5.0)          # blank cell
        self.assertEqual(call("SUMIF", a, "<>10", b), 13.0)
        names = col("apple", "Avocado", "banana", "a*")
        self.assertEqual(call("SUMIF", names, "a*", col(1, 2, 4, 8)), 11.0)
        self.assertEqual(call("SUMIF", names, "a~*", col(1, 2, 4, 8)), 8.0)
        self.assertEqual(call("SUMIF", names, "?????", col(1, 2, 4, 8)), 1.0)
        self.assertEqual(call("SUMIF", col("10", 10), "10", col(1, 2)), 3.0)  # "10" matches text and number

    def test_sumifs(self):
        v, a, b = col(1, 2, 4, 8), col("x", "y", "x", "x"), col(5, 5, 20, 30)
        self.assertEqual(call("SUMIFS", v, a, "x", b, ">=20"), 12.0)
        self.assertEqual(call("SUMIFS", v, a, "x", b, "<20"), 1.0)
        self.assertIs(call("SUMIFS", v, col("x", "y"), "x"), VALUE)   # shapes differ


class Rounding(unittest.TestCase):
    def test_round(self):
        self.assertEqual(call("ROUND", 2.5, 0), 3.0)
        self.assertEqual(call("ROUND", -2.5, 0), -3.0)          # half away from zero
        self.assertEqual(call("ROUND", 2.675, 2), 2.68)
        self.assertEqual(call("ROUND", 1.005, 2), 1.01)
        self.assertEqual(call("ROUND", 1234.5, -2), 1200.0)
        self.assertEqual(call("ROUNDUP", 3.2, 0), 4.0)
        self.assertEqual(call("ROUNDUP", -3.2, 0), -4.0)
        self.assertEqual(call("ROUNDDOWN", -3.9, 0), -3.0)
        self.assertEqual(call("TRUNC", -8.9), -8.0)
        self.assertEqual(call("INT", -8.9), -9.0)               # INT goes down, TRUNC toward zero
        self.assertEqual(call("MROUND", 10, 3), 9.0)
        self.assertIs(call("MROUND", 5, -2), NUM)

    def test_ceiling_floor(self):
        self.assertEqual(call("CEILING", 2.5, 1), 3.0)
        self.assertEqual(call("CEILING", -2.5, -2), -4.0)
        self.assertEqual(call("CEILING", -2.5, 2), -2.0)
        self.assertIs(call("CEILING", 2.5, -2), NUM)
        self.assertAlmostEqual(call("CEILING", 0.234, 0.01), 0.24)
        self.assertEqual(call("FLOOR", 3.7, 2), 2.0)
        self.assertEqual(call("FLOOR", -2.5, -2), -2.0)
        self.assertIs(call("FLOOR", 2.5, -2), NUM)
        self.assertIs(call("FLOOR", 2.5, 0), DIV0)
        self.assertAlmostEqual(call("FLOOR", 0.6, 0.2), 0.6)
        self.assertEqual(call("CEILING.MATH", -5.5, 2), -4.0)
        self.assertEqual(call("CEILING.MATH", -5.5, 2, -1), -6.0)
        self.assertEqual(call("FLOOR.MATH", -5.5, 2), -6.0)
        self.assertEqual(call("EVEN", 1.5), 2.0)
        self.assertEqual(call("EVEN", -1), -2.0)
        self.assertEqual(call("ODD", 2), 3.0)
        self.assertEqual(call("ODD", -2), -3.0)
        self.assertEqual(call("ODD", 0), 1.0)


class Arithmetic(unittest.TestCase):
    def test_mod(self):
        self.assertEqual(call("MOD", 3, 2), 1.0)
        self.assertEqual(call("MOD", -3, 2), 1.0)               # sign of the divisor
        self.assertEqual(call("MOD", 3, -2), -1.0)
        self.assertIs(call("MOD", 3, 0), DIV0)
        self.assertEqual(call("QUOTIENT", -7, 2), -3.0)
        self.assertIs(call("QUOTIENT", 1, 0), DIV0)

    def test_power_roots(self):
        self.assertEqual(call("POWER", 2, 10), 1024.0)
        self.assertIs(call("POWER", 0, 0), NUM)
        self.assertIs(call("POWER", 0, -1), DIV0)
        self.assertIs(call("POWER", -8, 0.5), NUM)
        self.assertIs(call("POWER", 10, 400), NUM)
        self.assertEqual(call("SQRT", "16"), 4.0)
        self.assertIs(call("SQRT", -1), NUM)
        self.assertIs(call("SQRT", "x"), VALUE)
        self.assertIs(call("SQRT", NA), NA)
        self.assertEqual(call("ABS", -2), 2.0)
        self.assertEqual(call("SIGN", -2), -1.0)
        self.assertIs(call("LN", 0), NUM)
        self.assertEqual(call("LOG", 8, 2), 3.0)
        self.assertEqual(call("LOG", 1000), 3.0)
        self.assertEqual(call("LOG10", 100), 2.0)
        self.assertIs(call("EXP", 1000), NUM)
        self.assertEqual(call("PI"), math.pi)

    def test_integers(self):
        self.assertEqual(call("FACT", 5), 120.0)
        self.assertEqual(call("FACT", 0), 1.0)
        self.assertIs(call("FACT", -1), NUM)
        self.assertEqual(call("COMBIN", 8, 2), 28.0)
        self.assertIs(call("COMBIN", 2, 8), NUM)
        self.assertEqual(call("GCD", 24, 36), 12.0)
        self.assertEqual(call("LCM", 4, 6), 12.0)
        self.assertIs(call("GCD", -4, 6), NUM)

    def test_trig(self):
        self.assertAlmostEqual(call("SIN", math.pi / 2), 1.0)
        self.assertIs(call("ASIN", 2), NUM)
        self.assertAlmostEqual(call("ATAN2", 1, 1), math.pi / 4)
        self.assertIs(call("ATAN2", 0, 0), DIV0)
        self.assertAlmostEqual(call("DEGREES", math.pi), 180.0)
        self.assertAlmostEqual(call("RADIANS", 180), math.pi)
        self.assertIn(call("RANDBETWEEN", 1, 3), (1.0, 2.0, 3.0))
        self.assertIs(call("RANDBETWEEN", 3, 1), NUM)
        self.assertTrue(0 <= call("RAND") < 1)


if __name__ == "__main__":
    unittest.main()
