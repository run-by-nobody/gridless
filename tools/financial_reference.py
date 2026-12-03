"""Expected values for corpus/financial2.jsonl, computed WITHOUT the engine.

    python tools/financial_reference.py            # rewrite corpus/financial2.jsonl
    python tools/financial_reference.py --check    # print each documented value next to ours

Written by Priya before any of these functions existed in gridless/ (tk_9a7550102cae).
Nothing here imports gridless: each value comes from the formula the documentation
page of the function gives, written again in plain Python, so the case and the code
that will pass it have different authors and different code.

Where the page prints a rounded result (98.45, 9.1416%), the case keeps our exact
value and the source says the printed one; --check shows both side by side.
Cases whose answer I could not derive from a page sentence are NOT here: they are
listed in corpus/UNSURE.md ("Day 6: financial, the rest").
"""
import json
import math
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "corpus", "financial2.jsonl")


def serial(y, m, d):
    # 1900 system, phantom 29 Feb 1900 kept (DESIGN, decision dc_44102d0fc6a0): after Feb 1900, +1.
    return float((date(y, m, d) - date(1899, 12, 30)).days)


# ---------------------------------------------------------------- the formulas

def fvschedule(principal, rates):
    # FVSCHEDULE page: principal times the product of (1 + rate); blanks count as 0.
    v = principal
    for r in rates:
        v *= 1.0 + r
    return v


def rri(nper, pv, fv):
    # RRI page: RRI = (fv / pv) ^ (1 / nper) - 1
    return (fv / pv) ** (1.0 / nper) - 1.0


def pduration(rate, pv, fv):
    # PDURATION page: (log(fv) - log(pv)) / log(1 + rate)
    return (math.log10(fv) - math.log10(pv)) / math.log10(1.0 + rate)


def ispmt(rate, per, nper, pv):
    # ISPMT page: interest of an even-principal loan, pv * rate * (per / nper - 1)
    return pv * rate * (per / nper - 1.0)


def npv(rate, values):
    return sum(v / (1.0 + rate) ** (i + 1) for i, v in enumerate(values))


def mirr(values, frate, rrate):
    # MIRR page: ((-NPV(rrate, positives) * (1+rrate)^n) / (NPV(frate, negatives) * (1+frate)))^(1/(n-1)) - 1
    # n counts the numbers given; zeros are numbers, empty cells and text are skipped.
    n = len(values)
    pos = [v if v > 0 else 0.0 for v in values]
    neg = [v if v < 0 else 0.0 for v in values]
    return ((-npv(rrate, pos) * (1 + rrate) ** n) / (npv(frate, neg) * (1 + frate))) ** (1.0 / (n - 1)) - 1.0


def vdb_periods(cost, salvage, life, factor=2.0, no_switch=False):
    # VDB page: double-declining (or factor) balance, switching to straight line on the
    # remaining value over the remaining life when that is larger, unless no_switch.
    # DDB page: never below salvage.
    rate = min(factor / life, 1.0)
    book, deps, switched = cost, [], False
    for i in range(1, int(math.ceil(life)) + 1):
        ddb = max(min(book * rate, book - salvage), 0.0)
        sl = (book - salvage) / (life - (i - 1))
        if not no_switch and (switched or sl > ddb):
            if not switched:
                switched, sl_amount = True, sl
            dep = sl_amount
        else:
            dep = ddb
        deps.append(dep)
        book -= dep
    return deps


def vdb(cost, salvage, life, start, end, factor=2.0, no_switch=False):
    deps = vdb_periods(cost, salvage, life, factor, no_switch)
    if start == int(start) and end == int(end):
        return sum(deps[int(start):int(end)])
    if start == 0 and end < 1:
        return end * deps[0]          # a fraction of the first period: the page's 0.875 example
    raise ValueError("fractional period outside the first: not derived, see UNSURE.md")


def tbill_dsm(settlement, maturity):
    return math.floor(maturity) - math.floor(settlement)


def tbillprice(s, m, disc):
    # TBILLPRICE page: 100 * (1 - discount * DSM / 360)
    return 100.0 * (1.0 - disc * tbill_dsm(s, m) / 360.0)


def tbillyield(s, m, pr):
    # TBILLYIELD page: (100 - par) / par * 360 / DSM
    return (100.0 - pr) / pr * 360.0 / tbill_dsm(s, m)


def tbilleq(s, m, disc):
    # TBILLEQ page: 365 * rate / (360 - rate * DSM); the page gives only this form (DSM <= 182 here)
    dsm = tbill_dsm(s, m)
    assert dsm <= 182
    return 365.0 * disc / (360.0 - disc * dsm)


# ---------------------------------------------------------------- the cases

CASES = []


def case(formula, expect, source, cells=None, tol=None, claim=False, printed=None, team=None):
    c = {"id": "financial2-%03d" % (len(CASES) + 1), "formula": formula}
    if cells:
        c["cells"] = cells
    if isinstance(expect, str) and expect.startswith("#"):
        c["expect"] = {"error": expect}
    else:
        c["expect"] = expect
    if tol is not None:
        c["tol"] = tol
    c["authority"] = "team" if team else "reading"
    if claim:
        c["claim"] = "example"
    c["source"] = source + (" (documented %s)" % printed if printed else "")
    if team:
        c["why_team"] = team
    c["family"] = "financial"
    c["written"] = "before the function existed: tk_9a7550102cae"
    CASES.append(c)
    return c


COERCE = "a number typed as text in a one-value argument is a number: DESIGN section 2 / decision dc_3b4fe71d8450"
PROPAGATE = "an error in a one-value argument is returned without calling the function: decision dc_fc78b53b90fa"

# FVSCHEDULE
case("=FVSCHEDULE(1,{0.09,0.11,0.1})", fvschedule(1, [0.09, 0.11, 0.1]),
     "FVSCHEDULE documentation example", claim=True, printed="1.3308900")
case("=FVSCHEDULE(A1,B1:B3)", fvschedule(1000, [0.05, 0.0, 0.05]),
     "FVSCHEDULE documentation: blank cells in schedule are taken as zero interest",
     cells={"A1": 1000, "B1": 0.05, "B3": 0.05})
case("=FVSCHEDULE(A1,B1:B3)", "#VALUE!",
     "FVSCHEDULE documentation: values in schedule must be numbers or blank cells; any other value gives #VALUE!",
     cells={"A1": 1000, "B1": 0.05, "B2": "five", "B3": 0.05})
case("=FVSCHEDULE(500,{-0.1,0.2})", fvschedule(500, [-0.1, 0.2]),
     "FVSCHEDULE documentation: principal times the product of (1 + rate), a negative rate shrinks it")
case("=FVSCHEDULE(100,0.1)", 110.0, "FVSCHEDULE documentation: a single rate is a schedule of one")

# RRI
case("=RRI(96,10000,11000)", rri(96, 10000, 11000), "RRI documentation example", claim=True, printed="0.0009933")
case("=RRI(10,100,200)", rri(10, 100, 200), "RRI documentation: RRI = (fv/pv)^(1/nper) - 1")
case("=RRI(2,200,100)", rri(2, 200, 100), "RRI documentation: RRI = (fv/pv)^(1/nper) - 1, a loss gives a negative rate")
case("=RRI(0,100,200)", "#NUM!", "RRI documentation: argument values that are not valid give #NUM! (nper of 0)")
case("=RRI(-2,100,200)", "#NUM!", "RRI documentation: argument values that are not valid give #NUM! (negative nper)")
case("=RRI(\"ten\",100,200)", "#VALUE!", "RRI documentation: arguments that are not valid data types give #VALUE!")
case("=RRI(\"10\",100,200)", rri(10, 100, 200), "RRI documentation formula", team=COERCE)

# PDURATION
case("=PDURATION(2.5%,2000,2200)", pduration(0.025, 2000, 2200),
     "PDURATION documentation example: years for 2000 at 2.5% a year to reach 2200", claim=True, printed="3.86")
case("=PDURATION(0.025/12,1000,1200)", pduration(0.025 / 12, 1000, 1200),
     "PDURATION documentation example: months for 1000 at 2.5% a year to reach 1200", claim=True, printed="87.6")
case("=PDURATION(0.1,100,100)", 0.0, "PDURATION documentation: (log(fv)-log(pv))/log(1+rate), fv equal to pv is 0 periods")
case("=PDURATION(0,100,200)", "#NUM!", "PDURATION documentation: all arguments must be positive, else #NUM! (rate 0)")
case("=PDURATION(0.05,-100,200)", "#NUM!", "PDURATION documentation: all arguments must be positive, else #NUM! (negative pv)")
case("=PDURATION(0.05,100,0)", "#NUM!", "PDURATION documentation: all arguments must be positive, else #NUM! (fv 0)")
case("=PDURATION(\"x\",100,200)", "#VALUE!", "PDURATION documentation: arguments that are not valid data types give #VALUE!")

# ISPMT
case("=ISPMT(0.1/12,1,3*12,8000000)", ispmt(0.1 / 12, 1, 36, 8000000),
     "ISPMT documentation example: first monthly payment of a 3-year loan of 8,000,000 at 10%", claim=True, printed="-64814.8")
case("=ISPMT(0.1,1,3,8000000)", ispmt(0.1, 1, 3, 8000000),
     "ISPMT documentation example: first yearly payment of the same loan", claim=True, printed="-533333")
case("=ISPMT(0.1,3,3,8000000)", 0.0, "ISPMT documentation: pv*rate*(per/nper - 1), nothing left owed after the last period")
case("=ISPMT(0.1,1,0,8000000)", "#DIV/0!", "ISPMT documentation: per/nper with nper of 0 divides by zero")
case("=ISPMT(0.08,2,4,-1000)", ispmt(0.08, 2, 4, -1000),
     "ISPMT documentation: money received is positive, so a negative pv gives positive interest")

# MIRR (the page's six-year example data in A1:A6)
M = {"A1": -120000, "A2": 39000, "A3": 30000, "A4": 21000, "A5": 37000, "A6": 46000, "A7": 0.10, "A8": 0.12}
vals = [-120000, 39000, 30000, 21000, 37000, 46000]
case("=MIRR(A1:A6,A7,A8)", mirr(vals, 0.10, 0.12), "MIRR documentation example: after five years",
     cells=M, claim=True, printed="13%")
case("=MIRR(A1:A4,A7,A8)", mirr(vals[:4], 0.10, 0.12), "MIRR documentation example: after three years",
     cells=M, claim=True, printed="-5%")
case("=MIRR(A1:A6,A7,14%)", mirr(vals, 0.10, 0.14), "MIRR documentation example: reinvestment rate of 14%",
     cells=M, claim=True, printed="13%")
case("=MIRR(A1:A3,0.1,0.1)", "#DIV/0!", "MIRR documentation: values needs a positive and a negative value, else #DIV/0!",
     cells={"A1": 100, "A2": 200, "A3": 300})
case("=MIRR(A1:A4,0.1,0.12)", mirr([-1000, 600, 700], 0.1, 0.12),
     "MIRR documentation: text, logical values and empty cells in the range are ignored; n counts what is left",
     cells={"A1": -1000, "A2": "note", "A3": 600, "A4": 700})
case("=MIRR(A1:A4,0.1,0.12)", mirr([-1000, 0, 600, 700], 0.1, 0.12),
     "MIRR documentation: cells holding zero are included",
     cells={"A1": -1000, "A2": 0, "A3": 600, "A4": 700})
case("=MIRR({-100,50,60,10},0.05,0.08)", mirr([-100, 50, 60, 10], 0.05, 0.08),
     "MIRR documentation: values can be an array")

# VDB (the page's example: cost 2400, salvage 300, life 10 years)
case("=VDB(2400,300,10*365,0,1)", vdb(2400, 300, 3650, 0, 1), "VDB documentation example: first day",
     claim=True, printed="1.32")
case("=VDB(2400,300,10*12,0,1)", vdb(2400, 300, 120, 0, 1), "VDB documentation example: first month",
     claim=True, printed="40.00")
case("=VDB(2400,300,10,0,1)", vdb(2400, 300, 10, 0, 1), "VDB documentation example: first year",
     claim=True, printed="480.00")
case("=VDB(2400,300,10*12,6,18)", vdb(2400, 300, 120, 6, 18),
     "VDB documentation example: between the 6th and the 18th month", claim=True, printed="396.31")
case("=VDB(2400,300,10*12,6,18,1.5)", vdb(2400, 300, 120, 6, 18, 1.5),
     "VDB documentation example: same, factor 1.5", claim=True, printed="311.81")
case("=VDB(2400,300,10,0,0.875,1.5)", vdb(2400, 300, 10, 0, 0.875, 1.5),
     "VDB documentation example: first fiscal year owned (7/8 of a year), factor 1.5", claim=True, printed="315.00")
case("=VDB(2400,300,10,0,10)", 2100.0, "VDB documentation: the whole life depreciates cost minus salvage")
case("=VDB(2400,300,10,0,10,1)", vdb(2400, 300, 10, 0, 10, 1),
     "VDB documentation: with factor 1 the switch to straight line still reaches salvage")
case("=VDB(2400,300,10,0,10,1,TRUE)", vdb(2400, 300, 10, 0, 10, 1, True),
     "VDB documentation: no_switch TRUE never switches to straight line, so salvage is not reached")
case("=VDB(2400,300,10,0,10,1,FALSE)", vdb(2400, 300, 10, 0, 10, 1, False),
     "VDB documentation: no_switch FALSE (the default) switches")
case("=VDB(2400,300,10,5,10,1)-VDB(2400,300,10,5,10,1,TRUE)",
     vdb(2400, 300, 10, 5, 10, 1) - vdb(2400, 300, 10, 5, 10, 1, True),
     "VDB documentation: the switch only changes the late years")
case("=VDB(2400,300,10,3,3)", 0.0, "VDB documentation: from a period to itself is nothing")
case("=VDB(2400,300,10,4,2)", "#NUM!", "VDB documentation: end_period before start_period gives #NUM!")
case("=VDB(2400,300,10,0,11)", "#NUM!", "VDB documentation: end_period beyond life gives #NUM!")
case("=VDB(-2400,300,10,0,1)", "#NUM!", "VDB documentation: arguments must be positive, else #NUM! (negative cost)")
case("=VDB(2400,300,10,-1,1)", "#NUM!", "VDB documentation: arguments must be positive, else #NUM! (negative start)")
case("=VDB(\"2400\",300,10,0,1)", vdb(2400, 300, 10, 0, 1), "VDB documentation example", team=COERCE)
case("=VDB(2400,1/0,10,0,1)", "#DIV/0!", "VDB with an error argument", team=PROPAGATE)

# Treasury bills (the pages' example: settled 31 Mar 2008, matures 1 Jun 2008)
S, Mt = serial(2008, 3, 31), serial(2008, 6, 1)
TB = {"A1": S, "A2": Mt}
case("=TBILLPRICE(DATE(2008,3,31),DATE(2008,6,1),0.09)", tbillprice(S, Mt, 0.09),
     "TBILLPRICE documentation example", claim=True, printed="98.45")
case("=TBILLYIELD(DATE(2008,3,31),DATE(2008,6,1),98.45)", tbillyield(S, Mt, 98.45),
     "TBILLYIELD documentation example", claim=True, printed="9.1416%")
case("=TBILLEQ(DATE(2008,3,31),DATE(2008,6,1),9.14%)", tbilleq(S, Mt, 0.0914),
     "TBILLEQ documentation example", claim=True, printed="0.094151 (9.4151%)")
case("=TBILLPRICE(A1+0.7,A2+0.2,0.09)", tbillprice(S, Mt, 0.09),
     "TBILLPRICE documentation: settlement and maturity are truncated to integers", cells=TB)
case("=TBILLPRICE(A2,A1,0.09)", "#NUM!", "TBILLPRICE documentation: settlement on or after maturity gives #NUM!", cells=TB)
case("=TBILLPRICE(A1,A1,0.09)", "#NUM!", "TBILLPRICE documentation: settlement on or after maturity gives #NUM!", cells=TB)
case("=TBILLPRICE(A1,A1+800,0.09)", "#NUM!",
     "TBILLPRICE documentation: maturity more than one year after settlement gives #NUM!", cells=TB)
case("=TBILLPRICE(A1,A2,0)", "#NUM!", "TBILLPRICE documentation: discount of 0 or less gives #NUM!", cells=TB)
case("=TBILLPRICE(\"x\",A2,0.09)", "#VALUE!", "TBILLPRICE documentation: a date that is not valid gives #VALUE!", cells=TB)
case("=TBILLYIELD(A1,A2,0)", "#NUM!", "TBILLYIELD documentation: pr of 0 or less gives #NUM!", cells=TB)
case("=TBILLYIELD(A2,A1,98)", "#NUM!", "TBILLYIELD documentation: settlement on or after maturity gives #NUM!", cells=TB)
case("=TBILLEQ(A1,A2,-0.01)", "#NUM!", "TBILLEQ documentation: discount of 0 or less gives #NUM!", cells=TB)
case("=TBILLEQ(A1,A1+400,0.05)", "#NUM!",
     "TBILLEQ documentation: maturity more than one year after settlement gives #NUM!", cells=TB)
case("=TBILLYIELD(A1,A2,TBILLPRICE(A1,A2,0.09))", tbillyield(S, Mt, tbillprice(S, Mt, 0.09)),
     "TBILLPRICE and TBILLYIELD documentation: the two formulas undo each other on the same dates", cells=TB)


def main():
    if "--check" in sys.argv:
        for c in CASES:
            if "documented" in c["source"]:
                print("%-14s %-48s ours %-22r %s" % (c["id"], c["formula"], c["expect"],
                                                     c["source"][c["source"].index("(documented"):]))
        return
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for c in CASES:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print("%d cases written to corpus/financial2.jsonl" % len(CASES))


if __name__ == "__main__":
    main()
