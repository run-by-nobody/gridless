"""tools/corpus_exam.py: the corpus written as .xlsx files, and graded back.

These tests prove the tool, never the engine: the only answers a test can put
in a file are ours."""
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)

import corpus_exam as ce  # noqa: E402
from gridless import xlsx  # noqa: E402


class FormulaTextTest(unittest.TestCase):
    def test_new_functions_get_their_prefix(self):
        self.assertEqual(ce.file_formula('=CONCAT(A1,"x")'), '_xlfn.CONCAT(A1,"x")')
        self.assertEqual(ce.file_formula("=NORM.DIST(1,0,1,TRUE)"), "_xlfn.NORM.DIST(1,0,1,TRUE)")
        self.assertEqual(ce.file_formula("=SUM(FILTER(A1:A3,A1:A3>1))"),
                         "SUM(_xlfn._xlws.FILTER(A1:A3,A1:A3>1))")

    def test_old_functions_and_strings_untouched(self):
        self.assertEqual(ce.file_formula("=SUMIFS(A1:A3,B1:B3,1)+EDATE(1,1)"), "SUMIFS(A1:A3,B1:B3,1)+EDATE(1,1)")
        self.assertEqual(ce.file_formula('="IFS(1)"&XOR(TRUE)'), '"IFS(1)"&_xlfn.XOR(TRUE)')

    def test_reader_takes_the_prefix_off_again(self):
        f = ce.file_formula("=IFS(TRUE,1)+T.DIST(1,2,TRUE)")
        self.assertEqual(xlsx._clean_formula(f), "IFS(TRUE,1)+T.DIST(1,2,TRUE)")


class SheetRefTest(unittest.TestCase):
    def test_known_sheets_rewritten_quoted_and_case_insensitive(self):
        m = {"sheet1": "case-1", "sheet2": "~1_2", "my sheet": "~1_1"}
        self.assertEqual(ce.rewrite_sheet_refs("=Sheet1!A1+sheet2!A2", m),
                         "='case-1'!A1+'~1_2'!A2")
        self.assertEqual(ce.rewrite_sheet_refs("=SUM('My sheet'!A1:B2)", m),
                         "=SUM('~1_1'!A1:B2)")

    def test_unknown_sheet_and_string_literal_untouched(self):
        m = {"sheet1": "case-1"}
        self.assertEqual(ce.rewrite_sheet_refs("=NoSuchSheet!A1", m), "=NoSuchSheet!A1")
        self.assertEqual(ce.rewrite_sheet_refs('=Sheet1!A1&"Sheet2!x"', m),
                         '=\'case-1\'!A1&"Sheet2!x"')


class CrossSheetTest(unittest.TestCase):
    def _names(self, sheets):
        return [n for n, _ in sheets]

    def _xml(self, sheets, name):
        return dict(sheets)[name]

    def test_each_foreign_sheet_gets_a_private_copy(self):
        case = {"id": "x-1", "family": "f", "source": "s",
                "formula": "=A1+Sheet2!A1+'My sheet'!A1",
                "cells": {"A1": 1, "Sheet2!A1": 10, "My sheet!A1": 100}, "expect": 111}
        sheets = ce.case_sheets(case, None, 7)
        self.assertEqual(self._names(sheets), ["x-1", "~7_1", "~7_2"])   # result first
        result = self._xml(sheets, "x-1")
        self.assertIn("'~7_2'!A1", result)        # sheet2 (sorted after 'my sheet')
        self.assertIn("'~7_1'!A1", result)        # 'my sheet'
        self.assertNotIn("Sheet2!", result)
        self.assertIn(">100<", self._xml(sheets, "~7_1"))   # 'my sheet' A1
        self.assertIn(">10<", self._xml(sheets, "~7_2"))    # Sheet2 A1

    def test_formula_inside_a_foreign_cell_is_rewritten(self):
        case = {"id": "x-2", "family": "f", "source": "s",
                "formula": "=Sheet2!B1", "cells": {"A1": 1, "Sheet2!B1": "=Sheet1!A1+1"},
                "expect": 2}
        sheets = ce.case_sheets(case, None, 3)
        self.assertIn("'x-2'!A1+1", self._xml(sheets, "~3_1"))   # Sheet1 -> the result sheet

    def test_a_text_cell_that_names_a_sheet_is_remapped(self):
        case = {"id": "x-3", "family": "f", "source": "s",
                "formula": "=C1",
                "cells": {"A1": "Sheet1", "B1": 1, "Sheet2!B1": 2,
                          "C1": '=INDIRECT(A1&"!B1")'}, "expect": 1}
        result = dict(ce.case_sheets(case, None, 9))["x-3"]
        self.assertIn(">x-3<", result)             # the text "Sheet1" became the file's name
        self.assertNotIn(">Sheet1<", result)


class RoundTripTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_quiet(self, fn, *a, **k):
        with redirect_stdout(io.StringIO()) as out:
            r = fn(*a, **k)
        return r, out.getvalue()

    def test_written_file_stores_no_answer_and_asks_for_calculation(self):
        self.run_quiet(ce.cmd_write, self.dir, families=["logical"])
        path = os.path.join(self.dir, "exam_01.xlsx")
        with zipfile.ZipFile(path) as z:
            self.assertIn('fullCalcOnLoad="1"', z.read("xl/workbook.xml").decode())
            sheet = z.read("xl/worksheets/sheet1.xml").decode()
        self.assertIn('<f t="array" ref="ZZ999">', sheet)
        self.assertNotIn("<v>", sheet.split('r="ZZ999"')[1])
        (corpus_ok, engine_ok, total), out = self.run_quiet(ce.cmd_grade, [self.dir])
        self.assertEqual(total, 0)
        self.assertIn("no stored answer", out)

    def test_echo_files_come_back_with_every_answer(self):
        (kept, _, _), _ = self.run_quiet(ce.cmd_write, self.dir, per_file=40, echo=True, families=["logical", "text"])
        self.assertGreater(len([f for f in os.listdir(self.dir) if f.endswith(".xlsx")]), 1)
        (corpus_ok, engine_ok, total), out = self.run_quiet(ce.cmd_grade, [self.dir])
        self.assertEqual(total, kept)
        self.assertEqual(engine_ok, total)
        self.assertIn("ECHO FILES", out)

    def test_an_unzipped_file_grades_like_the_zip(self):
        self.run_quiet(ce.cmd_write, self.dir, echo=True, families=["logical"])
        folder = os.path.join(self.dir, "unzipped")
        with zipfile.ZipFile(os.path.join(self.dir, "exam_01.xlsx")) as z:
            z.extractall(folder)
        a, _ = self.run_quiet(ce.cmd_grade, [os.path.join(self.dir, "exam_01.xlsx")])
        b, _ = self.run_quiet(ce.cmd_grade, [folder])
        self.assertEqual(a, b)

    def test_an_answer_unknown_to_us_never_matches(self):
        # a spreadsheet may store #CALC! or #SPILL!: never equal to #VALUE!
        case = {"id": "t-1", "formula": "=1/0", "expect": {"error": "#VALUE!"}, "source": "x", "family": "t"}
        path = os.path.join(self.dir, "one.xlsx")
        ce.write_file(path, [case])
        with zipfile.ZipFile(path) as z:
            parts = {n: z.read(n) for n in z.namelist()}
        sheet = parts["xl/worksheets/sheet1.xml"].decode()
        parts["xl/worksheets/sheet1.xml"] = sheet.replace('<c r="ZZ999">', '<c r="ZZ999" t="e">').replace(
            "</f></c>", "</f><v>#CALC!</v></c>").encode()
        with zipfile.ZipFile(path, "w") as z:
            for n, data in parts.items():
                z.writestr(n, data)
        res = ce._raw_results(path)
        self.assertEqual(res["t-1"], ("#CALC!", "#CALC!"))


if __name__ == "__main__":
    unittest.main()
