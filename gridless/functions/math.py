"""Math and trigonometry."""
import math as _m
import random as _random
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NUM, DIV0, NA,
                             is_error, to_number)
from gridless.functions._util import (is_num, numbers, num, nums, finite,
                                      round_dec, snap, grid)
from gridless.functions import _criteria

F = "math"


# ---- sums -----------------------------------------------------------------

@register("SUM", family=F, min_args=1, refs=True)
def sum_(*args):
    ns = numbers(args)
    return ns if is_error(ns) else finite(_m.fsum(ns))


@register("PRODUCT", family=F, min_args=1, refs=True)
def product(*args):
    ns = numbers(args)
    if is_error(ns):
        return ns
    p = 1.0
    for n in ns:
        p *= n
    return finite(p) if ns else 0.0


@register("SUMSQ", family=F, min_args=1, refs=True)
def sumsq(*args):
    ns = numbers(args)
    return ns if is_error(ns) else finite(_m.fsum(n * n for n in ns))


@register("SUMPRODUCT", family=F, min_args=1, refs=True)
def sumproduct(*args):
    """Ranges of the same shape, multiplied cell by cell. A cell that is not a
    number counts as 0. Different shapes: #VALUE!."""
    grids = [grid(a) for a in args]
    nr, nc = len(grids[0]), len(grids[0][0]) if grids[0] else 0
    for g in grids:
        if len(g) != nr or (g and len(g[0]) != nc):
            return VALUE
    total = []
    for r in range(nr):
        for c in range(nc):
            p = 1.0
            for g in grids:
                v = g[r][c]
                if is_error(v):
                    return v
                p *= float(v) if is_num(v) else 0.0
            total.append(p)
    return finite(_m.fsum(total))


@register("SUMIF", family=F, min_args=2, max_args=3, refs=True, ctx=True)
def sumif(ctx, rng, criterion, sum_range=None):
    crit = _one(criterion)
    if is_error(crit):
        return crit
    hits = _criteria.matching([(rng, crit)])
    if sum_range is None or sum_range is BLANK:
        return _sum_at(grid(rng), hits)
    # The sum range is anchored at its top left and takes the shape of the
    # criteria range, read through the workbook (its cells are precedents).
    shape = grid(rng)
    nr, nc = len(shape), (len(shape[0]) if shape else 0)
    src = _resize(ctx, sum_range, nr, nc)
    return _sum_at(src, hits)


def _resize(ctx, ref, nr, nc):
    """The grid of a sum range resized to nr x nc from its top left cell."""
    if not (isinstance(ref, RangeValue) and ref.is_reference):
        return grid(ref)
    return ctx.range(ref.row, ref.col, ref.row + nr - 1, ref.col + nc - 1, sheet=ref.sheet).rows


@register("SUMIFS", family=F, min_args=3, refs=True)
def sumifs(sum_range, *rest):
    if len(rest) % 2:
        return VALUE
    pairs = []
    for i in range(0, len(rest), 2):
        crit = _one(rest[i + 1])
        if is_error(crit):
            return crit
        pairs.append((rest[i], crit))
    src = grid(sum_range)
    for rng, _ in pairs:
        g = grid(rng)
        if len(g) != len(src) or (g and len(g[0]) != len(src[0])):
            return VALUE
    hits = _criteria.matching(pairs)
    return _sum_at(grid(sum_range), hits)


def _one(criterion):
    """A criterion given as a 1x1 reference is its cell."""
    if isinstance(criterion, RangeValue):
        if len(criterion.rows) == 1 and len(criterion.rows[0]) == 1:
            return criterion.rows[0][0]
        return VALUE
    return criterion


def _sum_at(src, hits):
    if hits is None:
        return VALUE
    vals = []
    for r, c in hits:
        if r < len(src) and c < len(src[r]):
            v = src[r][c]
            if is_error(v):
                return v
            if is_num(v):
                vals.append(float(v))
    return finite(_m.fsum(vals))


# ---- rounding -------------------------------------------------------------

def _two(x, d):
    ns, err = nums(x, d)
    return (None, None, err) if err else (ns[0], ns[1], None)


@register("ROUND", family=F, min_args=2, max_args=2)
def round_(x, digits):
    x, d, err = _two(x, digits)
    return err if err else round_dec(x, _m.trunc(d), "half")


@register("ROUNDUP", family=F, min_args=2, max_args=2)
def roundup(x, digits):
    x, d, err = _two(x, digits)
    return err if err else round_dec(x, _m.trunc(d), "up")


@register("ROUNDDOWN", family=F, min_args=2, max_args=2)
def rounddown(x, digits):
    x, d, err = _two(x, digits)
    return err if err else round_dec(x, _m.trunc(d), "down")


@register("TRUNC", family=F, min_args=1, max_args=2)
def trunc(x, digits=0.0):
    x, d, err = _two(x, digits)
    return err if err else round_dec(x, _m.trunc(d), "down")


@register("INT", family=F, min_args=1, max_args=1)
def int_(x):
    x = num(x)
    return x if is_error(x) else float(_m.floor(x))


@register("MROUND", family=F, min_args=2, max_args=2)
def mround(x, multiple):
    x, m, err = _two(x, multiple)
    if err:
        return err
    if m == 0 or x == 0:
        return 0.0
    if (x < 0) != (m < 0):
        return NUM
    return round_dec(snap(x / m), 0, "half") * m


@register("CEILING", family=F, min_args=2, max_args=2)
def ceiling(x, sig):
    x, s, err = _two(x, sig)
    if err:
        return err
    if s == 0 or x == 0:
        return 0.0
    if x > 0 and s < 0:
        return NUM
    return float(_m.ceil(snap(x / s))) * s


@register("FLOOR", family=F, min_args=2, max_args=2)
def floor(x, sig):
    x, s, err = _two(x, sig)
    if err:
        return err
    if x == 0:
        return 0.0
    if s == 0:
        return DIV0
    if x > 0 and s < 0:
        return NUM
    return float(_m.floor(snap(x / s))) * s


@register("CEILING.MATH", family=F, min_args=1, max_args=3)
def ceiling_math(x, sig=1.0, mode=0.0):
    ns, err = nums(x, 1.0 if sig is BLANK else sig, mode)
    if err:
        return err
    x, s, mode = ns[0], abs(ns[1]), ns[2]
    if s == 0 or x == 0:
        return 0.0
    q = snap(x / s)
    up = _m.floor(q) if (x < 0 and mode != 0) else _m.ceil(q)
    return float(up) * s


@register("FLOOR.MATH", family=F, min_args=1, max_args=3)
def floor_math(x, sig=1.0, mode=0.0):
    ns, err = nums(x, 1.0 if sig is BLANK else sig, mode)
    if err:
        return err
    x, s, mode = ns[0], abs(ns[1]), ns[2]
    if s == 0 or x == 0:
        return 0.0
    q = snap(x / s)
    down = _m.ceil(q) if (x < 0 and mode != 0) else _m.floor(q)
    return float(down) * s


def _away(x):
    return _m.ceil(x) if x >= 0 else _m.floor(x)


@register("EVEN", family=F, min_args=1, max_args=1)
def even(x):
    x = num(x)
    if is_error(x):
        return x
    n = _away(x)
    return float(n + (n % 2) * (1 if x >= 0 else -1))


@register("ODD", family=F, min_args=1, max_args=1)
def odd(x):
    x = num(x)
    if is_error(x):
        return x
    n = _away(x)
    if n % 2 == 0:
        n += 1 if x >= 0 else -1
    return float(n)


# ---- arithmetic -----------------------------------------------------------

@register("ABS", family=F, min_args=1, max_args=1)
def abs_(x):
    x = num(x)
    return x if is_error(x) else abs(x)


@register("SIGN", family=F, min_args=1, max_args=1)
def sign(x):
    x = num(x)
    return x if is_error(x) else float((x > 0) - (x < 0))


@register("MOD", family=F, min_args=2, max_args=2)
def mod(x, d):
    x, d, err = _two(x, d)
    if err:
        return err
    if d == 0:
        return DIV0
    r = x - d * _m.floor(x / d)        # the result has the sign of the divisor
    return 0.0 if r == d else r


@register("QUOTIENT", family=F, min_args=2, max_args=2)
def quotient(x, d):
    x, d, err = _two(x, d)
    if err:
        return err
    return DIV0 if d == 0 else float(_m.trunc(x / d))


@register("POWER", family=F, min_args=2, max_args=2)
def power(x, p):
    x, p, err = _two(x, p)
    if err:
        return err
    if x == 0 and p == 0:
        return NUM
    if x == 0 and p < 0:
        return DIV0
    if x < 0 and p != _m.floor(p):
        return NUM
    try:
        return finite(x ** p)
    except (OverflowError, ZeroDivisionError, ValueError):
        return NUM


@register("SQRT", family=F, min_args=1, max_args=1)
def sqrt(x):
    x = num(x)
    if is_error(x):
        return x
    return NUM if x < 0 else _m.sqrt(x)


@register("EXP", family=F, min_args=1, max_args=1)
def exp(x):
    x = num(x)
    if is_error(x):
        return x
    try:
        return _m.exp(x)
    except OverflowError:
        return NUM


@register("LN", family=F, min_args=1, max_args=1)
def ln(x):
    x = num(x)
    if is_error(x):
        return x
    return NUM if x <= 0 else _m.log(x)


@register("LOG10", family=F, min_args=1, max_args=1)
def log10(x):
    x = num(x)
    if is_error(x):
        return x
    return NUM if x <= 0 else _m.log10(x)


@register("LOG", family=F, min_args=1, max_args=2)
def log(x, base=10.0):
    x, b, err = _two(x, 10.0 if base is BLANK else base)
    if err:
        return err
    if x <= 0 or b <= 0:
        return NUM
    if b == 1:
        return DIV0
    return _m.log10(x) if b == 10 else _m.log(x) / _m.log(b)


@register("PI", family=F, min_args=0, max_args=0)
def pi():
    return _m.pi


@register("FACT", family=F, min_args=1, max_args=1)
def fact(x):
    x = num(x)
    if is_error(x):
        return x
    if x < 0 or x > 170:
        return NUM
    return float(_m.factorial(int(x)))


@register("COMBIN", family=F, min_args=2, max_args=2)
def combin(n, k):
    n, k, err = _two(n, k)
    if err:
        return err
    n, k = int(n), int(k)
    if n < 0 or k < 0 or k > n:
        return NUM
    return float(_m.comb(n, k))


@register("PERMUT", family=F, min_args=2, max_args=2)
def permut(n, k):
    n, k, err = _two(n, k)
    if err:
        return err
    n, k = int(n), int(k)
    if n <= 0 or k < 0 or k > n:
        return NUM
    return finite(float(_m.perm(n, k)))


def _ints(args):
    ns = numbers(args)
    if is_error(ns):
        return ns
    if any(n < 0 for n in ns):
        return NUM
    return [int(n) for n in ns]


@register("GCD", family=F, min_args=1, refs=True)
def gcd(*args):
    ns = _ints(args)
    if is_error(ns):
        return ns
    g = 0
    for n in ns:
        g = _m.gcd(g, n)
    return float(g)


@register("LCM", family=F, min_args=1, refs=True)
def lcm(*args):
    ns = _ints(args)
    if is_error(ns):
        return ns
    out = 1
    for n in ns:
        if n == 0:
            return 0.0
        out = out * n // _m.gcd(out, n)
    return float(out)


# ---- trigonometry ---------------------------------------------------------

def _unary(name, fn, domain=None):
    @register(name, family=F, min_args=1, max_args=1)
    def f(x):
        x = num(x)
        if is_error(x):
            return x
        if domain is not None and not domain(x):
            return NUM
        try:
            return finite(fn(x))
        except (OverflowError, ValueError):
            return NUM
    f.__name__ = name.lower()
    return f


_unary("SIN", _m.sin)
_unary("COS", _m.cos)
_unary("TAN", _m.tan)
_unary("ASIN", _m.asin, lambda x: -1 <= x <= 1)
_unary("ACOS", _m.acos, lambda x: -1 <= x <= 1)
_unary("ATAN", _m.atan)
_unary("SINH", _m.sinh)
_unary("COSH", _m.cosh)
_unary("TANH", _m.tanh)
_unary("DEGREES", _m.degrees)
_unary("RADIANS", _m.radians)


@register("ATAN2", family=F, min_args=2, max_args=2)
def atan2(x, y):
    x, y, err = _two(x, y)
    if err:
        return err
    if x == 0 and y == 0:
        return DIV0
    return _m.atan2(y, x)              # the spreadsheet order is (x, y)


# ---- random ---------------------------------------------------------------

@register("RAND", family=F, min_args=0, max_args=0, volatile=True)
def rand():
    return _random.random()


@register("RANDBETWEEN", family=F, min_args=2, max_args=2, volatile=True)
def randbetween(lo, hi):
    lo, hi, err = _two(lo, hi)
    if err:
        return err
    lo, hi = _m.ceil(lo), _m.floor(hi)
    if lo > hi:
        return NUM
    return float(_random.randint(lo, hi))
