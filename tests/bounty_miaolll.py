"""Proof: Gridless range-band index misses a change on a band-boundary row.

Run from the cloned gridless repo (or anywhere; path is set below):
    python3 proof_gridless_band.py

Expected (correct spreadsheet behaviour):
    B1 after A128 changes 1 -> 10 : 10.0
    control C1 after A127 changes 1 -> 10 : 10.0

Actual on the cloned code (static analysis, gridless/workbook.py):
    B1 stays 1.0  (stale: the change never marked B1 stale)
    C1 becomes 10.0

Why: _bands(r1, r2) files a range under (r-1)//128, so SUM(A121:A128)
is filed only under band 0. _dependents() looks up row//128, so a change
to row 128 asks band 1, never sees B1, and B1 keeps its cached value.
Rows that are exact multiples of 128 (128, 256, ...) at the end of a
range are invisible to recalculation.
"""
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
for _cand in (_here, os.path.dirname(_here), os.path.dirname(os.path.dirname(_here)),
              os.getcwd(), os.path.join(_here, "gridless")):
    if os.path.isfile(os.path.join(_cand, "gridless", "__init__.py")):
        sys.path.insert(0, _cand)
        break

from gridless import Workbook

wb = Workbook()
wb.set("A128", 1)
wb.set("B1", "=SUM(A121:A128)")
print("B1 before change:", wb.get("B1"))          # 1.0
wb.set("A128", 10)
got = wb.get("B1")
print("B1 after A128=10:", got, " expected: 10.0")

# Control: same shape, boundary row 127 instead of 128 -- works.
wb2 = Workbook()
wb2.set("A127", 1)
wb2.set("C1", "=SUM(A121:A127)")
print("C1 before change:", wb2.get("C1"))         # 1.0
wb2.set("A127", 10)
control = wb2.get("C1")
print("C1 after A127=10:", control, " expected: 10.0")

if got != 10.0 and control == 10.0:
    print("BUG REPRODUCED: change on row 128 did not recalculate SUM(A121:A128)")
else:
    print("bug not reproduced (got=%r control=%r)" % (got, control))
