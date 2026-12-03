"""Date and time on the 1900 serial system (decision dc_44102d0fc6a0).

1 = 1 Jan 1900. Serial 60 is the 29 Feb 1900 that never existed and is kept:
59 = 28 Feb 1900, 60 = 29 Feb 1900, 61 = 1 Mar 1900. Serial 0 reads as
"0 Jan 1900". Time is the fraction of the day. The last date is 31 Dec 9999
(2958465).
"""
import datetime as _dt
import math as _m
import re
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NUM, is_error,
                             to_number)
from gridless.functions._util import scalar, num, nums, is_num

F = "datetime"
MAX_SERIAL = 2958465
_E30 = _dt.date(1899, 12, 30)
_E31 = _dt.date(1899, 12, 31)


def serial_of(y, m, d):
    """Serial of year y, month m (any integer, it overflows), day d (same)."""
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    if y < 1900 or y > 9999:
        return None
    first = _dt.date(y, m, 1)
    base = (first - _E31).days if (y, m) <= (1900, 2) else (first - _E30).days
    s = base + d - 1
    return s if 0 <= s <= MAX_SERIAL else None


def ymd_of(serial):
    """(year, month, day) of a serial, phantom day included; None outside."""
    n = int(_m.floor(serial))
    if n < 0 or n > MAX_SERIAL:
        return None
    if n == 60:
        return (1900, 2, 29)
    if n == 0:
        return (1900, 1, 0)
    d = (_E31 if n < 60 else _E30) + _dt.timedelta(days=n)
    return (d.year, d.month, d.day)


def _days_in(y, m):
    if (y, m) == (1900, 2):
        return 29
    return (_dt.date(y + (m == 12), m % 12 + 1, 1) - _dt.timedelta(days=1)).day


_ISO = re.compile(r"\s*(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?\s*\Z")
_US = re.compile(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*\Z")


def parse_date(text):
    """Text as a serial: 2024-01-31, 2024-01-31 13:30, or 1/31/2024 (m/d/y)."""
    mt = _ISO.match(text)
    if mt:
        y, mo, d = int(mt.group(1)), int(mt.group(2)), int(mt.group(3))
        frac = 0.0
        if mt.group(4):
            frac = (int(mt.group(4)) * 3600 + int(mt.group(5)) * 60 + int(mt.group(6) or 0)) / 86400
    else:
        mt = _US.match(text)
        if not mt:
            return VALUE
        mo, d, y, frac = int(mt.group(1)), int(mt.group(2)), int(mt.group(3)), 0.0
    if not (1 <= mo <= 12) or y < 1900 or d < 1 or d > _days_in(y, mo):
        return VALUE
    return serial_of(y, mo, d) + frac


def _serial(v):
    """A date argument: a number, or text written as a date. Negative: #NUM!."""
    v = scalar(v)
    if is_error(v):
        return v
    if isinstance(v, str):
        n = to_number(v)
        if is_error(n):
            n = parse_date(v)
            if is_error(n):
                return n
    else:
        n = to_number(v)
    if n < 0 or n >= MAX_SERIAL + 1:
        return NUM
    return n


@register("DATE", family=F, min_args=3, max_args=3)
def date(y, m, d):
    ns, err = nums(y, m, d)
    if err:
        return err
    y, m, d = (int(_m.floor(n)) for n in ns)
    if y < 0 or y > 9999:
        return NUM
    if y < 1900:
        y += 1900                      # DATE(124,1,1) is 2024
    s = serial_of(y, m, d)
    return NUM if s is None else float(s)


def _part(i):
    def f(v):
        s = _serial(v)
        if is_error(s):
            return s
        return float(ymd_of(s)[i])
    return f


register("YEAR", family=F, min_args=1, max_args=1)(_part(0))
register("MONTH", family=F, min_args=1, max_args=1)(_part(1))
register("DAY", family=F, min_args=1, max_args=1)(_part(2))


def _seconds(v):
    s = _serial(v)
    if is_error(s):
        return s
    return int(round((s - _m.floor(s)) * 86400)) % 86400


@register("HOUR", family=F, min_args=1, max_args=1)
def hour(v):
    s = _seconds(v)
    return s if is_error(s) else float(s // 3600)


@register("MINUTE", family=F, min_args=1, max_args=1)
def minute(v):
    s = _seconds(v)
    return s if is_error(s) else float(s % 3600 // 60)


@register("SECOND", family=F, min_args=1, max_args=1)
def second(v):
    s = _seconds(v)
    return s if is_error(s) else float(s % 60)


@register("TIME", family=F, min_args=3, max_args=3)
def time(h, m, s):
    ns, err = nums(h, m, s)
    if err:
        return err
    h, m, s = (int(n) for n in ns)
    if max(h, m, s) > 32767:
        return NUM
    total = h * 3600 + m * 60 + s
    if total < 0:
        return NUM
    return (total % 86400) / 86400


def _add_months(v, months, end):
    s, k = _serial(v), num(months)
    if is_error(s):
        return s
    if is_error(k):
        return k
    y, m, d = ymd_of(s)
    m0 = y * 12 + (m - 1) + int(k)          # months are truncated
    y, m = m0 // 12, m0 % 12 + 1
    if y < 1900 or y > 9999:
        return NUM
    last = _days_in(y, m)
    out = serial_of(y, m, last if end else min(max(d, 1), last))
    return NUM if out is None else float(out)


@register("EDATE", family=F, min_args=2, max_args=2)
def edate(start, months):
    return _add_months(start, months, False)


@register("EOMONTH", family=F, min_args=2, max_args=2)
def eomonth(start, months):
    return _add_months(start, months, True)


@register("WEEKDAY", family=F, min_args=1, max_args=2)
def weekday(v, kind=None):
    """Type 1 (default): Sunday = 1 ... Saturday = 7. 2: Monday = 1 ... Sunday
    = 7. 3: Monday = 0 ... Sunday = 6. 11 to 17: the week starts on Monday
    (11) ... Sunday (17), numbered 1 to 7. Serial 1 is a Sunday here, as the
    1900 system has it."""
    s = _serial(v)
    if is_error(s):
        return s
    k = 1.0 if kind is None or kind is BLANK else num(kind)
    if is_error(k):
        return k
    k = int(k)
    sun0 = (int(_m.floor(s)) - 1) % 7        # 0 = Sunday
    if k == 1:
        return float(sun0 + 1)
    if k == 2:
        return float((sun0 - 1) % 7 + 1)
    if k == 3:
        return float((sun0 - 1) % 7)
    if 11 <= k <= 17:
        return float((sun0 - (k - 10)) % 7 + 1)
    return NUM


@register("DAYS", family=F, min_args=2, max_args=2)
def days(end, start):
    e, s = _serial(end), _serial(start)
    if is_error(e):
        return e
    return s if is_error(s) else float(_m.floor(e) - _m.floor(s))


@register("DATEDIF", family=F, min_args=3, max_args=3)
def datedif(start, end, unit):
    s, e, u = _serial(start), _serial(end), scalar(unit)
    if is_error(s):
        return s
    if is_error(e):
        return e
    if not isinstance(u, str):
        return NUM
    u = u.upper()
    s, e = _m.floor(s), _m.floor(e)
    if s > e:
        return NUM
    (y1, m1, d1), (y2, m2, d2) = ymd_of(s), ymd_of(e)
    months = (y2 - y1) * 12 + (m2 - m1) - (1 if d2 < d1 else 0)
    if u == "D":
        return float(e - s)
    if u == "M":
        return float(months)
    if u == "Y":
        return float(months // 12)
    if u == "YM":
        return float(months % 12)
    if u == "MD":
        if d2 >= d1:
            return float(d2 - d1)
        py, pm = (y2, m2 - 1) if m2 > 1 else (y2 - 1, 12)
        return float(_days_in(py, pm) - d1 + d2)
    if u == "YD":
        y = y2 if (m2, d2) >= (m1, d1) else y2 - 1
        base = serial_of(y, m1, d1)
        return NUM if base is None else float(e - base)
    return NUM


@register("DATEVALUE", family=F, min_args=1, max_args=1)
def datevalue(text):
    t = scalar(text)
    if is_error(t):
        return t
    if not isinstance(t, str):
        return VALUE
    n = parse_date(t)
    return n if is_error(n) else float(_m.floor(n))


@register("TODAY", family=F, min_args=0, max_args=0, volatile=True)
def today():
    return float((_dt.date.today() - _E30).days)


@register("NOW", family=F, min_args=0, max_args=0, volatile=True)
def now():
    n = _dt.datetime.now()
    return (n.date() - _E30).days + (n.hour * 3600 + n.minute * 60 + n.second) / 86400


@register("ISOWEEKNUM", family=F, min_args=1, max_args=1)
def isoweeknum(v):
    s = _serial(v)
    if is_error(s):
        return s
    n = int(_m.floor(s))
    if n == 0:
        return NUM
    day = (_E31 if n < 60 else _E30) + _dt.timedelta(days=n)
    return float(day.isocalendar()[1])


@register("DAYS360", family=F, min_args=2, max_args=3)
def days360(start, end, european=None):
    s, e = _serial(start), _serial(end)
    if is_error(s):
        return s
    if is_error(e):
        return e
    (y1, m1, d1), (y2, m2, d2) = ymd_of(s), ymd_of(e)
    eu = european is not None and european is not BLANK and num(european) != 0
    if eu:
        d1, d2 = min(d1, 30), min(d2, 30)
    else:
        if d1 == _days_in(y1, m1):
            d1 = 30
        if d2 == 31 and d1 == 30:
            d2 = 30
    return float((y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1))


def _workday(n, holidays):
    return (n - 1) % 7 not in (0, 6) and n not in holidays     # 0 Sunday, 6 Saturday


def _holidays(h):
    if h is None or h is BLANK:
        return set()
    cells = h.flat() if isinstance(h, RangeValue) else [h]
    out = set()
    for v in cells:
        if is_error(v):
            return v
        if is_num(v):
            out.add(int(_m.floor(v)))
    return out


@register("NETWORKDAYS", family=F, min_args=2, max_args=3)
def networkdays(start, end, holidays=None):
    s, e, h = _serial(start), _serial(end), _holidays(holidays)
    for v in (s, e, h):
        if is_error(v):
            return v
    s, e = int(_m.floor(s)), int(_m.floor(e))
    lo, hi = min(s, e), max(s, e)
    n = sum(1 for d in range(lo, hi + 1) if _workday(d, h))
    return float(n if s <= e else -n)


@register("WORKDAY", family=F, min_args=2, max_args=3)
def workday(start, days_, holidays=None):
    s, k, h = _serial(start), num(days_), _holidays(holidays)
    for v in (s, k, h):
        if is_error(v):
            return v
    d, k = int(_m.floor(s)), int(k)
    step = 1 if k > 0 else -1
    while k != 0:
        d += step
        if d < 0 or d > MAX_SERIAL:
            return NUM
        if _workday(d, h):
            k -= step
    return float(d)


# ---------------------------------------------------------------- .INTL: any weekend
# Weekend days counted 0 = Sunday ... 6 = Saturday, as (serial - 1) % 7 (serial 1 is a Sunday).
_WEEKEND_CODES = {1: (6, 0), 2: (0, 1), 3: (1, 2), 4: (2, 3), 5: (3, 4), 6: (4, 5), 7: (5, 6),
                  11: (0,), 12: (1,), 13: (2,), 14: (3,), 15: (4,), 16: (5,), 17: (6,)}


def _weekend(w):
    """The weekend argument of NETWORKDAYS.INTL / WORKDAY.INTL as a set of days.
    A number from the table (else #NUM!), or seven characters 0/1 from Monday
    (else #VALUE!). Omitted or blank: 1, Saturday and Sunday."""
    w = scalar(w) if w is not None else None
    if w is None or w is BLANK:
        return {6, 0}
    if is_error(w):
        return w
    if isinstance(w, str):
        if len(w) != 7 or set(w) - {"0", "1"}:
            return VALUE
        return {(i + 1) % 7 for i, c in enumerate(w) if c == "1"}
    k = num(w)
    if is_error(k):
        return k
    days = _WEEKEND_CODES.get(int(k))
    return NUM if days is None else set(days)


def _working(n, weekend, holidays):
    return (n - 1) % 7 not in weekend and n not in holidays


@register("NETWORKDAYS.INTL", family=F, min_args=2, max_args=4)
def networkdays_intl(start, end, weekend=None, holidays=None):
    s, e, w, h = _serial(start), _serial(end), _weekend(weekend), _holidays(holidays)
    for v in (s, e, w, h):
        if is_error(v):
            return v
    s, e = int(_m.floor(s)), int(_m.floor(e))
    lo, hi = min(s, e), max(s, e)
    n = sum(1 for d in range(lo, hi + 1) if _working(d, w, h))
    return float(n if s <= e else -n)


@register("WORKDAY.INTL", family=F, min_args=2, max_args=4)
def workday_intl(start, days_, weekend=None, holidays=None):
    s, k, w, h = _serial(start), num(days_), _weekend(weekend), _holidays(holidays)
    for v in (s, k, w, h):
        if is_error(v):
            return v
    if len(w) == 7:
        return VALUE                          # "1111111": no working day exists
    d, k = int(_m.floor(s)), int(k)
    step = 1 if k > 0 else -1
    while k != 0:
        d += step
        if d < 0 or d > MAX_SERIAL:
            return NUM
        if _working(d, w, h):
            k -= step
    return float(d)


# ---------------------------------------------------------------- TIMEVALUE
_MON3 = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                     "sep", "oct", "nov", "dec"], 1)}
_DATE_PART = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})/(\d{1,2})/(\d{4})"
                        r"|(\d{1,2})-([A-Za-z]{3})-(\d{4})")
_TIME_PART = re.compile(r"(\d{1,2})(?::(\d{1,2})(?::(\d{1,2}(?:\.\d+)?))?)?\s*([AaPp][Mm])?")


def parse_time(text):
    """Time of day in text as a fraction of a day, or #VALUE!. An unambiguous
    date may come first (2024-01-31, 1/31/2024, 22-Aug-2011) and is ignored.
    13:30, 13:30:15, 2:24 AM, 6 PM. A date alone is time 0."""
    t = text.strip()
    md = _DATE_PART.match(t)
    if md:
        if md.group(1):
            y, mo, d = int(md.group(1)), int(md.group(2)), int(md.group(3))
        elif md.group(4):
            mo, d, y = int(md.group(4)), int(md.group(5)), int(md.group(6))
        else:
            d, y = int(md.group(7)), int(md.group(9))
            mo = _MON3.get(md.group(8).lower())
            if mo is None:
                return VALUE
        if not (1 <= mo <= 12) or y < 1900 or y > 9999 or d < 1 or d > _days_in(y, mo):
            return VALUE
        t = t[md.end():]
        if t and not t[0].isspace() and t[0] != "T":
            return VALUE
        t = t.lstrip(" T")
        if not t:
            return 0.0
    mt = _TIME_PART.fullmatch(t)
    if not mt or (mt.group(2) is None and mt.group(4) is None):
        return VALUE                          # a bare number is no time
    h = int(mt.group(1))
    mi = int(mt.group(2) or 0)
    sec = float(mt.group(3) or 0)
    if mi > 59 or sec >= 60:
        return VALUE
    if mt.group(4):
        if not 1 <= h <= 12:
            return VALUE
        h = h % 12 + (12 if mt.group(4).lower() == "pm" else 0)
    elif h > 23:
        return VALUE
    return (h * 3600 + mi * 60 + sec) / 86400


@register("TIMEVALUE", family=F, min_args=1, max_args=1)
def timevalue(text):
    t = scalar(text)
    if is_error(t):
        return t
    if not isinstance(t, str):
        return VALUE
    return parse_time(t)


@register("WEEKNUM", family=F, min_args=1, max_args=2)
def weeknum(v, kind=None):
    """Week 1 is the week holding 1 January. Type 1 (default): weeks start on
    Sunday; 2 or 11: Monday; 12 to 17: Tuesday to Sunday; 21: the ISO week."""
    s = _serial(v)
    if is_error(s):
        return s
    k = 1.0 if kind is None or kind is BLANK else num(kind)
    if is_error(k):
        return k
    k = int(k)
    if k == 21:
        return isoweeknum(s)
    if k in (1, 17):
        first = 0                              # Sunday
    elif k in (2, 11):
        first = 1
    elif 12 <= k <= 16:
        first = k - 10
    else:
        return NUM
    n = int(_m.floor(s))
    jan1 = serial_of(ymd_of(n)[0], 1, 1)
    offset = ((jan1 - 1) % 7 - first) % 7      # days of week 1 before 1 January
    return float((n - jan1 + offset) // 7 + 1)


def _is_leap(y):
    return y == 1900 or (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))


@register("YEARFRAC", family=F, min_args=2, max_args=3)
def yearfrac(start, end, basis=None):
    """Basis 0: US 30/360 (default). 1: actual/actual. 2: actual/360.
    3: actual/365. 4: European 30/360. Another basis: #NUM!."""
    s, e = _serial(start), _serial(end)
    if is_error(s):
        return s
    if is_error(e):
        return e
    b = 0.0 if basis is None or basis is BLANK else num(basis)
    if is_error(b):
        return b
    b = int(b)
    if b < 0 or b > 4:
        return NUM
    s, e = int(_m.floor(s)), int(_m.floor(e))
    if s > e:
        s, e = e, s
    if b == 2:
        return (e - s) / 360
    if b == 3:
        return (e - s) / 365
    (y1, m1, d1), (y2, m2, d2) = ymd_of(s), ymd_of(e)
    if b == 1:
        if y1 == y2 or (y2 == y1 + 1 and (m2, d2) <= (m1, d1)):
            if y1 == y2:
                year = 366 if _is_leap(y1) else 365
            else:                               # at most one year: a 29 Feb inside counts
                feb = (_is_leap(y1) and (m1, d1) <= (2, 29)) or (_is_leap(y2) and (m2, d2) >= (2, 29))
                year = 366 if feb else 365
            return (e - s) / year
        years = range(y1, y2 + 1)
        mean = sum(366 if _is_leap(y) else 365 for y in years) / len(years)
        return (e - s) / mean
    if b == 4:
        d1, d2 = min(d1, 30), min(d2, 30)
    else:
        if d1 == _days_in(y1, m1):
            d1 = 30
        if d2 == 31 and d1 == 30:
            d2 = 30
    return ((y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)) / 360
