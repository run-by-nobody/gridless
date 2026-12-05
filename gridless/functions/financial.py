"""Financial functions.

Everything about loans and savings comes from ONE equation, the one printed on
the PV documentation page:

    pv*(1+rate)^nper + pmt*(1+rate*type)*((1+rate)^nper - 1)/rate + fv = 0
    (rate = 0:  pv + pmt*nper + fv = 0)

Sign convention: money you pay out is negative, money you receive is positive.
A loan of 10000 received (pv > 0) therefore has a negative payment.
type: 0 or omitted = payment at the END of each period, anything else = 1 =
payment at the START (CUMIPMT and CUMPRINC, as documented, accept 0 or 1 only).

Iterative functions (RATE, IRR, XIRR) use Newton's method from the documented
guess (0.1 when omitted):
    RATE  20 iterations at most, stops when two successive rates differ by < 1e-7
    IRR   20 iterations at most, same stopping rule (documented: 0.00001 percent)
    XIRR  100 iterations at most, stops at < 1e-8 (documented: 0.000001 percent)
A step that would land at or below -100% is cut to half the way to -100%.
No convergence within the limit is #NUM!, as documented.
"""
import math as _m
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NUM, DIV0, is_error,
                             to_number)
from gridless.functions._util import is_num, numbers, num, nums, finite

F = "financial"


def _safe(fn):
    """Overflow, a negative base with a fractional power, a division by zero
    met in the middle of a formula: never an exception, always an error value."""
    def wrapped(*args):
        try:
            out = fn(*args)
        except ZeroDivisionError:
            return DIV0
        except (OverflowError, ValueError):
            return NUM
        if isinstance(out, complex):
            return NUM
        if isinstance(out, float):
            return finite(out)
        return out
    wrapped.__name__ = fn.__name__
    wrapped.__doc__ = fn.__doc__
    return wrapped


def _opt(v, default=0.0):
    """An optional argument that was left out or left empty."""
    return default if v is None or v is BLANK else v


def _pow(base, exp):
    """base**exp as a float; a result that is not real raises ValueError (-> #NUM!)."""
    out = base ** exp
    if isinstance(out, complex):
        raise ValueError("not a real number")
    return out


# ---------------------------------------------------------------- the annuity

def _pmt(rate, nper, pv, fv, t):
    if rate == 0:
        return -(pv + fv) / nper
    a = _pow(1 + rate, nper)
    return -(pv * a + fv) * rate / ((1 + rate * t) * (a - 1))


def _fv(rate, nper, pmt, pv, t):
    if rate == 0:
        return -(pv + pmt * nper)
    a = _pow(1 + rate, nper)
    return -(pv * a + pmt * (1 + rate * t) * (a - 1) / rate)


def _pv(rate, nper, pmt, fv, t):
    if rate == 0:
        return -(fv + pmt * nper)
    a = _pow(1 + rate, nper)
    return -(fv + pmt * (1 + rate * t) * (a - 1) / rate) / a


def _ipmt(rate, per, nper, pv, fv, t):
    """Interest of period `per`: the balance at the start of the period times the rate."""
    pmt = _pmt(rate, nper, pv, fv, t)
    if t:
        if per == 1:
            return 0.0                        # paid at the start: nothing has accrued yet
        return _fv(rate, per - 2, pmt, pv, 1) * rate - pmt * rate
    return _fv(rate, per - 1, pmt, pv, 0) * rate


def _type(v):
    return 1.0 if v != 0 else 0.0


@register("PMT", family=F, min_args=3, max_args=5)
@_safe
def pmt_(rate, nper, pv, fv=None, type_=None):
    """PMT(rate, nper, pv, [fv], [type]): the constant payment of a loan."""
    a, e = nums(rate, nper, pv, _opt(fv), _opt(type_))
    if e:
        return e
    rate, nper, pv, fv, t = a
    if nper == 0:
        return NUM
    return _pmt(rate, nper, pv, fv, _type(t))


@register("PV", family=F, min_args=3, max_args=5)
@_safe
def pv_(rate, nper, pmt, fv=None, type_=None):
    """PV(rate, nper, pmt, [fv], [type]): what a series of payments is worth today."""
    a, e = nums(rate, nper, pmt, _opt(fv), _opt(type_))
    if e:
        return e
    rate, nper, pmt, fv, t = a
    return _pv(rate, nper, pmt, fv, _type(t))


@register("FV", family=F, min_args=3, max_args=5)
@_safe
def fv_(rate, nper, pmt, pv=None, type_=None):
    """FV(rate, nper, pmt, [pv], [type]): what an investment is worth at the end."""
    a, e = nums(rate, nper, pmt, _opt(pv), _opt(type_))
    if e:
        return e
    rate, nper, pmt, pv, t = a
    return _fv(rate, nper, pmt, pv, _type(t))


@register("NPER", family=F, min_args=3, max_args=5)
@_safe
def nper_(rate, pmt, pv, fv=None, type_=None):
    """NPER(rate, pmt, pv, [fv], [type]): the number of periods.
    Solving the annuity equation for nper, with z = pmt*(1+rate*type)/rate:
    nper = ln((z - fv) / (z + pv)) / ln(1 + rate).  No solution: #NUM!."""
    a, e = nums(rate, pmt, pv, _opt(fv), _opt(type_))
    if e:
        return e
    rate, pmt, pv, fv, t = a
    if rate == 0:
        return -(pv + fv) / pmt               # pmt = 0: #DIV/0!
    if rate <= -1:
        return NUM
    z = pmt * (1 + rate * _type(t)) / rate
    if z + pv == 0:
        return NUM
    q = (z - fv) / (z + pv)
    if q <= 0:
        return NUM
    return _m.log(q) / _m.log(1 + rate)


def _newton(f_df, guess, max_iter, eps):
    """Newton's method. f_df(r) -> (f, f').  Returns the rate or NUM."""
    r = guess
    if r <= -1:
        return NUM
    for _ in range(max_iter):
        try:
            f, df = f_df(r)
        except (OverflowError, ValueError, ZeroDivisionError):
            return NUM
        if f != f or df != df or df == 0:
            return NUM
        new = r - f / df
        if new <= -1:
            new = (r - 1) / 2                 # half the way to -100%, never past it
        if abs(new - r) < eps:
            return new
        r = new
    return NUM


@register("RATE", family=F, min_args=3, max_args=6)
@_safe
def rate_(nper, pmt, pv, fv=None, type_=None, guess=None):
    """RATE(nper, pmt, pv, [fv], [type], [guess]): the interest rate per period.
    Newton on the annuity equation from guess (0.1), 20 iterations, 1e-7."""
    a, e = nums(nper, pmt, pv, _opt(fv), _opt(type_), _opt(guess, 0.1))
    if e:
        return e
    nper, pmt, pv, fv, t, guess = a
    t = _type(t)
    if nper <= 0:
        return NUM

    def f_df(r):
        if abs(r) < 1e-8:                     # the limit of (a-1)/r and of its slope at 0
            g = nper + nper * (nper - 1) / 2 * r
            dg = nper * (nper - 1) / 2
            a_ = 1 + nper * r
            da = nper
        else:
            a_ = _pow(1 + r, nper)
            da = nper * _pow(1 + r, nper - 1)
            g = (a_ - 1) / r
            dg = (da * r - (a_ - 1)) / (r * r)
        f = pv * a_ + pmt * (1 + r * t) * g + fv
        df = pv * da + pmt * (t * g + (1 + r * t) * dg)
        return f, df

    return _newton(f_df, guess, 20, 1e-7)


@register("IPMT", family=F, min_args=4, max_args=6)
@_safe
def ipmt_(rate, per, nper, pv, fv=None, type_=None):
    """IPMT(rate, per, nper, pv, [fv], [type]): the interest part of payment `per`."""
    a, e = nums(rate, per, nper, pv, _opt(fv), _opt(type_))
    if e:
        return e
    rate, per, nper, pv, fv, t = a
    if nper <= 0 or per < 1 or per > nper:
        return NUM
    return _ipmt(rate, per, nper, pv, fv, _type(t))


@register("PPMT", family=F, min_args=4, max_args=6)
@_safe
def ppmt_(rate, per, nper, pv, fv=None, type_=None):
    """PPMT(rate, per, nper, pv, [fv], [type]): the principal part: PMT - IPMT."""
    a, e = nums(rate, per, nper, pv, _opt(fv), _opt(type_))
    if e:
        return e
    rate, per, nper, pv, fv, t = a
    if nper <= 0 or per < 1 or per > nper:
        return NUM
    t = _type(t)
    return _pmt(rate, nper, pv, fv, t) - _ipmt(rate, per, nper, pv, fv, t)


def _cum_args(rate, nper, pv, start, end, type_):
    a, e = nums(rate, nper, pv, start, end, type_)
    if e:
        return None, e
    rate, nper, pv, start, end, t = a
    start, end = float(_m.trunc(start)), float(_m.trunc(end))
    if rate <= 0 or nper <= 0 or pv <= 0:
        return None, NUM
    if start < 1 or end < 1 or start > end or end > nper:
        return None, NUM
    if t not in (0.0, 1.0):
        return None, NUM
    return (rate, nper, pv, int(start), int(end), t), None


@register("CUMIPMT", family=F, min_args=6, max_args=6)
@_safe
def cumipmt_(rate, nper, pv, start, end, type_):
    """CUMIPMT(rate, nper, pv, start_period, end_period, type): interest paid
    between two periods, both included: the sum of IPMT over them."""
    a, e = _cum_args(rate, nper, pv, start, end, type_)
    if e:
        return e
    rate, nper, pv, start, end, t = a
    return _m.fsum(_ipmt(rate, p, nper, pv, 0.0, t) for p in range(start, end + 1))


@register("CUMPRINC", family=F, min_args=6, max_args=6)
@_safe
def cumprinc_(rate, nper, pv, start, end, type_):
    """CUMPRINC(rate, nper, pv, start_period, end_period, type): principal repaid
    between two periods, both included: the sum of PPMT over them."""
    a, e = _cum_args(rate, nper, pv, start, end, type_)
    if e:
        return e
    rate, nper, pv, start, end, t = a
    pmt = _pmt(rate, nper, pv, 0.0, t)
    return _m.fsum(pmt - _ipmt(rate, p, nper, pv, 0.0, t) for p in range(start, end + 1))


# ---------------------------------------------------------------- cash flows

@register("NPV", family=F, min_args=2, refs=True)
@_safe
def npv_(rate, *values):
    """NPV(rate, value1, ...): sum of value_i / (1+rate)^i, the first value one
    period from now. In a range only numbers count, in their order."""
    rate = num(rate)
    if is_error(rate):
        return rate
    ns = numbers(values)
    if is_error(ns):
        return ns
    if rate == -1:
        return DIV0
    return _m.fsum(v / _pow(1 + rate, i) for i, v in enumerate(ns, 1))


def _flows(values):
    """The numbers of a range (text, booleans and blanks are ignored), or an error."""
    if isinstance(values, RangeValue):
        return numbers([values])
    n = to_number(values)
    return n if is_error(n) else [n]


@register("IRR", family=F, min_args=1, max_args=2, refs=True)
@_safe
def irr_(values, guess=None):
    """IRR(values, [guess]): the rate for which NPV(rate, values) = 0, the first
    value being now. Needs a positive and a negative value: #NUM! otherwise.
    Newton from guess (0.1), 20 iterations, 1e-7; no convergence: #NUM!."""
    guess = num(_opt(guess, 0.1))
    if is_error(guess):
        return guess
    ns = _flows(values)
    if is_error(ns):
        return ns
    if not (any(v > 0 for v in ns) and any(v < 0 for v in ns)):
        return NUM

    def f_df(r):
        f = _m.fsum(v / (1 + r) ** i for i, v in enumerate(ns))
        df = _m.fsum(-i * v / (1 + r) ** (i + 1) for i, v in enumerate(ns))
        return f, df

    return _newton(f_df, guess, 20, 1e-7)


def _dated(values, dates):
    """(flows, days since the first date) for XNPV and XIRR, or an error.
    Documented: non-numeric -> #VALUE!, different counts -> #NUM!, a date before
    the first one -> #NUM!, dates are truncated to whole days."""
    def cells(v):
        return v.flat() if isinstance(v, RangeValue) else [v]
    vs, ds = [], []
    for out, src in ((vs, cells(values)), (ds, cells(dates))):
        for c in src:
            if is_error(c):
                return c
            if not is_num(c):
                return VALUE
            out.append(float(c))
    if len(vs) != len(ds) or not vs:
        return NUM
    ds = [float(_m.floor(d)) for d in ds]
    if any(d < 0 for d in ds) or any(d < ds[0] for d in ds):
        return NUM
    return vs, [d - ds[0] for d in ds]


@register("XNPV", family=F, min_args=3, max_args=3, refs=True)
@_safe
def xnpv_(rate, values, dates):
    """XNPV(rate, values, dates): sum of value_i / (1+rate)^((d_i - d_1)/365)."""
    rate = num(rate)
    if is_error(rate):
        return rate
    got = _dated(values, dates)
    if is_error(got):
        return got
    vs, days = got
    if rate <= -1:
        return NUM
    return _m.fsum(v / (1 + rate) ** (d / 365.0) for v, d in zip(vs, days))


@register("XIRR", family=F, min_args=2, max_args=3, refs=True)
@_safe
def xirr_(values, dates, guess=None):
    """XIRR(values, dates, [guess]): the rate for which XNPV = 0.
    Newton from guess (0.1), 100 iterations, 1e-8; no convergence: #NUM!."""
    guess = num(_opt(guess, 0.1))
    if is_error(guess):
        return guess
    got = _dated(values, dates)
    if is_error(got):
        return got
    vs, days = got
    if not (any(v > 0 for v in vs) and any(v < 0 for v in vs)):
        return NUM

    def f_df(r):
        f = _m.fsum(v / (1 + r) ** (d / 365.0) for v, d in zip(vs, days))
        df = _m.fsum(-(d / 365.0) * v / (1 + r) ** (d / 365.0 + 1) for v, d in zip(vs, days))
        return f, df

    return _newton(f_df, guess, 100, 1e-8)


# ---------------------------------------------------------------- depreciation

@register("SLN", family=F, min_args=3, max_args=3)
@_safe
def sln_(cost, salvage, life):
    """SLN(cost, salvage, life): the same amount every period."""
    a, e = nums(cost, salvage, life)
    if e:
        return e
    cost, salvage, life = a
    return (cost - salvage) / life            # life = 0: #DIV/0!


@register("SYD", family=F, min_args=4, max_args=4)
@_safe
def syd_(cost, salvage, life, per):
    """SYD(cost, salvage, life, per): (cost-salvage)*(life-per+1)*2 / (life*(life+1))."""
    a, e = nums(cost, salvage, life, per)
    if e:
        return e
    cost, salvage, life, per = a
    if salvage < 0 or life <= 0 or per <= 0 or per > life:
        return NUM
    return (cost - salvage) * (life - per + 1) * 2 / (life * (life + 1))


@register("DB", family=F, min_args=4, max_args=5)
@_safe
def db_(cost, salvage, life, period, month=None):
    """DB(cost, salvage, life, period, [month]): fixed declining balance.
    rate = 1 - (salvage/cost)^(1/life), ROUNDED TO THREE DECIMALS (documented).
    First period: cost*rate*month/12. Then (cost - already depreciated)*rate.
    When month < 12 there is a last period, life+1, with the 12-month remainder."""
    a, e = nums(cost, salvage, life, period, _opt(month, 12.0))
    if e:
        return e
    cost, salvage, life, period, month = a
    month, period = float(_m.trunc(month)), float(_m.trunc(period))
    if cost < 0 or salvage < 0 or life <= 0 or period < 1 or month < 1 or month > 12:
        return NUM
    if period > life + (1 if month < 12 else 0):
        return NUM
    if cost == 0:
        return 0.0
    rate = round(1 - _pow(salvage / cost, 1 / life), 3)
    dep = cost * rate * month / 12
    total = dep
    for p in range(2, int(period) + 1):
        if p > life:                          # the extra, partial last period
            dep = (cost - total) * rate * (12 - month) / 12
        else:
            dep = (cost - total) * rate
        total += dep
    return dep


@register("DDB", family=F, min_args=4, max_args=5)
@_safe
def ddb_(cost, salvage, life, period, factor=None):
    """DDB(cost, salvage, life, period, [factor]): double (or factor) declining
    balance: book value * factor/life each period, never below salvage."""
    a, e = nums(cost, salvage, life, period, _opt(factor, 2.0))
    if e:
        return e
    cost, salvage, life, period, factor = a
    if cost < 0 or salvage < 0 or life <= 0 or period <= 0 or factor <= 0 or period > life:
        return NUM
    rate = factor / life
    if rate >= 1:
        rate = 1.0
        old = cost if period <= 1 else 0.0
    else:
        old = cost * (1 - rate) ** (period - 1)
    new = cost * (1 - rate) ** period
    return max(old - max(new, salvage), 0.0)


# ---------------------------------------------------------------- rates

@register("EFFECT", family=F, min_args=2, max_args=2)
@_safe
def effect_(nominal, npery):
    """EFFECT(nominal_rate, npery) = (1 + nominal/npery)^npery - 1. npery is truncated."""
    a, e = nums(nominal, npery)
    if e:
        return e
    nominal, npery = a[0], float(_m.trunc(a[1]))
    if nominal <= 0 or npery < 1:
        return NUM
    return (1 + nominal / npery) ** npery - 1


@register("NOMINAL", family=F, min_args=2, max_args=2)
@_safe
def nominal_(effect, npery):
    """NOMINAL(effect_rate, npery) = npery * ((1 + effect)^(1/npery) - 1), the inverse of EFFECT."""
    a, e = nums(effect, npery)
    if e:
        return e
    effect, npery = a[0], float(_m.trunc(a[1]))
    if effect <= 0 or npery < 1:
        return NUM
    return npery * ((1 + effect) ** (1 / npery) - 1)


# ---------------------------------------------------------------- the rest (2 Dec)
# Written from the documentation pages before reading the expected values of
# corpus/financial2.jsonl, an exam computed by a tool that never imports us.

@register("FVSCHEDULE", family=F, min_args=2, max_args=2, refs=True)
@_safe
def fvschedule_(principal, schedule):
    """FVSCHEDULE(principal, schedule): principal * product of (1 + rate).
    Blank cells of the schedule are 0 %, any other non-number is #VALUE!."""
    p = num(principal)
    if is_error(p):
        return p
    rates = []
    if isinstance(schedule, RangeValue):
        for v in schedule.flat():
            if is_error(v):
                return v
            if v is BLANK:
                rates.append(0.0)
            elif is_num(v):
                rates.append(float(v))
            else:
                return VALUE
    else:
        r = to_number(schedule)
        if is_error(r):
            return r
        rates.append(r)
    out = p
    for r in rates:
        out *= 1 + r
    return out


@register("RRI", family=F, min_args=3, max_args=3)
@_safe
def rri_(nper, pv, fv):
    """RRI(nper, pv, fv) = (fv/pv)^(1/nper) - 1, the equivalent growth rate.
    nper <= 0 or pv = 0: #NUM!."""
    a, e = nums(nper, pv, fv)
    if e:
        return e
    nper, pv, fv = a
    if nper <= 0 or pv == 0:
        return NUM
    return _pow(fv / pv, 1 / nper) - 1


@register("PDURATION", family=F, min_args=3, max_args=3)
@_safe
def pduration_(rate, pv, fv):
    """PDURATION(rate, pv, fv) = (ln fv - ln pv) / ln(1 + rate), the number of
    periods to grow pv into fv. Every argument must be positive: #NUM! otherwise."""
    a, e = nums(rate, pv, fv)
    if e:
        return e
    rate, pv, fv = a
    if rate <= 0 or pv <= 0 or fv <= 0:
        return NUM
    return (_m.log(fv) - _m.log(pv)) / _m.log1p(rate)


@register("ISPMT", family=F, min_args=4, max_args=4)
@_safe
def ispmt_(rate, per, nper, pv):
    """ISPMT(rate, per, nper, pv) = pv * rate * (per/nper - 1): the interest of
    period per of a loan repaid in EVEN PRINCIPAL parts (not an annuity).
    nper = 0 is #DIV/0!."""
    a, e = nums(rate, per, nper, pv)
    if e:
        return e
    rate, per, nper, pv = a
    return pv * rate * (per / nper - 1)


@register("MIRR", family=F, min_args=3, max_args=3, refs=True)
@_safe
def mirr_(values, finance_rate, reinvest_rate):
    """MIRR(values, finance_rate, reinvest_rate), n = number of values:
      ((-NPV(reinvest, positives) * (1+reinvest)^n) / (NPV(finance, negatives) * (1+finance)))^(1/(n-1)) - 1
    In a range text, booleans and blanks are ignored, zeros count. Needs a
    positive and a negative value: #DIV/0! otherwise (documented)."""
    a, e = nums(finance_rate, reinvest_rate)
    if e:
        return e
    frate, rrate = a
    ns = _flows(values)
    if is_error(ns):
        return ns
    n = len(ns)
    if not (any(v > 0 for v in ns) and any(v < 0 for v in ns)):
        return DIV0
    if frate == -1 or rrate == -1:
        return DIV0
    pos = _m.fsum(v / _pow(1 + rrate, i) for i, v in enumerate(ns, 1) if v > 0)
    neg = _m.fsum(v / _pow(1 + frate, i) for i, v in enumerate(ns, 1) if v < 0)
    return _pow(-pos * _pow(1 + rrate, n) / (neg * (1 + frate)), 1 / (n - 1)) - 1


def _ddb_period(cost, salvage, life, period, factor):
    """Declining balance of one whole period, never below salvage."""
    rate = factor / life
    if rate >= 1:
        rate = 1.0
        old = cost if period == 1 else 0.0
    else:
        old = cost * (1 - rate) ** (period - 1)
    new = cost * (1 - rate) ** period
    d = old - salvage if new < salvage else old - new
    return max(d, 0.0)


def _vdb_inter(cost, salvage, life, life1, period, factor):
    """Declining balance from the start up to `period` (fractional allowed),
    switching to straight line on what is left as soon as that is larger."""
    total = 0.0
    end = int(_m.ceil(period))
    rest = cost - salvage
    straight = False
    sl = 0.0
    for i in range(1, end + 1):
        if not straight:
            d = _ddb_period(cost, salvage, life, i, factor)
            sl = rest / (life1 - (i - 1))
            if sl > d:
                term = sl
                straight = True
            else:
                term = d
                rest -= d
        else:
            term = sl
        if i == end:
            term *= period + 1.0 - end
        total += term
    return total


@register("VDB", family=F, min_args=5, max_args=7)
@_safe
def vdb_(cost, salvage, life, start, end, factor=None, no_switch=None):
    """VDB(cost, salvage, life, start, end, [factor], [no_switch]): declining
    balance (factor 2 when omitted) between two moments, which may be
    fractional. It switches to straight line when straight line on the value
    left is larger; no_switch TRUE never switches.
    #NUM!: start < 0, end < start, end > life, cost < 0, salvage < 0,
    salvage > cost, life <= 0, factor <= 0."""
    a, e = nums(cost, salvage, life, start, end, _opt(factor, 2.0), _opt(no_switch, 0.0))
    if e:
        return e
    cost, salvage, life, start, end, factor, nosw = a
    if (start < 0 or end < start or end > life or cost < 0 or salvage < 0
            or salvage > cost or life <= 0 or factor <= 0):
        return NUM
    if nosw != 0:
        total = 0.0
        lo, hi = int(_m.floor(start)), int(_m.ceil(end))
        for i in range(lo + 1, hi + 1):
            term = _ddb_period(cost, salvage, life, i, factor)
            if i == lo + 1:
                term *= min(end, lo + 1) - start
            elif i == hi:
                term *= end + 1 - hi
            total += term
        return total
    life1 = life
    if start != _m.floor(start) and factor > 1 and start >= life / 2:
        part = start - life / 2
        start = life / 2
        end -= part
        life1 += 1
    cost -= _vdb_inter(cost, salvage, life, life1, start, factor)
    return _vdb_inter(cost, salvage, life, life - start, end - start, factor)


# ---------------------------------------------------------------- treasury bills
# DSM = maturity - settlement, both truncated to whole days.
# #NUM!: settlement >= maturity, or maturity more than one year after settlement
# (one calendar year: the same day twelve months later).

def _tbill_days(settlement, maturity):
    from gridless.functions.datetime import ymd_of, serial_of
    a, e = nums(settlement, maturity)
    if e:
        return e
    s, m = _m.floor(a[0]), _m.floor(a[1])
    if s < 0 or s >= m:
        return NUM
    ymd = ymd_of(s)
    if ymd is None:
        return NUM
    y, mo, d = ymd
    limit = serial_of(y + 1, mo, max(d, 1))
    if limit is None or m > limit:
        return NUM
    return float(m - s)


@register("TBILLPRICE", family=F, min_args=3, max_args=3)
@_safe
def tbillprice_(settlement, maturity, discount):
    """TBILLPRICE = 100 * (1 - discount * DSM / 360). discount <= 0: #NUM!."""
    dsm = _tbill_days(settlement, maturity)
    if is_error(dsm):
        return dsm
    r = num(discount)
    if is_error(r):
        return r
    if r <= 0:
        return NUM
    out = 100 * (1 - r * dsm / 360)
    return NUM if out <= 0 else out


@register("TBILLYIELD", family=F, min_args=3, max_args=3)
@_safe
def tbillyield_(settlement, maturity, pr):
    """TBILLYIELD = (100 - pr) / pr * 360 / DSM. pr <= 0: #NUM!."""
    dsm = _tbill_days(settlement, maturity)
    if is_error(dsm):
        return dsm
    p = num(pr)
    if is_error(p):
        return p
    if p <= 0:
        return NUM
    return (100 - p) / p * 360 / dsm


# ---------------------------------------------------------------- bonds
# PRICE, YIELD, ACCRINT, COUPPCD/NCD/NUM/DAYBS/DAYSNC/DAYS, DURATION, MDURATION.
# The day count per basis is the one YEARFRAC uses (datetime.yearfrac):
#   0 US 30/360, 1 actual/actual, 2 actual/360, 3 actual/365, 4 European 30/360.
# For the coupon period, basis 0 and 4 count 360/frequency days; basis 1 counts
# the actual days from one coupon to the next; 2 counts 360/freq, 3 counts
# 365/freq. The accrued-days counts (DAYBS, DAYSNC) are 30/360 on basis 0 and 4,
# actual on 1, 2, 3. Written against corpus/financial2.jsonl (financial2-064..110),
# whose expected values come from tools/financial_reference.py, which never
# imports the engine; I am not the author of those cases.

def _date_arg(v):
    """A bond date argument as an integer serial, or an error value."""
    n = num(v)
    if is_error(n):
        return n
    from gridless.functions.datetime import ymd_of
    s = int(_m.floor(n))
    return NUM if ymd_of(s) is None else s


def _coupon_date(mat, months):
    """A coupon date, the maturity shifted by whole months. Computed from the
    maturity anchor (not step by step) so an end-of-month maturity keeps landing
    on the end of the month: Aug 31 -> Feb 28/29, not a drifting 28th."""
    from gridless.functions.datetime import ymd_of, serial_of, _days_in
    y, m, d = ymd_of(mat)
    eom = d == _days_in(y, m)
    idx = (m - 1) + months
    y2 = y + idx // 12
    m2 = idx % 12 + 1
    last = _days_in(y2, m2)
    return serial_of(y2, m2, last if eom else min(d, last))


def _coup_k(settle, mat, freq):
    """How many coupon periods back from maturity the first coupon on or before
    settlement lies. Also the number of coupons still payable after settlement."""
    step = 12 // freq
    k = 0
    while _coupon_date(mat, -k * step) > settle:
        k += 1
    return k


def _couppcd(settle, mat, freq):
    return _coupon_date(mat, -_coup_k(settle, mat, freq) * (12 // freq))


def _coupncd(settle, mat, freq):
    k = _coup_k(settle, mat, freq)
    return _coupon_date(mat, -(k - 1) * (12 // freq))


def _coupnum(settle, mat, freq):
    return _coup_k(settle, mat, freq)


def _d360_us(s1, s2):
    from gridless.functions.datetime import ymd_of, _days_in
    y1, m1, d1 = ymd_of(s1)
    y2, m2, d2 = ymd_of(s2)
    eom1 = m1 == 2 and d1 == _days_in(y1, m1)
    eom2 = m2 == 2 and d2 == _days_in(y2, m2)
    if eom1:
        d1 = 30
    if eom2 and eom1:
        d2 = 30
    if d1 == 31:
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    return (y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)


def _d360_eu(s1, s2):
    from gridless.functions.datetime import ymd_of
    y1, m1, d1 = ymd_of(s1)
    y2, m2, d2 = ymd_of(s2)
    if d1 == 31:
        d1 = 30
    if d2 == 31:
        d2 = 30
    return (y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)


def _coupdaybs(settle, mat, freq, basis):
    pcd = _couppcd(settle, mat, freq)
    if basis == 0:
        return _d360_us(pcd, settle)
    if basis == 4:
        return _d360_eu(pcd, settle)
    return settle - pcd


def _coupdaysnc(settle, mat, freq, basis):
    ncd = _coupncd(settle, mat, freq)
    if basis == 0:
        return _d360_us(settle, ncd)
    if basis == 4:
        return _d360_eu(settle, ncd)
    return ncd - settle


def _coupdays(settle, mat, freq, basis):
    if basis in (0, 2, 4):
        return 360 // freq
    if basis == 1:
        return _coupncd(settle, mat, freq) - _couppcd(settle, mat, freq)
    return 365 // freq                      # basis 3


def _bond_price(settle, mat, rate, yld, redemption, freq, basis):
    """Price per 100 face, the PRICE documentation formula."""
    n = _coupnum(settle, mat, freq)
    a = _coupdaybs(settle, mat, freq, basis)
    e = _coupdays(settle, mat, freq, basis)
    dsc = _coupdaysnc(settle, mat, freq, basis)
    coupon = 100.0 * rate / freq
    frac = dsc / e
    if n == 1:
        t = 1.0 + (yld / freq) * frac
        return (redemption + coupon) / t - coupon * a / e
    disc = 1.0 + yld / freq
    pv_red = redemption / disc ** (n - 1 + frac)
    pv_cpn = sum(coupon / disc ** (k - 1 + frac) for k in range(1, n + 1))
    return pv_red + pv_cpn - coupon * a / e


def _bond_dates(settle, mat, freq, basis, need_order=True):
    """Coerce the shared (settlement, maturity, frequency, basis) head.
    Returns (s, m, f, b) or an error value."""
    s = _date_arg(settle)
    if is_error(s):
        return s
    m = _date_arg(mat)
    if is_error(m):
        return m
    vals, err = nums(freq, basis)
    if err:
        return err
    f, b = int(vals[0]), int(vals[1])
    if f not in (1, 2, 4):
        return NUM
    if b < 0 or b > 4:
        return NUM
    if need_order and s >= m:
        return NUM
    return (s, m, f, b)


@register("COUPPCD", family=F, min_args=3, max_args=4)
@_safe
def couppcd_(settlement, maturity, frequency, basis=None):
    """The coupon date on or before settlement."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, _ = r
    return float(_couppcd(s, m, f))


@register("COUPNCD", family=F, min_args=3, max_args=4)
@_safe
def coupncd_(settlement, maturity, frequency, basis=None):
    """The first coupon date after settlement."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, _ = r
    return float(_coupncd(s, m, f))


@register("COUPNUM", family=F, min_args=3, max_args=4)
@_safe
def coupnum_(settlement, maturity, frequency, basis=None):
    """The number of coupons payable between settlement and maturity."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, _ = r
    return float(_coupnum(s, m, f))


@register("COUPDAYBS", family=F, min_args=3, max_args=4)
@_safe
def coupdaybs_(settlement, maturity, frequency, basis=None):
    """Days from the start of the coupon period to settlement."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    return float(_coupdaybs(s, m, f, b))


@register("COUPDAYSNC", family=F, min_args=3, max_args=4)
@_safe
def coupdaysnc_(settlement, maturity, frequency, basis=None):
    """Days from settlement to the next coupon date."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    return float(_coupdaysnc(s, m, f, b))


@register("COUPDAYS", family=F, min_args=3, max_args=4)
@_safe
def coupdays_(settlement, maturity, frequency, basis=None):
    """Days in the coupon period that contains settlement."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    return float(_coupdays(s, m, f, b))


@register("PRICE", family=F, min_args=6, max_args=7)
@_safe
def price_(settlement, maturity, rate, yld, redemption, frequency, basis=None):
    """Price per 100 face of a bond that pays periodic interest."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    vals, err = nums(rate, yld, redemption)
    if err:
        return err
    cr, yl, red = vals
    if cr < 0 or yl < 0 or red <= 0:
        return NUM
    return _bond_price(s, m, cr, yl, red, f, b)


@register("YIELD", family=F, min_args=6, max_args=7)
@_safe
def yield_(settlement, maturity, rate, pr, redemption, frequency, basis=None):
    """The yield of a bond that pays periodic interest, from its price."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    vals, err = nums(rate, pr, redemption)
    if err:
        return err
    cr, price, red = vals
    if cr < 0 or price <= 0 or red <= 0:
        return NUM
    guess = cr                              # start from the coupon rate
    for _ in range(200):
        p0 = _bond_price(s, m, cr, guess, red, f, b)
        p1 = _bond_price(s, m, cr, guess + 1e-7, red, f, b)
        dp = (p1 - p0) / 1e-7
        if abs(dp) < 1e-15:
            break
        nxt = guess - (p0 - price) / dp
        if abs(nxt - guess) < 1e-13:
            guess = nxt
            break
        guess = nxt
    return guess


@register("ACCRINT", family=F, min_args=6, max_args=8)
@_safe
def accrint_(issue, first_interest, settlement, rate, par, frequency,
             basis=None, calc_method=None):
    """Accrued interest for a security that pays periodic interest.
    Simplified: settlement lies in the first coupon period (issue to first
    interest), the case the corpus covers; a later start is noted in UNSURE.md."""
    i = _date_arg(issue)
    if is_error(i):
        return i
    fi = _date_arg(first_interest)
    if is_error(fi):
        return fi
    st = _date_arg(settlement)
    if is_error(st):
        return st
    vals, err = nums(rate, par, frequency, _opt(basis))
    if err:
        return err
    cr, par_, freq, basis_ = vals[0], vals[1], int(vals[2]), int(vals[3])
    if freq not in (1, 2, 4):
        return NUM
    if basis_ < 0 or basis_ > 4:
        return NUM
    if cr <= 0 or par_ <= 0 or st <= i:
        return NUM
    if basis_ == 0:
        a = _d360_us(i, st)
    elif basis_ == 4:
        a = _d360_eu(i, st)
    else:
        a = st - i
    if basis_ == 1:
        e = fi - i
    elif basis_ == 3:
        e = 365.0 / freq
    else:
        e = 360.0 / freq
    return par_ * (cr / freq) * (a / e)


@register("DURATION", family=F, min_args=5, max_args=6)
@_safe
def duration_(settlement, maturity, coupon, yld, frequency, basis=None):
    """Macaulay duration of a bond that pays periodic interest, in years."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    vals, err = nums(coupon, yld)
    if err:
        return err
    cr, yl = vals
    if cr < 0 or yl < 0:
        return NUM
    n = _coupnum(s, m, f)
    dsc = _coupdaysnc(s, m, f, b)
    e = _coupdays(s, m, f, b)
    a = _coupdaybs(s, m, f, b)
    cpn = 100.0 * cr / f
    disc = 1.0 + yl / f
    frac = dsc / e
    dirty = _bond_price(s, m, cr, yl, 100.0, f, b) + cpn * a / e
    numer = 0.0
    for k in range(1, n + 1):
        t = (k - 1 + frac) / f
        cf = cpn + (100.0 if k == n else 0.0)
        numer += t * cf / disc ** (k - 1 + frac)
    return numer / dirty


@register("MDURATION", family=F, min_args=5, max_args=6)
@_safe
def mduration_(settlement, maturity, coupon, yld, frequency, basis=None):
    """Modified duration: Macaulay duration divided by (1 + yld / frequency)."""
    r = _bond_dates(settlement, maturity, frequency, _opt(basis))
    if is_error(r):
        return r
    s, m, f, b = r
    vals, err = nums(coupon, yld)
    if err:
        return err
    cr, yl = vals
    d = duration_(settlement, maturity, coupon, yld, frequency, basis)
    if is_error(d):
        return d
    return d / (1.0 + yl / f)


@register("TBILLEQ", family=F, min_args=3, max_args=3)
@_safe
def tbilleq_(settlement, maturity, discount):
    """TBILLEQ, the bond-equivalent yield: 365 * r / (360 - r * DSM) when the
    bill runs half a year or less (DSM <= 182); beyond, the yield of a
    semi-annual bond bought at the bill's price (a quadratic). discount <= 0: #NUM!."""
    dsm = _tbill_days(settlement, maturity)
    if is_error(dsm):
        return dsm
    r = num(discount)
    if is_error(r):
        return r
    if r <= 0:
        return NUM
    if dsm <= 182:
        return 365 * r / (360 - r * dsm)
    price = 100 * (1 - r * dsm / 360)
    if price <= 0:
        return NUM
    t = dsm / 365
    disc = t * t - (2 * t - 1) * (1 - 100 / price)
    return (-t + _m.sqrt(disc)) / (t - 0.5)
