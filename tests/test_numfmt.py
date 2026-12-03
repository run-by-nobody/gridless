"""gridless/numfmt.py on its own: the format-code interpreter behind TEXT and DOLLAR."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gridless.numfmt import format_value as f


class Numbers(unittest.TestCase):
    def test_placeholders(self):
        self.assertEqual(f(5.0, "000"), "005")
        self.assertEqual(f(0.5, "#.##"), ".5")
        self.assertEqual(f(12.3, "???.???"), " 12.3  ")
        self.assertEqual(f(1234567.0, "#,##0"), "1,234,567")
        self.assertEqual(f(1234567.0, "0.0,,"), "1.2")

    def test_sections_and_sign(self):
        self.assertEqual(f(-5.0, "0"), "-5")
        self.assertEqual(f(-5.0, "0;(0)"), "(5)")
        self.assertEqual(f(0.0, "0;(0);-"), "-")
        self.assertEqual(f(-0.001, "0.00"), "0.00")      # rounded to zero: no sign

    def test_scientific_and_fractions(self):
        self.assertEqual(f(12200000.0, "0.00E+00"), "1.22E+07")
        self.assertEqual(f(12345.0, "##0.0E+0"), "12.3E+3")
        self.assertEqual(f(4.34, "# ?/?"), "4 1/3")
        self.assertEqual(f(2.75, "?/4"), "11/4")

    def test_dates(self):
        self.assertEqual(f(45292.0, "yyyy-mm-dd"), "2024-01-01")
        self.assertEqual(f(60.0, "d mmm yyyy"), "29 Feb 1900")
        self.assertEqual(f(0.75, "h:mm AM/PM"), "6:00 PM")
        self.assertEqual(f(1.5, "[h]:mm"), "36:00")
        self.assertIsNone(f(-1.0, "yyyy"))

    def test_text_and_bad_codes(self):
        self.assertEqual(f("abc", '0;0;0;"<"@">"'), "<abc>")
        self.assertEqual(f("abc", "0.00"), "abc")
        self.assertIsNone(f(1.0, '"open'))
        self.assertIsNone(f(1.0, "0;0;0;0;0"))
        self.assertIsNone(f(1.0, "[Nope]0"))


if __name__ == "__main__":
    unittest.main()
