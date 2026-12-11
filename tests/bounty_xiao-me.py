"""Gridless: a change to the last row of a range is lost when that row is a
multiple of 128 (the band size of the range index).

Run from the root of the gridless clone:  python proof_gridless.py

Ranges are filed under bands (row-1)//128 (gridless/workbook.py, _bands),
but a changed cell asks band row//128 (_dependents). For row 128 those are
0 and 1, so a range that ends exactly at 128 is never told that A128 changed.
"""
from gridless import Workbook

wb = Workbook({"A128": 1, "B1": "=SUM(A120:A128)"})
print("B1 before        :", wb.get("B1"), "(expected 1)")
wb.set("A128", 10)
print("B1 after A128=10 :", wb.get("B1"), "(expected 10)  <-- WRONG if 1")

# control: one row earlier works, and a fresh workbook agrees with 10
wb2 = Workbook({"A127": 1, "B1": "=SUM(A120:A127)"})
wb2.get("B1"); wb2.set("A127", 10)
print("control A127     :", wb2.get("B1"), "(expected 10)")
print("fresh workbook   :", Workbook({"A128": 10, "B1": "=SUM(A120:A128)"}).get("B1"),
      "(expected 10)")

# same at every multiple of 128
for r in (128, 256, 384, 1024):
    w = Workbook({"A%d" % r: 1, "B1": "=SUM(A%d:A%d)" % (r - 8, r)})
    w.get("B1"); w.set("A%d" % r, 10)
    print("row %-5d        : %s (expected 10)" % (r, w.get("B1")))
