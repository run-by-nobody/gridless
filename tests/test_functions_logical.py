import unittest
from fnhelp import call, R, col
from gridless.values import VALUE, NA, DIV0, NUM


def boom():
    raise AssertionError("this branch must not be evaluated")


class Logical(unittest.TestCase):
    def test_if_is_lazy(self):
        from gridless.functions import REGISTRY
        f = REGISTRY["IF"].fn
        self.assertEqual(f(lambda: True, lambda: 1.0, boom), 1.0)
        self.assertEqual(f(lambda: False, boom, lambda: 2.0), 2.0)

    def test_if(self):
        self.assertEqual(call("IF", True, "a", "b"), "a")
        self.assertIs(call("IF", False, "a"), False)          # no third argument: FALSE
        self.assertEqual(call("IF", 0, "a", "b"), "b")
        self.assertEqual(call("IF", "true", "a", "b"), "a")
        self.assertIs(call("IF", "abc", 1, 2), VALUE)
        self.assertIs(call("IF", DIV0, 1, 2), DIV0)
        self.assertEqual(call("IF", None, 1, 2), 2.0)         # blank is FALSE
        self.assertIs(call("IF", True, NA, 2), NA)

    def test_ifs_switch(self):
        self.assertEqual(call("IFS", False, 1, True, 2), 2.0)
        self.assertIs(call("IFS", False, 1), NA)
        self.assertEqual(call("SWITCH", 2, 1, "a", 2, "b", "z"), "b")
        self.assertEqual(call("SWITCH", 9, 1, "a", 2, "b", "z"), "z")
        self.assertIs(call("SWITCH", 9, 1, "a"), NA)
        self.assertEqual(call("SWITCH", "X", "x", 1), 1.0)   # text without case
        self.assertIs(call("SWITCH", "1", 1, "a"), NA)        # "1" is not 1

    def test_iferror_ifna(self):
        self.assertEqual(call("IFERROR", DIV0, "none"), "none")
        self.assertEqual(call("IFERROR", 5, "none"), 5.0)
        self.assertEqual(call("IFNA", NA, 0), 0.0)
        self.assertIs(call("IFNA", DIV0, 0), DIV0)

    def test_and_or(self):
        self.assertIs(call("AND", True, 1, "TRUE"), True)
        self.assertIs(call("AND", True, 0), False)
        self.assertIs(call("AND", "abc"), VALUE)
        self.assertIs(call("AND", col("abc", True)), True)    # text in a range is skipped
        self.assertIs(call("AND", col("abc", None)), VALUE)   # no logical value at all
        self.assertIs(call("OR", False, col(0, 2)), True)
        self.assertIs(call("OR", col(True, DIV0)), DIV0)
        self.assertIs(call("XOR", True, True, True), True)
        self.assertIs(call("XOR", True, True), False)
        self.assertIs(call("NOT", 0), True)
        self.assertIs(call("NOT", "x"), VALUE)
        self.assertIs(call("TRUE"), True)
        self.assertIs(call("FALSE", 1), VALUE)                # wrong count


class Information(unittest.TestCase):
    def test_is(self):
        self.assertIs(call("ISNUMBER", 1), True)
        self.assertIs(call("ISNUMBER", "1"), False)
        self.assertIs(call("ISNUMBER", True), False)
        self.assertIs(call("ISTEXT", ""), True)
        self.assertIs(call("ISTEXT", None), False)
        self.assertIs(call("ISNONTEXT", None), True)
        self.assertIs(call("ISBLANK", None), True)
        self.assertIs(call("ISBLANK", ""), False)             # empty text is not blank
        self.assertIs(call("ISLOGICAL", False), True)
        self.assertIs(call("ISERROR", NA), True)
        self.assertIs(call("ISERR", NA), False)
        self.assertIs(call("ISERR", DIV0), True)
        self.assertIs(call("ISNA", NA), True)
        self.assertIs(call("ISNA", DIV0), False)

    def test_parity(self):
        self.assertIs(call("ISEVEN", 2.9), True)              # truncated first
        self.assertIs(call("ISODD", -3), True)
        self.assertIs(call("ISEVEN", "x"), VALUE)
        self.assertIs(call("ISODD", NA), NA)

    def test_n_type(self):
        self.assertIs(call("NA"), NA)
        self.assertEqual(call("N", True), 1.0)
        self.assertEqual(call("N", "7"), 0.0)                 # text is 0, even "7"
        self.assertIs(call("N", NUM), NUM)
        self.assertEqual(call("TYPE", 1), 1.0)
        self.assertEqual(call("TYPE", "a"), 2.0)
        self.assertEqual(call("TYPE", True), 4.0)
        self.assertEqual(call("TYPE", NA), 16.0)
        self.assertEqual(call("TYPE", R([1, 2])), 64.0)
        self.assertEqual(call("ERROR.TYPE", DIV0), 2.0)
        self.assertEqual(call("ERROR.TYPE", NA), 7.0)
        self.assertIs(call("ERROR.TYPE", 1), NA)


if __name__ == "__main__":
    unittest.main()
