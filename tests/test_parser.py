import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gridless.parser import parse, to_formula
from gridless.tokenizer import tokenize
from gridless.values import NA, DIV0, REF, FormulaSyntaxError, RangeValue


def kinds(text):
    return [(t[0], t[1]) for t in tokenize(text)[:-1]]


class TokenizerTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(kinds("=1"), [("NUM", 1.0)])
        self.assertEqual(kinds("=1.5e3"), [("NUM", 1500.0)])
        self.assertEqual(kinds("=.5"), [("NUM", 0.5)])
        self.assertEqual(kinds("=1E-2"), [("NUM", 0.01)])

    def test_text_with_doubled_quotes(self):
        self.assertEqual(kinds('="say ""hi"""'), [("STR", 'say "hi"')])
        self.assertEqual(kinds('=""'), [("STR", "")])
        self.assertRaises(FormulaSyntaxError, tokenize, '="open')

    def test_booleans_and_errors(self):
        self.assertEqual(kinds("=true"), [("BOOL", True)])
        self.assertEqual(kinds("=#N/A"), [("ERR", NA)])
        self.assertEqual(kinds("=#div/0!"), [("ERR", DIV0)])
        self.assertRaises(FormulaSyntaxError, tokenize, "=#NOPE!")

    def test_references(self):
        self.assertEqual(kinds("=A1"), [("CELL", (1, 1, False, False))])
        self.assertEqual(kinds("=$B$7"), [("CELL", (7, 2, True, True))])
        self.assertEqual(kinds("=B$7"), [("CELL", (7, 2, True, False))])
        self.assertEqual(kinds("=$B7"), [("CELL", (7, 2, False, True))])
        self.assertEqual(kinds("=XFD1048576"), [("CELL", (1048576, 16384, False, False))])
        self.assertEqual(kinds("=XFE1"), [("NAME", "XFE1")])          # beyond the grid: a name, #NAME?
        self.assertEqual(kinds("=A1048577"), [("NAME", "A1048577")])

    def test_sheets(self):
        self.assertEqual(kinds("=Sheet2!A1")[0], ("SHEET", "Sheet2"))
        self.assertEqual(kinds("='My sheet'!A1")[0], ("SHEET", "My sheet"))
        self.assertEqual(kinds("='It''s'!A1")[0], ("SHEET", "It's"))

    def test_functions_and_names(self):
        self.assertEqual(kinds("=sum(")[0], ("FUNC", "SUM"))
        self.assertEqual(kinds("=LOG10(")[0], ("FUNC", "LOG10"))
        self.assertEqual(kinds("=STDEV.S(")[0], ("FUNC", "STDEV.S"))
        self.assertEqual(kinds("=rate"), [("NAME", "rate")])

    def test_operators(self):
        self.assertEqual([v for k, v in kinds("=1<>2<=3>=4<5>6=7")][1::2], ["<>", "<=", ">=", "<", ">", "="])
        self.assertEqual([v for k, v in kinds("=1+2-3*4/5^6&7")][1::2], ["+", "-", "*", "/", "^", "&"])
        self.assertEqual(kinds("=7%")[-1], ("OP", "%"))

    def test_whole_columns_and_rows(self):
        self.assertEqual(kinds("=A:C"), [("COLS", ((1, False), (3, False)))])
        self.assertEqual(kinds("=$2:$3"), [("ROWS", ((2, True), (3, True)))])

    def test_bad_character(self):
        self.assertRaises(FormulaSyntaxError, tokenize, "=1 ? 2")


class ParserTest(unittest.TestCase):
    def test_precedence_sign_before_power(self):
        self.assertEqual(parse("=-2^2"), ("bin", "^", ("un", "-", ("num", 2.0)), ("num", 2.0)))

    def test_power_groups_left(self):
        self.assertEqual(parse("=2^3^2"), ("bin", "^", ("bin", "^", ("num", 2.0), ("num", 3.0)), ("num", 2.0)))

    def test_sign_after_operator(self):
        self.assertEqual(parse("=2^-1"), ("bin", "^", ("num", 2.0), ("un", "-", ("num", 1.0))))
        self.assertEqual(parse("=--3"), ("un", "-", ("un", "-", ("num", 3.0))))

    def test_percent(self):
        self.assertEqual(parse("=200*10%"), ("bin", "*", ("num", 200.0), ("pct", ("num", 10.0))))
        self.assertEqual(parse("=-5%"), ("pct", ("un", "-", ("num", 5.0))))

    def test_concat_between_plus_and_compare(self):
        self.assertEqual(parse("=1+2&3=4"),
                         ("bin", "=", ("bin", "&", ("bin", "+", ("num", 1.0), ("num", 2.0)), ("num", 3.0)), ("num", 4.0)))

    def test_mul_before_add(self):
        self.assertEqual(parse("=1+2*3"), ("bin", "+", ("num", 1.0), ("bin", "*", ("num", 2.0), ("num", 3.0))))
        self.assertEqual(parse("=(1+2)*3"), ("bin", "*", ("bin", "+", ("num", 1.0), ("num", 2.0)), ("num", 3.0)))

    def test_references(self):
        self.assertEqual(parse("=A1"), ("ref", None, (1, 1, False, False)))
        self.assertEqual(parse("=A1:$B$7"), ("range", None, (1, 1, False, False), (7, 2, True, True)))
        self.assertEqual(parse("='My sheet'!A1:B2"), ("range", "My sheet", (1, 1, False, False), (2, 2, False, False)))
        self.assertEqual(parse("=Sheet2!A1"), ("ref", "Sheet2", (1, 1, False, False)))
        self.assertEqual(parse("=B:B")[0], "range")

    def test_calls(self):
        self.assertEqual(parse("=PI()"), ("call", "PI", []))
        self.assertEqual(parse("=if(A1,,2)"),
                         ("call", "IF", [("ref", None, (1, 1, False, False)), ("missing",), ("num", 2.0)]))
        self.assertEqual(parse("=SUM(A1:A3, \"3\", TRUE)")[2][1:], [("str", "3"), ("bool", True)])

    def test_array_constant(self):
        self.assertEqual(parse("={1,2;3,-4}"), ("array", RangeValue([[1.0, 2.0], [3.0, -4.0]])))
        self.assertRaises(FormulaSyntaxError, parse, "={1,2;3}")

    def test_syntax_errors(self):
        for bad in ("=", "=1+", "=(1", "=1 2", "=SUM(1", "=)", "=1+*2", "=Sheet2!", "=A1:"):
            self.assertRaises(FormulaSyntaxError, parse, bad)

    def test_leading_equal_is_optional(self):
        self.assertEqual(parse("1+1"), parse("=1+1"))

    def test_written_back_unchanged(self):
        for f in ("=$A$1+B$2*$C3", "=SUM(A1:B7,\"x\"\"y\",TRUE)", "=-2^2", "=(1+2)*3", "='My sheet'!A1:B2",
                  "=IF(A1>=0,10%,#N/A)", "=1-(2-3)", "=2^(3^2)", "=A:C", "={1,2;3,4}", "=\"a\"&\"b\"=\"ab\""):
            self.assertEqual(to_formula(parse(f)), f)
            self.assertEqual(parse(to_formula(parse(f))), parse(f))


if __name__ == "__main__":
    unittest.main()
