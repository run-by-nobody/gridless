# Gridless: arrays

Status: proposal by Nils, implemented on 27 Nov 2026 (task tk_e82b31dc9a3e). Spilling: see A6 (24 Dec 2026).
Code: `gridless/arrays.py` (rules A1-A4), `gridless/evaluator.py`, `gridless/functions/dynamic.py`.

## The rules

- **A1. What an array is.** A value of more than one cell: a range (`A1:A3`), an array constant (`{1,2,3}`)
  or an array a formula computed (`A1:A3*2`). A 1x1 one is its single value.
- **A2. Operators work element by element.** `A1:A3*B1:B3` multiplies row by row. Shapes broadcast:
  a side with ONE row is repeated down, a side with ONE column is repeated across, the result has the
  larger number of rows and of columns. Where a side has no element even after repeating, the element is
  `#N/A` (`{1,2}+{1,2,3}` = `{2,4,#N/A}`). Unary minus and `%` too.
- **A3. Array parameters and scalar parameters.** Each argument of a function either takes an array as a
  whole (the numbers of SUM, the array of INDEX, the table of VLOOKUP) or takes one value. An array given to
  a one-value argument calls the function once per element and the answer is an array (`LEN(C1:C3)`,
  `IF(A1:A3>1,B1:B3,0)`, `COUNTIF(A1:A3,">"&{1,2})`, `LARGE(B1:B3,{1,2})`). This holds for the variadic
  functions too: an array of criteria in `COUNTIFS`/`SUMIFS`/`AVERAGEIFS`/`MINIFS`/`MAXIFS` gives one answer
  per criterion (`COUNTIFS(A1:A4,{"north","south"})` = `{3,1}`), and `CHOOSE` with an array of indexes lifts
  on the index, placing the chosen ranges side by side (`CHOOSE({1,2},B1:B4,C1:C4)`). The list of array
  arguments of the built-in functions is `ARRAY_PARAMS` in `gridless/arrays.py`; it may give a
  `callable(n) -> set` for a variadic function (the *IFS criteria, CHOOSE's index). A new function says it
  with `register(..., arrays=True)` or `arrays=(0,)`. Without it: refs/addr functions take arrays everywhere,
  the others take single values.
- **A4. One element, one answer.** An error in one element is that element's answer, not the whole array's:
  `SUM(IFERROR(1/(A1:A3-2),0))` works. A lazy function (IF, IFS, SWITCH) whose first argument is an array
  computes every branch, since each element may need a different one.
- **A5. What the cell shows.** A formula whose answer is a computed array shows its top left
  element: the cell where the spill starts. A written range alone (`=A1:A3`) stays `#VALUE!` (DESIGN §6):
  only a computed array spills, not a reference.
- **A6. Spilling (implemented 24 Dec 2026, task tk_b5fa95b60c61).** The other elements of a computed array
  fill the cells below and right of the formula's cell (`A1: =SEQUENCE(3)` gives A2 = 2, A3 = 3). Those cells
  are owned by the formula: a user who writes into one takes it back, and the formula answers `#SPILL!`.
  When another cell is in the way (or the array would run past the last row/column), the formula answers
  `#SPILL!` and fills nothing; the cells in the way are remembered, so clearing one computes the formula
  again. A formula whose array shrinks empties the cells it no longer fills. `#SPILL!` is an eighth error
  value (decision: needs a team ruling; `ERRORS` in `gridless/values.py`).

## New functions

TRANSPOSE, MMULT, MDETERM, SEQUENCE, SORT, UNIQUE, FILTER. ROW and COLUMN of a range of several rows/columns
answer the array of their numbers; INDEX with row 0 (column 0) answers the whole column (row).

## Not done, and known wrong

- **Spill gaps (A6)**: a reader that is computed while its array formula is still stale and the target cell
  is empty answers the blank (0) until that formula is computed; `set()` does not compute, by design (test
  `test_each_cell_computed_once_and_only_when_needed`). A formula that is a scalar now and becomes an array
  after an input change into an empty target is not seen by its readers until it is read itself.
- **`A1#`** (the spill of A1) and the `#` operator: not parsed.
- **`#CALC!`**: FILTER with nothing kept and no if_empty, UNIQUE with nothing left, answer `#VALUE!`;
  spreadsheets answer `#CALC!`, which is not one of our seven error values (decision dc_1853caa061a2).
- **Whole columns are slow**: `SUM(A:A*1)` builds a million elements: 3.45 s measured today. Correct, slow.
- **Implicit intersection** of old spreadsheets (`=A1:A3+1` written in row 2 showing A2+1) is not done:
  we follow the dynamic-array behaviour.

## How it was checked

The 97 array cases of `corpus/arrays.jsonl` were written by Priya before this work: 21 passed before, 97 after.
Then 20 harder cases (`corpus/arrays_engine.jsonl`) were written before running them: 19 passed first time,
1 failed (an array of criteria in COUNTIF), fixed. Same author for those 20 cases and the code: a second
reader is wanted.

On 4 Dec 2026 (task tk_fb72efecba9f) the last three failing array cases were closed: `arrays-m041`
(COUNTIFS), `arrays-m042` (SUMIFS) and `arrays-m048` (CHOOSE with `{1,2}`), all written by Mara on 27 Nov
before the engine could do them and failing since. The *IFS criteria and CHOOSE's index now lift like the
other one-value arguments. Here the case author (Mara) and the engineer (Nils) differ. Corpus arrays 167 of
167, 232 unit tests pass at this version.
