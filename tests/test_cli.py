"""The command-line tool: python -m gridless (gridless/__main__.py).

Calls main(argv) directly and captures what it prints and the exit code it
returns, so the contract (0 a value, 1 an error value, 2 nothing computed) is
pinned.  Standard library only."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)

from gridless.__main__ import main


def run(*argv):
    """main(argv) -> (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue().strip(), err.getvalue().strip()


class Formula(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(run("=SUM(1,2)"), (0, "3", ""))

    def test_no_leading_equals(self):
        self.assertEqual(run("SUM(1,2)"), (0, "3", ""))

    def test_set_numbers(self):
        self.assertEqual(run("=A1*B1", "--set", "A1=3", "--set", "B1=4"), (0, "12", ""))

    def test_set_text_and_boolean(self):
        code, out, _ = run('=IF(B1,A1,"no")', "--set", "A1=hello", "--set", "B1=TRUE")
        self.assertEqual((code, out), (0, "hello"))

    def test_set_clears_cell(self):
        # B1 empty -> SUM ignores it; A1=3 stays a number
        self.assertEqual(run("=SUM(A1,B1)", "--set", "A1=3", "--set", "B1="), (0, "3", ""))

    def test_set_number_not_text(self):
        # if A1 were text "3", SUM would be 0; it must be the number 3
        self.assertEqual(run("=SUM(A1)", "--set", "A1=3"), (0, "3", ""))


class ExitCodes(unittest.TestCase):
    def test_error_value_is_exit_1(self):
        code, out, _ = run("=1/0")
        self.assertEqual((code, out), (1, "#DIV/0!"))

    def test_bad_formula_is_exit_2(self):
        code, _, err = run("=SUM(1,")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("gridless:"))

    def test_no_arguments_is_exit_2(self):
        code, _, err = run()
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("gridless:"))

    def test_missing_file_is_exit_2(self):
        code, _, err = run("no_such_book.xlsx", "A1")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("gridless:"))

    def test_bad_set_is_exit_2(self):
        code, _, err = run("=A1", "--set", "A1")        # no '=' in the pair
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("gridless:"))


class Functions(unittest.TestCase):
    def test_count_matches_registry(self):
        from gridless.functions import REGISTRY
        code, out, _ = run("--functions")
        self.assertEqual((code, out), (0, str(len(REGISTRY))))


class FileMode(unittest.TestCase):
    def test_read_a_cell_of_a_real_file(self):
        # write one exam file, then read a formula cell back through the CLI and
        # compare it to what the engine computes for the same cell.
        import corpus_exam as ce
        import gridless
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                ce.cmd_write(d, families=["arrays"])
            files = sorted(f for f in os.listdir(d) if f.endswith(".xlsx"))
            if not files:
                self.skipTest("exam writer produced no .xlsx file")
            path = os.path.join(d, files[0])
            book = gridless.xlsx.read(path)
            cell = "'%s'!ZZ999" % book.sheets[0]         # the formula cell of the first case
            want = gridless.display(book.workbook.get(cell))
            self.assertEqual(run(path, cell), (0, want, ""))


if __name__ == "__main__":
    unittest.main()
