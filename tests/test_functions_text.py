import unittest
from fnhelp import call, R, col
from gridless.values import VALUE, NA


class Slices(unittest.TestCase):
    def test_left_right_mid(self):
        self.assertEqual(call("LEFT", "hello"), "h")                 # default 1
        self.assertEqual(call("LEFT", "hello", 99), "hello")
        self.assertEqual(call("LEFT", "hello", 0), "")
        self.assertIs(call("LEFT", "hello", -1), VALUE)
        self.assertEqual(call("LEFT", 1234, 2), "12")                # numbers become text
        self.assertEqual(call("RIGHT", "hello", 2), "lo")
        self.assertEqual(call("RIGHT", "hello", 0), "")
        self.assertEqual(call("RIGHT", "hello", 99), "hello")
        self.assertEqual(call("MID", "hello", 2, 3), "ell")
        self.assertEqual(call("MID", "hello", 9, 3), "")             # past the end
        self.assertIs(call("MID", "hello", 0, 3), VALUE)
        self.assertIs(call("MID", "hello", 1, -1), VALUE)
        self.assertEqual(call("LEN", True), 4.0)
        self.assertEqual(call("LEN", None), 0.0)

    def test_find_search(self):
        self.assertEqual(call("FIND", "l", "hello"), 3.0)
        self.assertEqual(call("FIND", "l", "hello", 4), 4.0)
        self.assertIs(call("FIND", "L", "hello"), VALUE)             # FIND minds the case
        self.assertEqual(call("FIND", "", "hello"), 1.0)
        self.assertIs(call("FIND", "h", "hello", 0), VALUE)
        self.assertEqual(call("SEARCH", "L", "hello"), 3.0)          # SEARCH does not
        self.assertEqual(call("SEARCH", "e?l", "hello"), 2.0)
        self.assertEqual(call("SEARCH", "~?", "why?"), 4.0)
        self.assertIs(call("SEARCH", "z", "hello"), VALUE)

    def test_substitute_replace(self):
        self.assertEqual(call("SUBSTITUTE", "a-b-c", "-", "+"), "a+b+c")
        self.assertEqual(call("SUBSTITUTE", "a-b-c", "-", "+", 2), "a-b+c")
        self.assertEqual(call("SUBSTITUTE", "a-b-c", "-", "+", 5), "a-b-c")
        self.assertIs(call("SUBSTITUTE", "a-b-c", "-", "+", 0), VALUE)
        self.assertEqual(call("SUBSTITUTE", "aAa", "a", "x"), "xAx")  # case matters
        self.assertEqual(call("REPLACE", "abcdef", 2, 3, "X"), "aXef")
        self.assertEqual(call("REPLACE", "abc", 9, 1, "X"), "abcX")


class Shape(unittest.TestCase):
    def test_case_trim(self):
        self.assertEqual(call("TRIM", "  a   b  "), "a b")
        self.assertEqual(call("TRIM", "a\tb"), "a\tb")              # only the space character
        self.assertEqual(call("UPPER", "abC1"), "ABC1")
        self.assertEqual(call("LOWER", "ABc"), "abc")
        self.assertEqual(call("PROPER", "hello wORLD 2nd o'neil"), "Hello World 2Nd O'Neil")
        self.assertEqual(call("CLEAN", "a\x07b"), "ab")

    def test_join(self):
        self.assertEqual(call("CONCAT", "a", 1, True, col("x", None, 2.5)), "a1TRUEx2.5")
        self.assertEqual(call("CONCATENATE", "a", 0.5), "a0.5")
        self.assertEqual(call("TEXTJOIN", ", ", True, col("a", None, "", "b")), "a, b")
        self.assertEqual(call("TEXTJOIN", "-", False, col("a", None, "b")), "a--b")
        self.assertIs(call("CONCAT", col("a", NA)), NA)
        self.assertEqual(call("REPT", "ab", 3), "ababab")
        self.assertEqual(call("REPT", "ab", 0), "")
        self.assertIs(call("REPT", "ab", -1), VALUE)
        self.assertIs(call("EXACT", "a", "A"), False)
        self.assertIs(call("EXACT", "a", "a"), True)

    def test_codes(self):
        self.assertEqual(call("CHAR", 65), "A")
        self.assertIs(call("CHAR", 0), VALUE)
        self.assertEqual(call("CODE", "Abc"), 65.0)
        self.assertIs(call("CODE", ""), VALUE)
        self.assertEqual(call("UNICHAR", 8364), "€")
        self.assertEqual(call("UNICODE", "€"), 8364.0)
        self.assertEqual(call("T", "x"), "x")
        self.assertEqual(call("T", 5), "")


class Numbers(unittest.TestCase):
    def test_value(self):
        self.assertEqual(call("VALUE", " 12.5 "), 12.5)
        self.assertEqual(call("VALUE", "1,234.5"), 1234.5)
        self.assertEqual(call("VALUE", "50%"), 0.5)
        self.assertEqual(call("VALUE", "$1,000"), 1000.0)
        self.assertEqual(call("VALUE", "(5)"), -5.0)
        self.assertEqual(call("VALUE", "1e3"), 1000.0)
        self.assertIs(call("VALUE", "abc"), VALUE)
        self.assertIs(call("VALUE", ""), VALUE)
        self.assertIs(call("VALUE", "1,23"), VALUE)                  # commas must group by three
        self.assertIs(call("VALUE", "nan"), VALUE)
        self.assertIs(call("VALUE", True), VALUE)
        self.assertEqual(call("VALUE", 7), 7.0)

    def test_text_fixed(self):
        self.assertEqual(call("TEXT", 1234.567, "#,##0.00"), "1,234.57")
        self.assertEqual(call("TEXT", 0.125, "0.0%"), "12.5%")
        self.assertEqual(call("TEXT", 2.5, "0"), "3")
        self.assertEqual(call("TEXT", -0.001, "0.00"), "0.00")
        self.assertEqual(call("TEXT", "abc", "0.00"), "abc")
        self.assertEqual(call("FIXED", 1234.567), "1,234.57")
        self.assertEqual(call("FIXED", 1234.567, 1, True), "1234.6")
        self.assertEqual(call("FIXED", 1234.567, -2), "1,200")


if __name__ == "__main__":
    unittest.main()
