"""Statistics. Aggregates are refs=True: a cell reached through a reference
only counts when it holds a number; text typed as an argument is converted."""
import math as _m
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NUM, DIV0, NA,
                             is_error, to_number)
from gridless.functions._util import is_num, numbers, num, finite, grid
from gridless.functions import _criteria
from gridless.functions.math import _one

F = "statistics"


def _agg(name, fn, *aliases):
    @register(name, *aliases, family=F, min_args=1, refs=True)
    def f(*args):
        ns = numbers(args)
        if is_error(ns):
            return ns
        out = fn(ns)
        return out if is_error(out) else finite(out)
    f.__name__ = name.lower()
    return f


def _mean(ns):
    return _m.fsum(ns) / len(ns) if ns else DIV0


def _devsq(ns):
    m = _m.fsum(ns) / len(ns)
    return _m.fsum((n - m) ** 2 for n in ns)


def _median(ns):
    if not ns:
        return NUM
    s = sorted(ns)
    h = len(s) // 2
    return s[h] if len(s) % 2 else (s[h - 1] + s[h]) / 2


def _mode(ns):
    counts = {}
    for n in ns:
        counts[n] = counts.get(n, 0) + 1
    best = max(counts.values()) if counts else 0
    if best < 2:
        return NA
    for n in ns:                      # the first one met wins a tie
        if counts[n] == best:
            return n


_agg("AVERAGE", _mean)
_agg("MIN", lambda ns: min(ns) if ns else 0.0)
_agg("MAX", lambda ns: max(ns) if ns else 0.0)
_agg("MEDIAN", _median)
_agg("MODE", _mode, "MODE.SNGL")
_agg("VAR", lambda ns: _devsq(ns) / (len(ns) - 1) if len(ns) > 1 else DIV0, "VAR.S")
_agg("VARP", lambda ns: _devsq(ns) / len(ns) if ns else DIV0, "VAR.P")
_agg("STDEV", lambda ns: _m.sqrt(_devsq(ns) / (len(ns) - 1)) if len(ns) > 1 else DIV0, "STDEV.S")
_agg("STDEVP", lambda ns: _m.sqrt(_devsq(ns) / len(ns)) if ns else DIV0, "STDEV.P")
_agg("DEVSQ", lambda ns: _devsq(ns) if ns else NUM)
_agg("AVEDEV", lambda ns: _m.fsum(abs(n - _mean(ns)) for n in ns) / len(ns) if ns else NUM)
_agg("GEOMEAN", lambda ns: NUM if (not ns or min(ns) <= 0)
     else _m.exp(_m.fsum(_m.log(n) for n in ns) / len(ns)))
_agg("HARMEAN", lambda ns: NUM if (not ns or min(ns) <= 0)
     else len(ns) / _m.fsum(1 / n for n in ns))


# ---- counting -------------------------------------------------------------

@register("COUNT", family=F, min_args=1, errors=True, refs=True)
def count(*args):
    """Numbers only. In a range, text, booleans, blanks and errors are not
    counted. Typed directly, a boolean or a text that reads as a number is."""
    n = 0
    for a in args:
        if isinstance(a, RangeValue):
            n += sum(1 for v in a.flat() if is_num(v))
        elif a is BLANK:
            n += 1
        elif not is_error(to_number(a)):
            n += 1
    return float(n)


@register("COUNTA", family=F, min_args=1, errors=True, refs=True)
def counta(*args):
    """Everything that is not blank, errors and empty text included."""
    n = 0
    for a in args:
        if isinstance(a, RangeValue):
            n += sum(1 for v in a.flat() if v is not BLANK)
        else:
            n += 1
    return float(n)


@register("COUNTBLANK", family=F, min_args=1, max_args=1, refs=True)
def countblank(rng):
    """Blank cells and cells holding empty text. A whole column arrives
    trimmed: the cells beyond the used part are blank and counted."""
    if not isinstance(rng, RangeValue):
        return 1.0 if (rng is BLANK or rng == "") else 0.0
    flat = rng.flat()
    filled = sum(1 for v in flat if not (v is BLANK or (isinstance(v, str) and v == "")))
    declared = max(rng.nrows * rng.ncols, len(flat))
    return float(declared - filled)


@register("COUNTIF", family=F, min_args=2, max_args=2, refs=True)
def countif(rng, criterion):
    crit = _one(criterion)
    if is_error(crit):
        return crit
    hits = _criteria.matching([(rng, crit)])
    extra = 0
    if isinstance(rng, RangeValue) and _criteria.make(crit)(BLANK):
        extra = max(rng.nrows * rng.ncols - len(rng.flat()), 0)
    return float(len(hits) + extra)


def _pairs(rest):
    if len(rest) % 2:
        return VALUE
    out = []
    for i in range(0, len(rest), 2):
        crit = _one(rest[i + 1])
        if is_error(crit):
            return crit
        out.append((rest[i], crit))
    return out


@register("COUNTIFS", family=F, min_args=2, refs=True)
def countifs(*rest):
    pairs = _pairs(rest)
    if is_error(pairs):
        return pairs
    hits = _criteria.matching(pairs)
    return VALUE if hits is None else float(len(hits))


def _picked(value_range, pairs):
    """Number cells of value_range at the positions matching every pair."""
    src = grid(value_range)
    for rng, _ in pairs:
        g = grid(rng)
        if len(g) != len(src) or (g and len(g[0]) != len(src[0])):
            return VALUE
    out = []
    for r, c in _criteria.matching(pairs):
        v = src[r][c]
        if is_error(v):
            return v
        if is_num(v):
            out.append(float(v))
    return out


@register("AVERAGEIF", family=F, min_args=2, max_args=3, refs=True)
def averageif(rng, criterion, average_range=None):
    crit = _one(criterion)
    if is_error(crit):
        return crit
    src = grid(rng if average_range is None or average_range is BLANK else average_range)
    vals = []
    for r, c in _criteria.matching([(rng, crit)]):
        if r < len(src) and c < len(src[r]):
            v = src[r][c]
            if is_error(v):
                return v
            if is_num(v):
                vals.append(float(v))
    return _mean(vals)


def _ifs(name, fn):
    @register(name, family=F, min_args=3, refs=True)
    def f(value_range, *rest):
        pairs = _pairs(rest)
        if is_error(pairs):
            return pairs
        vals = _picked(value_range, pairs)
        return vals if is_error(vals) else fn(vals)
    f.__name__ = name.lower()
    return f


_ifs("AVERAGEIFS", _mean)
_ifs("MINIFS", lambda ns: min(ns) if ns else 0.0)
_ifs("MAXIFS", lambda ns: max(ns) if ns else 0.0)


# ---- order ----------------------------------------------------------------

def _kth(rng, k, largest):
    ns = numbers([rng])
    if is_error(ns):
        return ns
    k = num(k)
    if is_error(k):
        return k
    k = int(k)
    if not ns or k < 1 or k > len(ns):
        return NUM
    return sorted(ns, reverse=largest)[k - 1]


@register("LARGE", family=F, min_args=2, max_args=2, refs=True)
def large(rng, k):
    return _kth(rng, _one(k), True)


@register("SMALL", family=F, min_args=2, max_args=2, refs=True)
def small(rng, k):
    return _kth(rng, _one(k), False)


@register("RANK", "RANK.EQ", family=F, min_args=2, max_args=3, refs=True)
def rank(x, rng, order=0.0):
    x, order = num(x), num(order)
    if is_error(x):
        return x
    if is_error(order):
        return order
    ns = numbers([rng])
    if is_error(ns):
        return ns
    if x not in ns:
        return NA
    if order == 0:
        return float(1 + sum(1 for n in ns if n > x))
    return float(1 + sum(1 for n in ns if n < x))


def _percentile(ns, p):
    if not ns or p < 0 or p > 1:
        return NUM
    s = sorted(ns)
    pos = p * (len(s) - 1)
    lo = int(_m.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


@register("PERCENTILE", "PERCENTILE.INC", family=F, min_args=2, max_args=2, refs=True)
def percentile(rng, p):
    p = num(p)
    if is_error(p):
        return p
    ns = numbers([rng])
    return ns if is_error(ns) else _percentile(ns, p)


@register("QUARTILE", "QUARTILE.INC", family=F, min_args=2, max_args=2, refs=True)
def quartile(rng, q):
    q = num(q)
    if is_error(q):
        return q
    q = _m.trunc(q)
    if q < 0 or q > 4:
        return NUM
    ns = numbers([rng])
    return ns if is_error(ns) else _percentile(ns, q / 4)


# ---- two series -----------------------------------------------------------

def _xy(ys, xs):
    """Pairs where both cells are numbers. Different sizes: #N/A."""
    a, b = [v for row in grid(ys) for v in row], [v for row in grid(xs) for v in row]
    if len(a) != len(b):
        return NA
    out = []
    for y, x in zip(a, b):
        if is_error(y):
            return y
        if is_error(x):
            return x
        if is_num(y) and is_num(x):
            out.append((float(y), float(x)))
    return out


def _sxy(pairs):
    n = len(pairs)
    my = _m.fsum(p[0] for p in pairs) / n
    mx = _m.fsum(p[1] for p in pairs) / n
    sxy = _m.fsum((y - my) * (x - mx) for y, x in pairs)
    sxx = _m.fsum((x - mx) ** 2 for _, x in pairs)
    syy = _m.fsum((y - my) ** 2 for y, _ in pairs)
    return my, mx, sxy, sxx, syy


@register("CORREL", "PEARSON", family=F, min_args=2, max_args=2, refs=True)
def correl(a, b):
    pairs = _xy(a, b)
    if is_error(pairs):
        return pairs
    if not pairs:
        return DIV0
    _, _, sxy, sxx, syy = _sxy(pairs)
    return DIV0 if sxx == 0 or syy == 0 else sxy / _m.sqrt(sxx * syy)


@register("SLOPE", family=F, min_args=2, max_args=2, refs=True)
def slope(ys, xs):
    pairs = _xy(ys, xs)
    if is_error(pairs):
        return pairs
    if not pairs:
        return DIV0
    _, _, sxy, sxx, _ = _sxy(pairs)
    return DIV0 if sxx == 0 else sxy / sxx


@register("INTERCEPT", family=F, min_args=2, max_args=2, refs=True)
def intercept(ys, xs):
    pairs = _xy(ys, xs)
    if is_error(pairs):
        return pairs
    if not pairs:
        return DIV0
    my, mx, sxy, sxx, _ = _sxy(pairs)
    return DIV0 if sxx == 0 else my - mx * sxy / sxx


# Probability distributions, PERCENTILE.EXC, QUARTILE.EXC, RANK.AVG, SKEW, KURT
from gridless.functions import distributions  # noqa: E402,F401  (registers them)
# LINEST, LOGEST, TREND, FORECAST, RSQ, STEYX, COVARIANCE.*, T.TEST, CHISQ.TEST
from gridless.functions import regression  # noqa: E402,F401  (registers them)
