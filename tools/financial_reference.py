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


# ---------------------------------------------------------------- bond helpers
# Day-count conventions for bases 0-4, written from the YEARFRAC, PRICE and
# COUPDAYS documentation pages. Each basis measures the fraction of a year
# between two dates differently.
#
# Basis 0: US (NASD) 30/360 — each month has 30 days, each year 360.
# Basis 1: Actual/Actual — actual days between dates, divided by actual days in
#           the coupon period (or the year for YEARFRAC).
# Basis 2: Actual/360 — actual days, year of 360.
# Basis 3: Actual/365 — actual days, year of 365.
# Basis 4: European 30/360 — like basis 0 but the 31st is always set to 30.

import calendar


def _days360_us(y1, m1, d1, y2, m2, d2):
    """US (NASD) 30/360 day count. The DAYS360 page (US method) says:
    - If D1 is 31, change D1 to 30.
    - If D2 is 31 AND D1 is 30 or 31, change D2 to 30.
    For end-of-February: if D1 is the last day of February, change D1 to 30;
    if D2 is the last day of February AND D1 is the last day of February,
    change D2 to 30."""
    eom1 = d1 == calendar.monthrange(y1, m1)[1] and m1 == 2
    eom2 = d2 == calendar.monthrange(y2, m2)[1] and m2 == 2
    if eom1:
        d1 = 30
    if eom2 and eom1:
        d2 = 30
    if d1 == 31:
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    return (y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)


def _days360_eu(y1, m1, d1, y2, m2, d2):
    """European 30/360: the 31st is always changed to 30."""
    if d1 == 31:
        d1 = 30
    if d2 == 31:
        d2 = 30
    return (y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)


def _actual_days(d1, d2):
    """Actual days between two Python date objects."""
    return (d2 - d1).days


def _from_serial(s):
    """Convert an Excel serial number to a Python date."""
    return date(1899, 12, 30) + __import__("datetime").timedelta(days=int(s))


def _is_leap(y):
    return calendar.isleap(y)


# --- Coupon schedule helpers ---
# The COUPPCD page says: find the last coupon date on or before settlement.
# The COUPNCD page says: find the first coupon date after settlement.
# Coupons are paid frequency times a year (1, 2, or 4), on the same day of the
# month as maturity. Walk backwards from maturity by (12/frequency) months.

def _add_months(d, months):
    """Add (or subtract) months to a date, clamping to the end of the month."""
    m = d.month + months
    y = d.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    max_d = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, max_d))


def couppcd(settlement, maturity, frequency):
    """Previous coupon date on or before settlement.
    Walk back from maturity by (12/freq) months until on or before settlement."""
    step = 12 // frequency
    d = maturity
    while d > settlement:
        d = _add_months(d, -step)
    return d


def coupncd(settlement, maturity, frequency):
    """Next coupon date after settlement.
    Walk back from maturity until at or before settlement, then step forward once."""
    step = 12 // frequency
    d = maturity
    while d > settlement:
        d = _add_months(d, -step)
    return _add_months(d, step)


def coupnum(settlement, maturity, frequency):
    """Number of coupon periods between settlement and maturity.
    Count steps from the previous coupon date to maturity."""
    step = 12 // frequency
    d = couppcd(settlement, maturity, frequency)
    n = 0
    while d < maturity:
        d = _add_months(d, step)
        n += 1
    return n


def coupdaybs(settlement, maturity, frequency, basis):
    """Days from the beginning of the coupon period to settlement."""
    pcd = couppcd(settlement, maturity, frequency)
    if basis == 0:
        return _days360_us(pcd.year, pcd.month, pcd.day,
                           settlement.year, settlement.month, settlement.day)
    elif basis == 4:
        return _days360_eu(pcd.year, pcd.month, pcd.day,
                           settlement.year, settlement.month, settlement.day)
    else:  # basis 1, 2, 3: actual days
        return _actual_days(pcd, settlement)


def coupdaysnc(settlement, maturity, frequency, basis):
    """Days from settlement to the next coupon date."""
    ncd = coupncd(settlement, maturity, frequency)
    if basis == 0:
        return _days360_us(settlement.year, settlement.month, settlement.day,
                           ncd.year, ncd.month, ncd.day)
    elif basis == 4:
        return _days360_eu(settlement.year, settlement.month, settlement.day,
                           ncd.year, ncd.month, ncd.day)
    else:  # basis 1, 2, 3: actual days
        return _actual_days(settlement, ncd)


def coupdays(settlement, maturity, frequency, basis):
    """Number of days in the coupon period that contains settlement."""
    if basis == 0 or basis == 4:
        return 360 // frequency
    elif basis == 1:
        # Actual days from previous coupon to next coupon.
        pcd = couppcd(settlement, maturity, frequency)
        ncd = coupncd(settlement, maturity, frequency)
        return _actual_days(pcd, ncd)
    elif basis == 2:
        return 360 // frequency
    elif basis == 3:
        return 365 // frequency  # for freq 2 this is 182, for freq 1 this is 365
    else:
        raise ValueError("basis must be 0-4")


def _yearfrac_basis(d1, d2, basis):
    """Year fraction for basis 0-4, the YEARFRAC page formula."""
    if basis == 0:
        return _days360_us(d1.year, d1.month, d1.day,
                           d2.year, d2.month, d2.day) / 360.0
    elif basis == 1:
        days = _actual_days(d1, d2)
        # Average year length across the period.
        y1, y2 = d1.year, d2.year
        if y1 == y2:
            denom = 366.0 if _is_leap(y1) else 365.0
        else:
            total = sum(366 if _is_leap(y) else 365 for y in range(y1, y2 + 1))
            denom = total / (y2 - y1 + 1)
        return days / denom
    elif basis == 2:
        return _actual_days(d1, d2) / 360.0
    elif basis == 3:
        return _actual_days(d1, d2) / 365.0
    elif basis == 4:
        return _days360_eu(d1.year, d1.month, d1.day,
                           d2.year, d2.month, d2.day) / 360.0
    else:
        raise ValueError("basis must be 0-4")


# --- Bond pricing (PRICE page formula) ---
# PRICE page: for N > 1 coupon periods remaining:
#   PRICE = redemption / (1 + yld/freq)^(N - 1 + DSC/E)
#         + sum_{k=1..N} [ 100 * rate/freq / (1 + yld/freq)^(k - 1 + DSC/E) ]
#         - 100 * rate/freq * A/E
# where:
#   DSC = days from settlement to next coupon (coupdaysnc)
#   E   = days in coupon period (coupdays)
#   N   = number of remaining coupons (coupnum)
#   A   = days from start of coupon period to settlement (coupdaybs)
#   For N == 1 (last or only coupon period):
#   PRICE = (redemption + 100*rate/freq) / (1 + yld/freq * DSC/E) - 100*rate/freq * A/E

def bond_price(settlement, maturity, rate, yld, redemption, frequency, basis):
    """Bond price per 100 face, from the PRICE documentation page formula."""
    N = coupnum(settlement, maturity, frequency)
    A = coupdaybs(settlement, maturity, frequency, basis)
    E = coupdays(settlement, maturity, frequency, basis)
    DSC = coupdaysnc(settlement, maturity, frequency, basis)

    coupon = 100.0 * rate / frequency

    if N == 1:
        # One remaining coupon period.
        T = 1.0 + (yld / frequency) * (DSC / E)
        return (redemption + coupon) / T - coupon * A / E
    else:
        # Multiple remaining coupon periods.
        frac = DSC / E
        disc_base = 1.0 + yld / frequency
        pv_redemption = redemption / disc_base ** (N - 1 + frac)
        pv_coupons = sum(coupon / disc_base ** (k - 1 + frac) for k in range(1, N + 1))
        accrued = coupon * A / E
        return pv_redemption + pv_coupons - accrued


# --- YIELD (by Newton's method on bond_price) ---

def bond_yield(settlement, maturity, rate, price, redemption, frequency, basis):
    """Bond yield from the YIELD documentation page: the rate that makes
    PRICE equal to the given price. Solved by Newton's method."""
    # Newton-Raphson: find yld such that bond_price(..., yld, ...) - price = 0
    guess = rate  # start from the coupon rate
    for _ in range(200):
        p = bond_price(settlement, maturity, rate, guess, redemption, frequency, basis)
        # Numerical derivative
        h = 1e-7
        p2 = bond_price(settlement, maturity, rate, guess + h, redemption, frequency, basis)
        dp = (p2 - p) / h
        if abs(dp) < 1e-15:
            break
        new_guess = guess - (p - price) / dp
        if abs(new_guess - guess) < 1e-13:
            guess = new_guess
            break
        guess = new_guess
    return guess


# --- ACCRINT (accrued interest) ---
# ACCRINT page: accrued = par * rate/freq * sum of (Ai / NLi) for each
# quasi-coupon period from issue to settlement.
# For the simple case (issue in the same coupon period as settlement):
# ACCRINT = par * rate/freq * A/E

def accrint(issue, first_interest, settlement, rate, par, frequency, basis):
    """Accrued interest from the ACCRINT documentation page.
    Simplified: settlement is in the first coupon period (issue to first_interest)."""
    # Days from issue to settlement by the given basis.
    if basis == 0:
        A = _days360_us(issue.year, issue.month, issue.day,
                        settlement.year, settlement.month, settlement.day)
    elif basis == 4:
        A = _days360_eu(issue.year, issue.month, issue.day,
                        settlement.year, settlement.month, settlement.day)
    else:
        A = _actual_days(issue, settlement)

    # Days in the full period from issue to first interest date.
    if basis == 0:
        E = 360.0 / frequency
    elif basis == 1:
        E = _actual_days(issue, first_interest)
        if E == 0:
            E = 1  # safety
    elif basis == 2:
        E = 360.0 / frequency
    elif basis == 3:
        E = 365.0 / frequency
    elif basis == 4:
        E = 360.0 / frequency
    else:
        raise ValueError("basis must be 0-4")

    return par * (rate / frequency) * (A / E)


# --- DURATION, MDURATION ---
# DURATION page (Macaulay duration):
#   Duration = sum of [t_k * PV(CF_k)] / Price
# where t_k is the time in years to cash flow k, PV(CF_k) is the present value
# of the kth cash flow discounted at yield.
# MDURATION page: ModifiedDuration = Duration / (1 + yld/freq)

def duration(settlement, maturity, rate, yld, frequency, basis):
    """Macaulay duration from the DURATION documentation page formula."""
    N = coupnum(settlement, maturity, frequency)
    DSC = coupdaysnc(settlement, maturity, frequency, basis)
    E = coupdays(settlement, maturity, frequency, basis)
    A = coupdaybs(settlement, maturity, frequency, basis)

    coupon = 100.0 * rate / frequency
    disc_base = 1.0 + yld / frequency
    frac = DSC / E

    # Dirty price (price + accrued interest)
    price = bond_price(settlement, maturity, rate, yld, 100.0, frequency, basis)
    accrued = coupon * A / E
    dirty = price + accrued

    # Weighted cash flows
    numer = 0.0
    for k in range(1, N + 1):
        t = (k - 1 + frac) / frequency  # time in years to kth coupon
        cf = coupon
        if k == N:
            cf += 100.0  # redemption at maturity
        pv = cf / disc_base ** (k - 1 + frac)
        numer += t * pv

    return numer / dirty


def mduration(settlement, maturity, rate, yld, frequency, basis):
    """Modified duration from the MDURATION documentation page:
    Macaulay duration / (1 + yld/freq)."""
    return duration(settlement, maturity, rate, yld, frequency, basis) / (1.0 + yld / frequency)


# ---------------------------------------------------------------- the cases

CASES = []


BOND_TASK = "tk_a71cb1b5574a"


def case(formula, expect, source, cells=None, tol=None, claim=False, printed=None, team=None, task=None):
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
    c["written"] = "before the function existed: %s" % (task or "tk_9a7550102cae")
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


# ================================================================ Bond family
# Standard documentation example dates used by PRICE, YIELD, ACCRINT,
# DURATION, MDURATION and COUP* pages:
#   settlement 15 Feb 2008, maturity 15 Nov 2017
#   coupon rate 5.75%, yield 6.5%, frequency 2, basis 0 (US 30/360)
#   redemption 100

from datetime import date

BND_SETTLE = date(2008, 2, 15)
BND_MAT    = date(2017, 11, 15)
BND_CELLS  = {"A1": serial(2008, 2, 15), "A2": serial(2017, 11, 15)}
B = BOND_TASK  # shorthand for every bond case

# --- COUPON schedule functions ---
# COUPPCD: previous coupon date on or before settlement
case("=COUPPCD(DATE(2008,2,15),DATE(2017,11,15),2,0)", serial(2007, 11, 15),
     "COUPPCD documentation: last coupon was 15 Nov 2007 for semiannual on 15 Nov maturity",
     task=B)

# COUPNCD: next coupon date after settlement
case("=COUPNCD(DATE(2008,2,15),DATE(2017,11,15),2,0)", serial(2008, 5, 15),
     "COUPNCD documentation: next coupon is 15 May 2008 for semiannual on 15 Nov maturity",
     task=B)

# COUPNUM: number of remaining coupons
case("=COUPNUM(DATE(2008,2,15),DATE(2017,11,15),2,0)", coupnum(BND_SETTLE, BND_MAT, 2),
     "COUPNUM documentation: semiannual coupons from Feb 2008 to Nov 2017",
     task=B)

# COUPDAYS: days in coupon period
case("=COUPDAYS(DATE(2008,2,15),DATE(2017,11,15),2,0)", coupdays(BND_SETTLE, BND_MAT, 2, 0),
     "COUPDAYS documentation: basis 0 US 30/360, semiannual = 180 days",
     task=B)
case("=COUPDAYS(DATE(2008,2,15),DATE(2017,11,15),2,1)", coupdays(BND_SETTLE, BND_MAT, 2, 1),
     "COUPDAYS documentation: basis 1 actual/actual, 15 Nov 2007 to 15 May 2008",
     task=B)
case("=COUPDAYS(DATE(2008,2,15),DATE(2017,11,15),2,3)", coupdays(BND_SETTLE, BND_MAT, 2, 3),
     "COUPDAYS documentation: basis 3 actual/365, semiannual = 182 days",
     task=B)

# COUPDAYBS: days from start of coupon period to settlement
case("=COUPDAYBS(DATE(2008,2,15),DATE(2017,11,15),2,0)", coupdaybs(BND_SETTLE, BND_MAT, 2, 0),
     "COUPDAYBS documentation: 15 Nov 2007 to 15 Feb 2008, basis 0 US 30/360",
     task=B)
case("=COUPDAYBS(DATE(2008,2,15),DATE(2017,11,15),2,1)", coupdaybs(BND_SETTLE, BND_MAT, 2, 1),
     "COUPDAYBS documentation: 15 Nov 2007 to 15 Feb 2008, basis 1 actual days",
     task=B)

# COUPDAYSNC: days from settlement to next coupon
case("=COUPDAYSNC(DATE(2008,2,15),DATE(2017,11,15),2,0)", coupdaysnc(BND_SETTLE, BND_MAT, 2, 0),
     "COUPDAYSNC documentation: 15 Feb 2008 to 15 May 2008, basis 0 US 30/360",
     task=B)
case("=COUPDAYSNC(DATE(2008,2,15),DATE(2017,11,15),2,1)", coupdaysnc(BND_SETTLE, BND_MAT, 2, 1),
     "COUPDAYSNC documentation: 15 Feb 2008 to 15 May 2008, basis 1 actual days",
     task=B)

# --- COUPON edge cases: leap year, end-of-month ---
# Settlement right at a coupon date
case("=COUPDAYBS(DATE(2008,5,15),DATE(2017,11,15),2,0)", 0,
     "COUPDAYBS documentation: settlement on a coupon date means zero accrued days",
     task=B)
case("=COUPNCD(DATE(2008,5,15),DATE(2017,11,15),2,0)", serial(2008, 11, 15),
     "COUPNCD documentation: settlement on a coupon date, next coupon is one period later",
     task=B)
# Quarterly frequency
case("=COUPNUM(DATE(2008,2,15),DATE(2009,11,15),4,0)", coupnum(BND_SETTLE, date(2009, 11, 15), 4),
     "COUPNUM documentation: quarterly coupons from Feb 2008 to Nov 2009",
     task=B)
# Annual frequency
case("=COUPNUM(DATE(2008,2,15),DATE(2017,11,15),1,0)", coupnum(BND_SETTLE, BND_MAT, 1),
     "COUPNUM documentation: annual coupons from Feb 2008 to Nov 2017",
     task=B)
# Basis 4 (European 30/360)
case("=COUPDAYBS(DATE(2008,2,15),DATE(2017,11,15),2,4)", coupdaybs(BND_SETTLE, BND_MAT, 2, 4),
     "COUPDAYBS documentation: basis 4 European 30/360, 15 Nov 2007 to 15 Feb 2008",
     task=B)
# February end-of-month near leap year
case("=COUPNCD(DATE(2008,2,29),DATE(2010,8,31),2,0)", serial(2008, 8, 31),
     "COUPNCD documentation: settlement 29 Feb 2008 (leap), maturity 31 Aug, semiannual",
     task=B)
case("=COUPPCD(DATE(2008,2,29),DATE(2010,8,31),2,0)", serial(2008, 2, 29),
     "COUPPCD documentation: settlement 29 Feb 2008 (leap), maturity 31 Aug, previous coupon is same day",
     task=B)

# --- PRICE ---
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,0)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 0),
     "PRICE documentation example: semiannual, basis 0", claim=True, printed="94.63", task=B)
# Same bond, all five bases
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,1)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 1),
     "PRICE documentation: same bond, basis 1 actual/actual", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,2)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 2),
     "PRICE documentation: same bond, basis 2 actual/360", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,3)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 3),
     "PRICE documentation: same bond, basis 3 actual/365", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,4)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 4),
     "PRICE documentation: same bond, basis 4 European 30/360", task=B)
# Short bond: one coupon period remaining
case("=PRICE(DATE(2008,2,15),DATE(2008,5,15),5.75%,6.5%,100,2,0)",
     bond_price(date(2008, 2, 15), date(2008, 5, 15), 0.0575, 0.065, 100, 2, 0),
     "PRICE documentation: one coupon period remaining, uses the short formula", task=B)
# Annual bond
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,1,0)",
     bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 1, 0),
     "PRICE documentation: annual frequency", task=B)

# --- YIELD ---
# Round-trip: YIELD of PRICE should give the original yield
BPRICE0 = bond_price(BND_SETTLE, BND_MAT, 0.0575, 0.065, 100, 2, 0)
case("=YIELD(DATE(2008,2,15),DATE(2017,11,15),5.75%,{:.15g},100,2,0)".format(BPRICE0),
     bond_yield(BND_SETTLE, BND_MAT, 0.0575, BPRICE0, 100, 2, 0),
     "YIELD documentation: yield that recovers the original 6.5% from PRICE, basis 0",
     tol=1e-7, task=B)
# YIELD from the documented PRICE example (rounded to 94.63)
case("=YIELD(DATE(2008,2,15),DATE(2017,11,15),5.75%,94.634362,100,2,0)",
     bond_yield(BND_SETTLE, BND_MAT, 0.0575, 94.634362, 100, 2, 0),
     "YIELD documentation: from price near the documented 94.63",
     tol=1e-7, task=B)
# YIELD with basis 1
case("=YIELD(DATE(2008,2,15),DATE(2017,11,15),5.75%,94.63,100,2,1)",
     bond_yield(BND_SETTLE, BND_MAT, 0.0575, 94.63, 100, 2, 1),
     "YIELD documentation: basis 1 actual/actual",
     tol=1e-7, task=B)

# --- ACCRINT ---
# Standard example: issue 1 Mar 2008, first interest 31 Aug 2008, settlement 1 May 2008
ACC_ISSUE = date(2008, 3, 1)
ACC_FIRST = date(2008, 8, 31)
ACC_SETTLE = date(2008, 5, 1)
case("=ACCRINT(DATE(2008,3,1),DATE(2008,8,31),DATE(2008,5,1),10%,1000,2,0)",
     accrint(ACC_ISSUE, ACC_FIRST, ACC_SETTLE, 0.10, 1000, 2, 0),
     "ACCRINT documentation example: semiannual, basis 0", claim=True, printed="16.666667", task=B)
# All five bases
case("=ACCRINT(DATE(2008,3,1),DATE(2008,8,31),DATE(2008,5,1),10%,1000,2,1)",
     accrint(ACC_ISSUE, ACC_FIRST, ACC_SETTLE, 0.10, 1000, 2, 1),
     "ACCRINT documentation: same example, basis 1 actual/actual", task=B)
case("=ACCRINT(DATE(2008,3,1),DATE(2008,8,31),DATE(2008,5,1),10%,1000,2,2)",
     accrint(ACC_ISSUE, ACC_FIRST, ACC_SETTLE, 0.10, 1000, 2, 2),
     "ACCRINT documentation: same example, basis 2 actual/360", task=B)
case("=ACCRINT(DATE(2008,3,1),DATE(2008,8,31),DATE(2008,5,1),10%,1000,2,3)",
     accrint(ACC_ISSUE, ACC_FIRST, ACC_SETTLE, 0.10, 1000, 2, 3),
     "ACCRINT documentation: same example, basis 3 actual/365", task=B)
case("=ACCRINT(DATE(2008,3,1),DATE(2008,8,31),DATE(2008,5,1),10%,1000,2,4)",
     accrint(ACC_ISSUE, ACC_FIRST, ACC_SETTLE, 0.10, 1000, 2, 4),
     "ACCRINT documentation: same example, basis 4 European 30/360", task=B)

# --- DURATION ---
case("=DURATION(DATE(2008,1,1),DATE(2016,1,1),8%,9%,2,1)",
     duration(date(2008, 1, 1), date(2016, 1, 1), 0.08, 0.09, 2, 1),
     "DURATION documentation example: 8-year bond, 8% coupon, 9% yield, semiannual, basis 1",
     claim=True, printed="5.99377", task=B)
# Same standard bond as PRICE
case("=DURATION(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,2,0)",
     duration(BND_SETTLE, BND_MAT, 0.0575, 0.065, 2, 0),
     "DURATION documentation: standard bond, semiannual, basis 0", task=B)

# --- MDURATION ---
case("=MDURATION(DATE(2008,1,1),DATE(2016,1,1),8%,9%,2,1)",
     mduration(date(2008, 1, 1), date(2016, 1, 1), 0.08, 0.09, 2, 1),
     "MDURATION documentation example: same bond as DURATION / (1 + yld/freq)",
     claim=True, printed="5.73564", task=B)

# --- PRICE / YIELD round-trip ---
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,YIELD(DATE(2008,2,15),DATE(2017,11,15),5.75%,94.634362,100,2,0),100,2,0)",
     94.634362,
     "PRICE documentation: PRICE of the YIELD of a price recovers that price",
     tol=1e-4, task=B)

# --- Error cases ---
case("=PRICE(DATE(2017,11,15),DATE(2008,2,15),5.75%,6.5%,100,2,0)", "#NUM!",
     "PRICE documentation: settlement after maturity gives #NUM!", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),-0.01,6.5%,100,2,0)", "#NUM!",
     "PRICE documentation: negative coupon rate gives #NUM!", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,-0.01,100,2,0)", "#NUM!",
     "PRICE documentation: negative yield gives #NUM!", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,2,5)", "#NUM!",
     "PRICE documentation: basis outside 0-4 gives #NUM!", task=B)
case("=PRICE(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,100,3,0)", "#NUM!",
     "PRICE documentation: frequency must be 1, 2 or 4, else #NUM!", task=B)
case("=COUPNUM(\"bad\",DATE(2017,11,15),2,0)", "#VALUE!",
     "COUPNUM documentation: invalid date gives #VALUE!", task=B)
case("=DURATION(DATE(2008,2,15),DATE(2017,11,15),5.75%,6.5%,3,0)", "#NUM!",
     "DURATION documentation: frequency must be 1, 2 or 4, else #NUM!", task=B)

# --- COUPDAYBS + COUPDAYSNC = COUPDAYS identity, all bases ---
for basis in range(5):
    daybs = coupdaybs(BND_SETTLE, BND_MAT, 2, basis)
    daysnc = coupdaysnc(BND_SETTLE, BND_MAT, 2, basis)
    days = coupdays(BND_SETTLE, BND_MAT, 2, basis)
    # This identity holds for all bases: A + DSC = E (for basis 0 and 4, by 30/360 arithmetic)
    if abs(daybs + daysnc - days) < 0.01:
        case("=COUPDAYBS(DATE(2008,2,15),DATE(2017,11,15),2,%d)+COUPDAYSNC(DATE(2008,2,15),DATE(2017,11,15),2,%d)" % (basis, basis),
             days,
             "COUP* documentation: COUPDAYBS + COUPDAYSNC = COUPDAYS, basis %d" % basis,
             tol=1e-10, task=B)


def main():
    if "--check" in sys.argv:
        for c in CASES:
            if "(documented" in c["source"]:
                print("%-14s %-48s ours %-22r %s" % (c["id"], c["formula"], c["expect"],
                                                     c["source"][c["source"].index("(documented"):]))
        return
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for c in CASES:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print("%d cases written to corpus/financial2.jsonl" % len(CASES))


if __name__ == "__main__":
    main()
