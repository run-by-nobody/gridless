"""Regression and two-sample tests (gridless/functions/regression.py):
LINEST, LOGEST, TREND, FORECAST[.LINEAR], RSQ, STEYX, COVARIANCE.P/S,
T.TEST, CHISQ.TEST.

Every expected value is justified: either a number from Microsoft's own
function-reference example pages (checked by hand here, never by running the
engine) or a value computed by hand from the closed-form formula in a comment.
No expected value is read back out of gridless."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import gridless.functions.statistics  # noqa: E402,F401  (registers regression)
from fnhelp import call, R, col  # noqa: E402
from gridless.values import RangeValue, DIV0, NA, NUM, is_error  # noqa: E402


def near(a, b, tol=1e-6):
    return isinstance(a, float) and abs(a - b) <= tol * max(1.0, abs(b))


class TestSimpleRegression(unittest.TestCase):
    # Microsoft example data shared by SLOPE/INTERCEPT/RSQ/STEYX:
    # known_ys = 2,3,9,1,8,7,5 ; known_xs = 6,5,11,7,5,4,4
    YS = col(2, 3, 9, 1, 8, 7, 5)
    XS = col(6, 5, 11, 7, 5, 4, 4)

    def test_rsq(self):
        # RSQ = r^2.  Microsoft reference page gives 0.05795.
        self.assertTrue(near(call("RSQ", self.YS, self.XS), 0.0579501916))

    def test_steyx(self):
        # Microsoft reference page gives 3.305719.
        self.assertTrue(near(call("STEYX", self.YS, self.XS), 3.3057189502))

    def test_forecast_linear(self):
        # Microsoft FORECAST.LINEAR page: FORECAST.LINEAR(30, {6,7,9,15,21},
        # {20,28,31,38,40}) = 10.607253.
        ys = col(6, 7, 9, 15, 21)
        xs = col(20, 28, 31, 38, 40)
        self.assertTrue(near(call("FORECAST.LINEAR", 30, ys, xs), 10.6072530864))
        self.assertTrue(near(call("FORECAST", 30, ys, xs), 10.6072530864))

    def test_covariance(self):
        # Microsoft COVARIANCE.P / .S pages: {3,2,4,5,6} vs {9,7,12,15,17}.
        a = col(3, 2, 4, 5, 6)
        b = col(9, 7, 12, 15, 17)
        self.assertEqual(call("COVARIANCE.P", a, b), 5.2)
        self.assertEqual(call("COVARIANCE.S", a, b), 6.5)
        self.assertEqual(call("COVAR", a, b), 5.2)   # legacy alias = .P

    def test_mismatched_lengths_na(self):
        self.assertIs(call("RSQ", col(1, 2, 3), col(1, 2)), NA)
        self.assertIs(call("FORECAST", 1, col(1, 2, 3), col(1, 2)), NA)


class TestLinest(unittest.TestCase):
    def test_exact_line(self):
        # y = 2x + 1 fits exactly: coefficients {slope, intercept} = {2, 1}.
        out = call("LINEST", col(1, 9, 5, 7), col(0, 4, 2, 3))
        self.assertIsInstance(out, RangeValue)
        self.assertTrue(near(out.rows[0][0], 2.0))
        self.assertTrue(near(out.rows[0][1], 1.0))

    def test_default_x_is_one_to_n(self):
        # No known_xs: x = 1,2,3,4.  y = 3,5,7,9 -> slope 2, intercept 1.
        out = call("LINEST", col(3, 5, 7, 9))
        self.assertTrue(near(out.rows[0][0], 2.0))
        self.assertTrue(near(out.rows[0][1], 1.0))

    def test_full_stats(self):
        # Data as TestSimpleRegression.  Hand-computed from the closed forms:
        #   slope=11/36=0.305556, intercept=5-6*slope=3.166667
        #   ssreg=11^2/36=3.361111, ssresid=58-ssreg=54.638889, df=5
        #   sey=sqrt(ssresid/5)=3.305719, r2=ssreg/58=0.0579502
        #   F=(ssreg/1)/(ssresid/5)=0.307575
        #   se_slope=sqrt(sey^2/36)=0.550953
        #   se_int=sey*sqrt(1/7+1)=3.533962
        out = call("LINEST", col(2, 3, 9, 1, 8, 7, 5),
                   col(6, 5, 11, 7, 5, 4, 4), True, True)
        r = out.rows
        self.assertEqual(len(r), 5)
        self.assertTrue(near(r[0][0], 0.3055555556))
        self.assertTrue(near(r[0][1], 3.1666666667))
        self.assertTrue(near(r[1][0], 0.5509531584))
        self.assertTrue(near(r[1][1], 3.5339622082))
        self.assertTrue(near(r[2][0], 0.0579501916))
        self.assertTrue(near(r[2][1], 3.3057189502))
        self.assertTrue(near(r[3][0], 0.3075749873))
        self.assertEqual(r[3][1], 5.0)
        self.assertTrue(near(r[4][0], 3.3611111111))
        self.assertTrue(near(r[4][1], 54.6388888889))

    def test_multiple_regression(self):
        # y = 3 + 2*x1 + 5*x2, exact.  LINEST order: {m2, m1, b}.
        out = call("LINEST", col(10, 12, 15, 19),
                   R([1, 1], [2, 1], [1, 2], [3, 2]))
        self.assertTrue(near(out.rows[0][0], 5.0))   # m2
        self.assertTrue(near(out.rows[0][1], 2.0))   # m1
        self.assertTrue(near(out.rows[0][2], 3.0))   # b

    def test_no_const(self):
        # const=FALSE forces intercept 0.  y = 2x through the origin.
        out = call("LINEST", col(2, 4, 6), col(1, 2, 3), False)
        self.assertTrue(near(out.rows[0][0], 2.0))
        self.assertEqual(out.rows[0][1], 0.0)


class TestLogest(unittest.TestCase):
    def test_exact_exponential(self):
        # y = 2 * 3^x : LOGEST returns {base, coefficient} = {3, 2}.
        out = call("LOGEST", col(2, 6, 18, 54), col(0, 1, 2, 3))
        self.assertTrue(near(out.rows[0][0], 3.0))
        self.assertTrue(near(out.rows[0][1], 2.0))

    def test_non_positive_y_is_num(self):
        self.assertIs(call("LOGEST", col(1, 0, 4), col(1, 2, 3)), NUM)


class TestTrend(unittest.TestCase):
    def test_predict_new_points(self):
        # y = 2x + 1 ; predict x = 5,6 -> 11,13.
        out = call("TREND", col(1, 9, 5, 7), col(0, 4, 2, 3), col(5, 6))
        self.assertTrue(near(out.rows[0][0], 11.0))
        self.assertTrue(near(out.rows[1][0], 13.0))

    def test_default_new_is_known(self):
        out = call("TREND", col(3, 5, 7, 9))
        self.assertTrue(near(out.rows[0][0], 3.0))
        self.assertTrue(near(out.rows[3][0], 9.0))


class TestTTest(unittest.TestCase):
    # Microsoft T.TEST page: array1 = 3,4,5,8,9,1,2,4,5 ;
    #                        array2 = 6,19,3,2,14,4,5,17,1
    A = col(3, 4, 5, 8, 9, 1, 2, 4, 5)
    B = col(6, 19, 3, 2, 14, 4, 5, 17, 1)

    def test_paired_two_tail(self):
        # Microsoft reference page: T.TEST(A, B, 2, 1) = 0.196016.
        self.assertTrue(near(call("T.TEST", self.A, self.B, 2, 1), 0.1960157849))

    def test_one_tail_is_half(self):
        two = call("T.TEST", self.A, self.B, 2, 1)
        one = call("T.TEST", self.A, self.B, 1, 1)
        self.assertTrue(near(one, two / 2.0))

    def test_type_bounds(self):
        self.assertIs(call("T.TEST", self.A, self.B, 3, 1), NUM)   # bad tails
        self.assertIs(call("T.TEST", self.A, self.B, 2, 4), NUM)   # bad type

    def test_welch_vs_pooled_differ(self):
        p2 = call("T.TEST", self.A, self.B, 2, 2)
        p3 = call("T.TEST", self.A, self.B, 2, 3)
        self.assertTrue(isinstance(p2, float) and isinstance(p3, float))
        self.assertNotAlmostEqual(p2, p3)


class TestChisqTest(unittest.TestCase):
    def test_one_row(self):
        # actual 10,20,30,40 against expected 25 each:
        #   chi^2 = (225+25+25+225)/25 = 20, df = 4-1 = 3.
        #   right tail of chi^2(3) at 20 = 0.00016974 (hand-checked).
        v = call("CHISQ.TEST", R([10, 20, 30, 40]), R([25, 25, 25, 25]))
        self.assertTrue(near(v, 0.0001697424, tol=1e-4))

    def test_table_df(self):
        # 2x2 table has df = (2-1)(2-1) = 1.  Equal tables -> chi^2 = 0 -> p = 1.
        v = call("CHISQ.TEST", R([10, 20], [30, 40]), R([10, 20], [30, 40]))
        self.assertTrue(near(v, 1.0))

    def test_zero_expected_is_div0(self):
        self.assertIs(call("CHISQ.TEST", R([1, 2]), R([0, 2])), DIV0)

    def test_shape_mismatch_na(self):
        self.assertIs(call("CHISQ.TEST", R([1, 2, 3]), R([1, 2])), NA)


if __name__ == "__main__":
    unittest.main()
