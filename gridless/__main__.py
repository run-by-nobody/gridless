"""Gridless on the command line: compute a formula, or read a cell of a file.

    python -m gridless '=SUM(1,2)'                 -> 3
    python -m gridless '=A1*B1' --set A1=3 --set B1=4   -> 12
    python -m gridless book.xlsx Sheet1!B7         -> the value of that cell
    python -m gridless book.xlsx '=SUM(Sheet1!A1:A9)'   -> a formula over the file
    python -m gridless --functions                 -> how many functions are implemented

A --set value is read the way a spreadsheet reads what you type into a cell:
a number is a number (--set A1=3), TRUE/FALSE a boolean, =... a formula, an
empty value clears the cell, anything else is text.

Exit code: 0 the result is a value, 1 the result is an error value (#VALUE!,
#DIV/0! ...), 2 nothing could be computed (a bad formula, a missing file, a
circular reference). Pure Python 3, standard library only.
"""
import argparse
import sys

from gridless import (CircularReference, ErrorValue, FormulaSyntaxError,
                      Workbook, display)
from gridless.functions import REGISTRY


def _looks_like_number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None            # nan/inf is not a number a cell would hold
    return value


def _apply_set(wb, assignments):
    """Put each --set NAME=VALUE into the workbook, reading VALUE as a cell input."""
    for raw in assignments:
        if "=" not in raw:
            raise ValueError("--set wants NAME=VALUE, got %r" % (raw,))
        address, _, value = raw.partition("=")
        address = address.strip()
        if not address:
            raise ValueError("--set wants a cell name before '=', got %r" % (raw,))
        if value.startswith("=") and len(value) > 1:
            wb.set(address, value)                     # a formula
        elif value == "":
            wb.clear(address)                          # an empty value clears
        elif value.upper() in ("TRUE", "FALSE"):
            wb.set_value(address, value.upper() == "TRUE")
        else:
            number = _looks_like_number(value)
            wb.set_value(address, number if number is not None else value)


def _emit(result):
    """Print the result and return the exit code the result deserves."""
    print(display(result))
    return 1 if isinstance(result, ErrorValue) else 0


def _compute(args):
    wb = Workbook()
    from gridless import xlsx                           # local: only a file needs it
    import os

    first = args.expr[0] if args.expr else None
    is_file = first is not None and (first.lower().endswith(".xlsx") or os.path.exists(first))

    if is_file:
        wb = xlsx.load(first)
        _apply_set(wb, args.set)
        if len(args.expr) < 2:
            raise ValueError("give a cell to read or a formula, e.g. %s Sheet1!B7" % first)
        target = args.expr[1]
        if target.startswith("=") and len(target) > 1:
            return _emit(wb.evaluate(target))
        return _emit(wb.get(target))                   # 'Sheet1!B7' or 'B7'

    if not args.expr:
        raise ValueError("give a formula (e.g. '=SUM(1,2)') or a file and a cell")
    _apply_set(wb, args.set)
    return _emit(wb.evaluate(args.expr[0]))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m gridless",
        description="Compute an Excel formula without a spreadsheet.",
        epilog="Exit 0: a value. Exit 1: an error value. Exit 2: nothing could be computed.")
    parser.add_argument("expr", nargs="*",
                        help="a formula ('=SUM(1,2)'), or a file and a cell (book.xlsx Sheet1!B7)")
    parser.add_argument("--set", action="append", default=[], metavar="A1=3",
                        help="set a cell before computing; repeatable")
    parser.add_argument("--functions", action="store_true",
                        help="print how many functions are implemented, then stop")
    args = parser.parse_args(argv)

    if args.functions:
        print(len(REGISTRY))
        return 0

    try:
        return _compute(args)
    except FormulaSyntaxError as e:
        sys.stderr.write("gridless: that formula does not parse: %s\n" % e)
    except CircularReference as e:
        sys.stderr.write("gridless: circular reference: %s\n" % e)
    except (FileNotFoundError, KeyError, ValueError) as e:
        sys.stderr.write("gridless: %s\n" % e)
    except Exception as e:                              # a file that is not a real .xlsx, etc.
        sys.stderr.write("gridless: %s\n" % e)
    return 2


if __name__ == "__main__":
    sys.exit(main())
