import unittest
from fnhelp import call, R, col
from gridless.values import VALUE, NA, DIV0, NUM


class Aggregates(unittest.TestCase):
    def test_average(self):
        self.assertEqual(call("AVERAGE", col(1, 2, "x", True, None, 3)), 2.0)   # only numbers count
        self.assertIs(call("AVERAGE", col("x", None)), DIV0)                   # nothing to average
        self.assertEqual(call("AVERAGE", "4", True), 2.5)                       # typed: converted
        self.assertIs(call("AVERAGE", col(1, NA)), NA)

    def test_min_max_median(self):
        self.assertEqual(call("MIN", col("x")), 0.0)                            # no number: 0
        self.assertEqual(call("MAX", col(-3, -1), -2), -1.0)
        self.assertEqual(call("MEDIAN", col(5, 1, 3, 2)), 2.5)
        self.assertIs(call("MEDIAN", col("x")), NUM)
        self.assertEqual(call("MODE", col(1, 2, 2, 3, 3)), 2.0)                 # first met wins a tie
        self.assertIs(call("MODE.SNGL", col(1, 2, 3)), NA)

    def test_spread(self):
        d = col(2, 4, 4, 4, 5, 5, 7, 9)
        self.assertEqual(call("STDEV.P", d), 2.0)
        self.assertEqual(call("STDEVP", d), 2.0)
        self.assertEqual(call("VAR.P", d), 4.0)
        self.assertAlmostEqual(call("STDEV", d), 2.138089935299395)
        self.assertAlmostEqual(call("VAR.S", d), 32 / 7)
        self.assertIs(call("STDEV", col(5)), DIV0)                              # one value
        self.assertEqual(call("DEVSQ", d), 32.0)
        self.assertEqual(call("AVEDEV", col(1, 3)), 1.0)
        self.assertAlmostEqual(call("GEOMEAN", 4, 9), 6.0)
        self.assertIs(call("GEOMEAN", 4, 0), NUM)
        self.assertAlmostEqual(call("HARMEAN", 1, 2, 4), 12 / 7)


class Counting(unittest.TestCase):
    def test_count(self):
        r = col(1, "2", True, None, NA, "", 3)
        self.assertEqual(call("COUNT", r), 2.0)
        self.assertEqual(call("COUNT", "2", True, "x"), 2.0)                    # typed: converted when possible
        self.assertEqual(call("COUNTA", r), 6.0)                                # errors and "" count
        self.assertEqual(call("COUNTBLANK", r), 2.0)                            # blank and ""

    def test_countif(self):
        r = col(1, 5, 10, "apple", "Apple pie", "", None, True)
        self.assertEqual(call("COUNTIF", r, ">=5"), 2.0)
        self.assertEqual(call("COUNTIF", r, "apple"), 1.0)                      # whole cell, without case
        self.assertEqual(call("COUNTIF", r, "apple*"), 2.0)
        self.assertEqual(call("COUNTIF", r, "<>"), 7.0)                         # not blank
        self.assertEqual(call("COUNTIF", r, ""), 2.0)                           # blank and empty text
        self.assertEqual(call("COUNTIF", r, "="), 1.0)                          # truly blank only
        self.assertEqual(call("COUNTIF", r, True), 1.0)
        self.assertEqual(call("COUNTIF", r, "<>5"), 7.0)
        self.assertEqual(call("COUNTIF", r, 5), 1.0)
        self.assertEqual(call("COUNTIF", r, ">a"), 2.0)                         # text against text

    def test_ifs(self):
        k, v = col("a", "b", "a", "a"), col(1, 2, 3, "x")
        self.assertEqual(call("COUNTIFS", k, "a", v, ">1"), 1.0)
        self.assertIs(call("COUNTIFS", k, "a", col(1, 2), ">1"), VALUE)
        self.assertEqual(call("AVERAGEIF", k, "a", v), 2.0)
        self.assertIs(call("AVERAGEIF", k, "z", v), DIV0)
        self.assertEqual(call("AVERAGEIFS", v, k, "a"), 2.0)
        self.assertEqual(call("MAXIFS", v, k, "a"), 3.0)
        self.assertEqual(call("MINIFS", v, k, "z"), 0.0)                        # nothing matches: 0


class Order(unittest.TestCase):
    def test_large_small_rank(self):
        r = col(3, 5, 3, 5, 4, "x")
        self.assertEqual(call("LARGE", r, 3), 4.0)
        self.assertEqual(call("SMALL", r, 1), 3.0)
        self.assertIs(call("LARGE", r, 6), NUM)
        self.assertIs(call("SMALL", r, 0), NUM)
        self.assertEqual(call("RANK", 4, r), 3.0)
        self.assertEqual(call("RANK.EQ", 3, r), 4.0)                            # ties share the rank
        self.assertEqual(call("RANK", 3, r, 1), 1.0)
        self.assertIs(call("RANK", 9, r), NA)

    def test_percentile(self):
        r = col(1, 2, 3, 4)
        self.assertEqual(call("PERCENTILE", r, 0.3), 1.9)
        self.assertEqual(call("QUARTILE", r, 1), 1.75)
        self.assertEqual(call("QUARTILE.INC", r, 4), 4.0)
        self.assertIs(call("PERCENTILE.INC", r, 1.1), NUM)
        self.assertIs(call("QUARTILE", r, 5), NUM)

    def test_two_series(self):
        y, x = col(2, 4, 6), col(1, 2, 3)
        self.assertAlmostEqual(call("CORREL", y, x), 1.0)
        self.assertAlmostEqual(call("SLOPE", y, x), 2.0)
        self.assertAlmostEqual(call("INTERCEPT", y, x), 0.0)
        self.assertIs(call("SLOPE", y, col(1, 1, 1)), DIV0)
        self.assertIs(call("CORREL", y, col(1, 2)), NA)


if __name__ == "__main__":
    unittest.main()
