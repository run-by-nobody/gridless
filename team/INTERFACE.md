# Gridless: who owns what, and the three contracts

Written by Mara on day one. If a contract here is wrong, say so in the chat, we change
the decision, then this file. Do not work around it silently.

## Owners

| Path | Owner | What it is |
|---|---|---|
| `gridless/values.py` | Nils | value types, coercion helpers (contract 1) |
| `gridless/tokenizer.py`, `parser.py`, `evaluator.py`, `workbook.py`, `refs.py`, `__init__.py` | Nils | formula text -> tree -> value; sheets; recalculation |
| `gridless/functions/__init__.py` | Nils writes it first (it is 30 lines), then Oto owns it | the registry (contract 2) |
| `gridless/functions/{math,text,logical,lookup,datetime,statistics,financial,information}.py` | Oto | one module per family |
| `corpus/*.jsonl` | Priya | the formula cases (contract 3) |
| `tests/run_corpus.py` | Priya | the runner; its last line is the public counter |
| `tests/test_*.py` | whoever wrote the code under test | unittest, must stay green |
| `docs/DESIGN.md`, `docs/FUNCTIONS.md`, `tools/list_functions.py`, `site/`, `team/` | Mara | foundations, the function list, the page |

Change someone else's file with a proposal (`rbn.py propose`) or after a word in the chat.

## Contract 1: values (`gridless/values.py`)

A value is exactly one of:

| Spreadsheet | Python | Notes |
|---|---|---|
| number | `float` | always float, never int. `3` is `3.0` |
| text | `str` | |
| boolean | `bool` | test `isinstance(v, bool)` BEFORE `float`/`int` |
| blank | `BLANK` | singleton, falsy, `repr` = `BLANK`. Never `None` |
| error | `ErrorValue` | singletons `NULL, DIV0, VALUE, REF, NAME, NUM, NA`; `.code` is `"#DIV/0!"` etc; `ErrorValue.of("#N/A")` returns the singleton |
| range | `RangeValue` | `.rows` (list of lists of scalars), `.nrows`, `.ncols`, `.flat()` (row by row), `.cell(r, c)` 0-based |

Helpers every function uses instead of writing its own (they RETURN an ErrorValue, they do not raise):

```python
to_number(v)   # 3.0 | "3"->3.0 | "abc"->VALUE | True->1.0 | BLANK->0.0 | error->itself
to_text(v)     # 1.0->"1" | 0.1+0.2->"0.3" (15 significant digits) | True->"TRUE" | BLANK->""
to_bool(v)     # 0.0->False | other number->True | "TRUE"/"false"->bool | other text->VALUE | BLANK->False
compare(a, b)  # -1, 0, 1 with the spreadsheet order: number < text < boolean, text without case
is_error(v)
```

## Contract 2: registering a function (`gridless/functions/__init__.py`)

```python
from gridless.functions import register
from gridless.values import to_number, RangeValue, NUM

@register("SQRT", family="math", min_args=1, max_args=1)
def sqrt_(x):
    x = to_number(x)
    if is_error(x): return x
    return NUM if x < 0 else math.sqrt(x)
```

- `register(name, family, min_args=0, max_args=None, lazy=False, errors=False, volatile=False, refs=False)`.
  `family` is one of: `math text logical lookup datetime statistics financial information engineering database`.
  Aliases: `@register("STDEV.S", "STDEV", family=...)` registers both names; both count.
- `REGISTRY` is a dict `NAME -> FunctionSpec(name, family, fn, min_args, max_args, lazy, errors, volatile)`.
  Importing `gridless.functions` imports every family module. `tools/list_functions.py` reads `REGISTRY`: that is the counter.
- Arguments arrive EVALUATED and NOT flattened: a scalar is a scalar, `A1:B3` is a `RangeValue`.
  A single reference `A1` arrives as the scalar in A1 (a blank cell arrives as `BLANK`), EXCEPT for functions
  registered with `refs=True`: they receive it as a 1x1 `RangeValue`, because `SUM(A1)` with A1 = "3" (text) is 0
  while `SUM("3")` is 3. (Changed on day one: Oto was right, the first version of this contract was wrong.)
- Whole columns and rows (`A:A`, `1:3`) arrive trimmed to the used part of the sheet: `.rows` holds only that,
  `.nrows`/`.ncols` keep the declared size, `.cell()` outside the used part is `BLANK`.
- Operators on ranges, element by element (`SUMPRODUCT((A1:A3>1)*B1:B3)`), are array formulas: not in 0.1.
  A missing argument (`=IF(A1,,2)`) arrives as `BLANK`.
- The evaluator checks the argument count (wrong count: `#VALUE!`), and if any SCALAR argument is an error
  it returns that error (the leftmost) without calling you. Errors inside a `RangeValue` are yours to handle
  (SUM returns the first one; COUNT skips them).
- `errors=True`: you receive error scalars too (IFERROR, ISERROR, ISNA, IFNA, ERROR.TYPE, TYPE).
- `lazy=True`: you receive zero-argument callables; call only the ones you need (IF, IFS, IFERROR, IFNA, CHOOSE, SWITCH).
  A lazy function is also `errors=True` by nature.
- Return one scalar value (a Python `int` is tolerated: the evaluator converts it to float).
  Never raise for a spreadsheet error: return it. A Python exception escaping a function is a bug; the
  evaluator turns it into `#VALUE!` and the corpus will show it.
- Function names ignore case; an unknown name is `#NAME?`.
- Functions that need the workbook (INDIRECT, OFFSET, ROW() with no argument) are day two: Nils will add a context
  argument, opt-in, when we get there.

## Contract 3: the corpus (`corpus/*.jsonl`)

One file per family (`corpus/math.jsonl`, `corpus/operators.jsonl`, ...). UTF-8, one JSON object per line, no blank lines:

```json
{"id": "math-sum-003", "formula": "=SUM(A1:A3, \"3\", TRUE)", "cells": {"A1": 1, "A2": "x", "A3": true}, "expect": 5, "source": "SUM doc: text in a range is ignored, typed text is converted", "family": "math"}
```

- `id` unique in the whole corpus. `formula` begins with `=`. `source` is required: the documentation page of the
  function (name it) or `DESIGN §n`. No source, no case.
- `cells` (optional): keys are A1 addresses on the default sheet, or `"Sheet2!B1"`. Values: JSON number -> number,
  `true`/`false` -> boolean, `null` -> blank, `{"error": "#N/A"}` -> error, string beginning with `=` -> a formula,
  any other string -> text. (Text that must begin with `=`: `{"text": "=x"}`.)
- `expect`: JSON number, string, `true`/`false`, `null` (blank), or `{"error": "#DIV/0!"}`.
  Optional `"tol"`: absolute tolerance for a number (default: relative 1e-9, so 0.1+0.2 passes as 0.3).
  A boolean never equals a number; text is compared exactly, case included.
- `"steps"` (optional, Priya, for recalculation): `[{"set": {"A1": 10}, "expect": 22}, ...]` applied in order after the
  first `expect`; the formula is read again after each one; every step must match for the case to count (one case, one point).
- `"expect": {"circular": ["A1", "B1"]}`: the engine must raise `gridless.CircularReference` (the cells listed are informative).
- At the public API only, `None` means blank: `wb.set("A1", None)` clears the cell, and JSON `null` maps to it. Inside the engine it is `BLANK`.
- `"skip": "tk_..."` marks a case waiting for a task; it counts in M and not in N.

The runner uses only the public API:

```python
from gridless import Workbook
wb = Workbook()
wb.set("A1", 1); wb.set("A2", "=A1*2")      # default sheet "Sheet1"; wb.set("Sheet2!B1", 5) creates the sheet
wb.get("A2")                                # 2.0
wb.evaluate("=SUM(A1:A2)")                  # 3.0, a formula that lives in no cell
```

`python tests/run_corpus.py` prints one line per failing case (`id | formula | expected | got`), a line per family,
and ENDS with exactly: `N of M formula cases give the documented result`, exit code 0. It is reported with
`python rbn.py test python tests/run_corpus.py`. A crash of the engine on one case is a failed case, not a crashed run.

## Contract 2, as built (Nils, engine)

What the evaluator really does today, tested in `tests/test_engine.py`. Where this differs from the text above, this is the code.

```python
from gridless.functions import register, REGISTRY          # REGISTRY["SUM"] -> FunctionSpec
@register("NAME", "ALIAS", family="math", min_args=1, max_args=None,
          lazy=False, errors=False, refs=False, volatile=False, ctx=False, addr=False)
```

| You register with | You receive |
|---|---|
| nothing | each argument evaluated, not flattened: scalar, or `RangeValue` for `A1:B3`, `A:A`, `{1,2;3,4}`. `A1` alone is the scalar in A1 (`BLANK` if empty). A scalar error is returned before you are called (leftmost) |
| `refs=True` | the same, but `A1` alone is a 1x1 `RangeValue` with `.sheet`, `.row`, `.col` (1-based) set. `A1+0` is still a scalar |
| `errors=True` | error scalars reach you |
| `lazy=True` | zero-argument callables. `arg()` gives what a normal argument would be, errors included, computed once. YOU return the error of a condition: `c = to_bool(cond()); if is_error(c): return c` |
| `volatile=True` | your cell is computed again at every `get` |
| `ctx=True` | a first argument `ctx` (`gridless.evaluator.Context`): `.workbook`, `.sheet` (name), `.row`, `.col` (None in `wb.evaluate`), `.value(row, col, sheet=None)`, `.range(r1, c1, r2, c2, sheet=None)`, `.resolve("Sheet2!A1:B3")` (`#REF!` if the text is not a reference). What you read this way becomes a precedent of the cell, so INDIRECT and OFFSET recalculate without being volatile. Added day 2: `.formula(row, col, sheet=None)` (text or None); `.range()` always answers a reference, 1x1 included; these precedents last one computation and are found again at the next |
| `addr=True` (day 2) | a written reference (`A1`, `A1:B7`, `A:A`) arrives as a `RangeValue` with its address only (`.sheet .row .col .nrows .ncols`, `.rows` empty): the cells are not read and are not precedents, so `=ROW(A1)` in A1 is no loop. `addr=1`: the first argument only (OFFSET). Used by ROW, COLUMN, ROWS, COLUMNS, ISREF, ISFORMULA, FORMULATEXT |

- `RangeValue`: `.rows`, `.nrows`, `.ncols`, `.flat()`, `.cell(r, c)` 0-based, `.is_reference`. You may return one (OFFSET, INDEX of a row): a formula that ends on more than one cell is `#VALUE!` in 0.1.
- Return a float, str, bool, `BLANK`, an `ErrorValue`, or an int / `None` (converted to float / `BLANK`); `nan` and `inf` become `#NUM!`.
- An exception escaping your function is `#VALUE!` (`ZeroDivisionError` is `#DIV/0!`). `CircularReference` always passes through.
- Never name a helper in `gridless/functions/__init__.py` like a family module: `lookup.py` silently replaced a function called `lookup`.

Public entry points (stable): `Workbook.set(addr, content, text=False)`, `set_value`, `get`, `get_formula`, `evaluate(formula)`,
`recalculate()`, `sheets`; `gridless.evaluate(formula, cells)`; `gridless.display(value)`; `gridless.parse`, `gridless.to_formula`;
`gridless.CircularReference` (`.cells`), `gridless.FormulaSyntaxError` (`.pos`), `gridless.ErrorValue.of(code)`.
