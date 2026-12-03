import unittest
from fnhelp import call, R, col
from gridless.values import BLANK, VALUE, NA, REF

T = R(["apple", 1, "red"], ["banana", 2, "yellow"], ["cherry", 3, "dark"])
N = R([10, "a"], [20, "b"], [30, "c"])


def boom():
    raise AssertionError("must not be evaluated")


class Lookup(unittest.TestCase):
    def test_vlookup(self):
        self.assertEqual(call("VLOOKUP", "BANANA", T, 3, False), "yellow")   # without case
        self.assertIs(call("VLOOKUP", "kiwi", T, 2, False), NA)
        self.assertEqual(call("VLOOKUP", "b*", T, 2, False), 2.0)            # wildcard when exact
        self.assertIs(call("VLOOKUP", "apple", T, 4, False), REF)
        self.assertIs(call("VLOOKUP", "apple", T, 0, False), VALUE)
        self.assertEqual(call("VLOOKUP", 25, N, 2), "b")                     # approximate by default
        self.assertEqual(call("VLOOKUP", 99, N, 2, True), "c")
        self.assertIs(call("VLOOKUP", 5, N, 2), NA)                          # below the first
        self.assertIs(call("VLOOKUP", "20", N, 2, False), NA)                # "20" is not 20

    def test_hlookup(self):
        h = R(["a", "b", "c"], [1, 2, 3])
        self.assertEqual(call("HLOOKUP", "b", h, 2, False), 2.0)
        self.assertIs(call("HLOOKUP", "b", h, 3, False), REF)
        self.assertIs(call("HLOOKUP", "z", h, 2, False), NA)

    def test_match(self):
        c = col(10, 20, 30)
        self.assertEqual(call("MATCH", 20, c, 0), 2.0)
        self.assertEqual(call("MATCH", 25, c), 2.0)                          # default 1: last <= key
        self.assertEqual(call("MATCH", 25, c, 1), 2.0)
        self.assertIs(call("MATCH", 5, c, 1), NA)
        self.assertEqual(call("MATCH", 25, col(30, 20, 10), -1), 1.0)        # descending: last >= key
        self.assertIs(call("MATCH", 25, c, 0), NA)
        self.assertEqual(call("MATCH", "B?", R(["a1", "b2", "b3"]), 0), 2.0)
        self.assertIs(call("MATCH", 1, R([1, 2], [3, 4]), 0), NA)            # not a vector
        self.assertEqual(call("XMATCH", 25, c, -1), 2.0)
        self.assertEqual(call("XMATCH", 25, c, 1), 3.0)
        self.assertIs(call("XMATCH", 25, c), NA)

    def test_index(self):
        self.assertEqual(call("INDEX", T, 2, 3), "yellow")
        self.assertIs(call("INDEX", T, 4, 1), REF)
        self.assertIs(call("INDEX", T, 1, 4), REF)
        self.assertEqual(call("INDEX", col(5, 6, 7), 2), 6.0)
        self.assertEqual(call("INDEX", R([5, 6, 7]), 2), 6.0)                # one row: the number is a column
        self.assertEqual(call("INDEX", R([5, 6, 7]), 0, 3), 7.0)
        self.assertIs(call("INDEX", T, -1, 1), VALUE)
        self.assertEqual(call("INDEX", T, call("MATCH", "cherry", col("apple", "banana", "cherry"), 0), 2), 3.0)

    def test_xlookup(self):
        k, v = col("a", "b", "c"), col(1, 2, 3)
        self.assertEqual(call("XLOOKUP", "B", k, v), 2.0)
        self.assertIs(call("XLOOKUP", "z", k, v), NA)
        self.assertEqual(call("XLOOKUP", "z", k, v, "none"), "none")
        self.assertIs(call("XLOOKUP", "a", k, col(1, 2)), VALUE)             # sizes differ
        self.assertEqual(call("XLOOKUP", 25, col(10, 30, 20), k, None, -1), "c")   # next smaller, unsorted
        self.assertEqual(call("XLOOKUP", 25, col(10, 30, 20), k, None, 1), "b")
        self.assertEqual(call("XLOOKUP", "?", k, v, None, 2), 1.0)
        from gridless.functions import REGISTRY
        f = REGISTRY["XLOOKUP"].fn
        self.assertEqual(f(lambda: "a", lambda: k, lambda: v, boom), 1.0)    # if_not_found stays unevaluated

    def test_choose_lookup(self):
        self.assertEqual(call("CHOOSE", 2, "a", "b", "c"), "b")
        self.assertEqual(call("CHOOSE", 2.9, "a", "b", "c"), "b")            # truncated
        self.assertIs(call("CHOOSE", 4, "a", "b", "c"), VALUE)
        self.assertIs(call("CHOOSE", 0, "a"), VALUE)
        from gridless.functions import REGISTRY
        self.assertEqual(REGISTRY["CHOOSE"].fn(lambda: 1.0, lambda: "a", boom), "a")
        self.assertEqual(call("LOOKUP", 25, col(10, 20, 30), col("a", "b", "c")), "b")
        self.assertIs(call("LOOKUP", 5, col(10, 20, 30), col("a", "b", "c")), NA)
        self.assertEqual(call("LOOKUP", 20, N), "b")
        self.assertEqual(call("ROWS", T), 3.0)
        self.assertEqual(call("COLUMNS", T), 3.0)


if __name__ == "__main__":
    unittest.main()
