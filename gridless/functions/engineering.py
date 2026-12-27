"""Engineering: base conversions (BIN, OCT, HEX), bit operators, ERF, DELTA, GESTEP,
COMPLEX and the IM* complex-number functions (see the complex section below).

Rules we chose (read from the function pages, not copied from them):
- Text input of BIN2DEC, OCT2DEC, HEX2DEC and friends: at most 10 characters
  of the base, a blank or other character is #NUM!. Ten characters are two's
  complement over 10, 30 or 40 bits, so 1111111111 is -1.
- DEC2X: the number is truncated to an integer, out of the range of the
  function is #NUM!, a negative result is always 10 characters (places is
  then ignored), places is an integer 1 to 10, too small is #NUM!.
- Bit operators: integers from 0 to 2^48-1, a shift from -53 to 53, a result
  of 2^48 or more is #NUM!.
A blank cell as input is an empty text, so #NUM!.
"""
import math as _m
import re as _re
from gridless.functions import register
from gridless.values import BLANK, VALUE, NUM, NA, DIV0, RangeValue, is_error
from gridless.functions._util import num, scalar, is_num

F = "engineering"
_DIGITS = "0123456789ABCDEF"
_BITS = {2: 10, 8: 30, 16: 40}                         # two's complement width
_RANGE = {2: (-512, 511), 8: (-536870912, 536870911),
          16: (-549755813888, 549755813887)}
_BIT_LIMIT = 2 ** 48


def _text_of(v):
    """The text of a BIN/OCT/HEX argument (a number is written in digits)."""
    v = scalar(v)
    if is_error(v):
        return v
    if isinstance(v, bool):
        return VALUE
    if is_num(v):
        if not _m.isfinite(v) or v != int(v):
            return NUM
        return str(int(v))
    if isinstance(v, str):
        return v
    return NUM                                          # blank: an empty text


def _from_base(v, base):
    """The integer a BIN, OCT or HEX text names, or an error."""
    s = _text_of(v)
    if is_error(s):
        return s
    if not s or len(s) > 10:
        return NUM
    s = s.upper()
    if any(ch not in _DIGITS[:base] for ch in s):
        return NUM
    n = int(s, base)
    if len(s) == 10 and n >= 1 << (_BITS[base] - 1):
        n -= 1 << _BITS[base]
    return n


def _encode(n, base):
    if n == 0:
        return "0"
    out = []
    while n:
        n, r = divmod(n, base)
        out.append(_DIGITS[r])
    return "".join(reversed(out))


def _places(p):
    """places: None when not given, else an integer from 1 to 10, or an error."""
    if p is None:
        return None
    x = num(p)
    if is_error(x):
        return x
    if not _m.isfinite(x):
        return NUM
    k = int(x)
    return NUM if k < 1 or k > 10 else k


def _to_base(n, base, places):
    lo, hi = _RANGE[base]
    if not lo <= n <= hi:
        return NUM
    if n < 0:
        return _encode(n + (1 << _BITS[base]), base)   # always 10 characters
    s = _encode(n, base)
    if places is None:
        return s
    if places < len(s):
        return NUM
    return s.rjust(places, "0")


def _conv(number, src, dst, places):
    p = _places(places)
    if is_error(p):
        return p
    n = _from_base(number, src)
    if is_error(n):
        return n
    return _to_base(n, dst, p)


def _dec_to(number, dst, places):
    p = _places(places)
    if is_error(p):
        return p
    x = num(number)
    if is_error(x):
        return x
    if not _m.isfinite(x):
        return NUM
    return _to_base(int(x), dst, p)


def _dec_of(number, src):
    n = _from_base(number, src)
    return n if is_error(n) else float(n)


# ---- BIN, OCT, HEX to decimal, and decimal to each ----------------------

@register("BIN2DEC", family=F, min_args=1, max_args=1)
def bin2dec(number):
    return _dec_of(number, 2)


@register("OCT2DEC", family=F, min_args=1, max_args=1)
def oct2dec(number):
    return _dec_of(number, 8)


@register("HEX2DEC", family=F, min_args=1, max_args=1)
def hex2dec(number):
    return _dec_of(number, 16)


@register("DEC2BIN", family=F, min_args=1, max_args=2)
def dec2bin(number, places=None):
    return _dec_to(number, 2, places)


@register("DEC2OCT", family=F, min_args=1, max_args=2)
def dec2oct(number, places=None):
    return _dec_to(number, 8, places)


@register("DEC2HEX", family=F, min_args=1, max_args=2)
def dec2hex(number, places=None):
    return _dec_to(number, 16, places)


# ---- between the bases ----------------------------------------------------

@register("BIN2OCT", family=F, min_args=1, max_args=2)
def bin2oct(number, places=None):
    return _conv(number, 2, 8, places)


@register("BIN2HEX", family=F, min_args=1, max_args=2)
def bin2hex(number, places=None):
    return _conv(number, 2, 16, places)


@register("OCT2BIN", family=F, min_args=1, max_args=2)
def oct2bin(number, places=None):
    return _conv(number, 8, 2, places)


@register("OCT2HEX", family=F, min_args=1, max_args=2)
def oct2hex(number, places=None):
    return _conv(number, 8, 16, places)


@register("HEX2BIN", family=F, min_args=1, max_args=2)
def hex2bin(number, places=None):
    return _conv(number, 16, 2, places)


@register("HEX2OCT", family=F, min_args=1, max_args=2)
def hex2oct(number, places=None):
    return _conv(number, 16, 8, places)


# ---- bit operators --------------------------------------------------------

def _bitarg(v):
    x = num(v)
    if is_error(x):
        return x
    if not _m.isfinite(x) or not 0 <= x < _BIT_LIMIT:
        return NUM
    return int(x)


def _bitop(a, b, op):
    x = _bitarg(a)
    if is_error(x):
        return x
    y = _bitarg(b)
    if is_error(y):
        return y
    return float(op(x, y))


@register("BITAND", family=F, min_args=2, max_args=2)
def bitand(a, b):
    return _bitop(a, b, lambda x, y: x & y)


@register("BITOR", family=F, min_args=2, max_args=2)
def bitor(a, b):
    return _bitop(a, b, lambda x, y: x | y)


@register("BITXOR", family=F, min_args=2, max_args=2)
def bitxor(a, b):
    return _bitop(a, b, lambda x, y: x ^ y)


def _shift(number, amount, sign):
    x = _bitarg(number)
    if is_error(x):
        return x
    s = num(amount)
    if is_error(s):
        return s
    if not _m.isfinite(s):
        return NUM
    s = int(s) * sign
    if abs(s) > 53:
        return NUM
    r = x << s if s >= 0 else x >> -s
    return NUM if r >= _BIT_LIMIT else float(r)


@register("BITLSHIFT", family=F, min_args=2, max_args=2)
def bitlshift(number, amount):
    return _shift(number, amount, 1)


@register("BITRSHIFT", family=F, min_args=2, max_args=2)
def bitrshift(number, amount):
    return _shift(number, amount, -1)


# ---- error function, delta, step ----------------------------------------

@register("ERF", family=F, min_args=1, max_args=2)
def erf_(lower, upper=None):
    lo = num(lower)
    if is_error(lo):
        return lo
    if upper is None:
        return _m.erf(lo)
    hi = num(upper)
    if is_error(hi):
        return hi
    return _m.erf(hi) - _m.erf(lo)


@register("ERF.PRECISE", family=F, min_args=1, max_args=1)
def erf_precise(x):
    v = num(x)
    return v if is_error(v) else _m.erf(v)


@register("ERFC", "ERFC.PRECISE", family=F, min_args=1, max_args=1)
def erfc_(x):
    v = num(x)
    return v if is_error(v) else _m.erfc(v)


@register("DELTA", family=F, min_args=1, max_args=2)
def delta(number, step=None):
    x = num(number)
    if is_error(x):
        return x
    y = 0.0 if step is None else num(step)
    if is_error(y):
        return y
    return 1.0 if x == y else 0.0


@register("GESTEP", family=F, min_args=1, max_args=2)
def gestep(number, step=None):
    x = num(number)
    if is_error(x):
        return x
    y = 0.0 if step is None else num(step)
    if is_error(y):
        return y
    return 1.0 if x >= y else 0.0


# ---- complex numbers: COMPLEX and the IM* functions ---------------------------
# A complex number is text "x+yi" or "x+yj" (either suffix; a part may be left
# out: "i", "-2j", "3"), or a real number. Our rules, from the function pages
# and the team's reading (not checked against a spreadsheet yet):
# - two different suffixes among the arguments are #VALUE!;
# - an answer with no imaginary part is written as a real number;
# - a suffix-less input gives an 'i' answer; an input with a suffix keeps it;
# - a zero divisor (IMDIV, and the reciprocal functions IMSEC, IMCSC...) is #NUM!;
#   IMLN, IMLOG10, IMLOG2 of zero are #NUM!; IMARGUMENT of zero is #DIV/0!;
# - parts that are rounding noise next to the other part become 0 (IMSQRT("-4") is 2i);
# - results carry 15 significant digits, with E for the exponent.
_NUMRE = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_REAL_RE = _re.compile(r"[+-]?" + _NUMRE)
_IMAG_RE = _re.compile(r"([+-]?)(" + _NUMRE + r")?([ij])")
_FULL_RE = _re.compile(r"([+-]?" + _NUMRE + r")([+-])(" + _NUMRE + r")?([ij])")


def _parse(v):
    """(real, imaginary, suffix or None) of one argument, or an error value."""
    v = scalar(v)
    if is_error(v):
        return v
    if isinstance(v, bool):
        return VALUE
    if is_num(v):
        return (float(v), 0.0, None) if _m.isfinite(v) else NUM
    if not isinstance(v, str):
        return NUM                                      # blank: an empty text
    if _REAL_RE.fullmatch(v):
        x = float(v)
        return (x, 0.0, None) if _m.isfinite(x) else NUM
    m = _IMAG_RE.fullmatch(v)
    if m:
        sign, mag, suf = m.groups()
        re_, im = 0.0, (float(mag) if mag else 1.0)
    else:
        m = _FULL_RE.fullmatch(v)
        if not m:
            return NUM
        re_s, sign, mag, suf = m.groups()
        re_, im = float(re_s), (float(mag) if mag else 1.0)
    if sign == "-":
        im = -im
    if not (_m.isfinite(re_) and _m.isfinite(im)):
        return NUM
    return (re_, im, suf)


def _fmt(x):
    if x == 0:
        return "0"
    return ("%.15g" % x).replace("e", "E")


def _out(re_, im, suf=None):
    """The text of re + im*suf, as Excel writes it: 3+4i, -i, 2j, 5."""
    if not (_m.isfinite(re_) and _m.isfinite(im)):
        return NUM
    suf = suf or "i"
    if im == 0:
        return _fmt(re_)
    coef = "" if abs(im) == 1 else _fmt(abs(im))
    if re_ == 0:
        return ("-" if im < 0 else "") + coef + suf
    return _fmt(re_) + ("-" if im < 0 else "+") + coef + suf


def _clean(re_, im):
    top = max(abs(re_), abs(im))
    if abs(re_) < top * 1e-15:
        re_ = 0.0
    if abs(im) < top * 1e-15:
        im = 0.0
    return re_, im


def _suffix(*ps):
    """The one suffix the arguments carry ('i' when none has one), or #VALUE!."""
    sufs = set(p[2] for p in ps if p[2])
    if len(sufs) > 1:
        return VALUE
    return sufs.pop() if sufs else "i"


def _mul(a, b):
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def _div(a, b):
    d = b[0] * b[0] + b[1] * b[1]
    if d == 0:
        return None
    return ((a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d)


def _ipow(z, n):
    result, base = (1.0, 0.0), z
    while n:
        if n & 1:
            result = _mul(result, base)
        base = _mul(base, base)
        n >>= 1
    return result


def _polar(x, y):
    return _m.hypot(x, y), _m.atan2(y, x)


def _many(args):
    """The parsed arguments of IMSUM and its family; a range skips its blank cells."""
    items = []
    for a in args:
        for v in (a.flat() if isinstance(a, RangeValue) else [a]):
            if isinstance(a, RangeValue) and v is BLANK:
                continue
            p = _parse(v)
            if is_error(p):
                return p
            items.append(p)
    return items if items else NUM


def _sin(x, y):
    return (_m.sin(x) * _m.cosh(y), _m.cos(x) * _m.sinh(y))


def _cos(x, y):
    return (_m.cos(x) * _m.cosh(y), -_m.sin(x) * _m.sinh(y))


def _sinh(x, y):
    return (_m.sinh(x) * _m.cos(y), _m.cosh(x) * _m.sin(y))


def _cosh(x, y):
    return (_m.cosh(x) * _m.cos(y), _m.sinh(x) * _m.sin(y))


def _apply(z, fn, invert=False):
    """fn gives the complex result for (x, y); invert takes 1 over it (a zero is #NUM!)."""
    p = _parse(z)
    if is_error(p):
        return p
    try:
        w = fn(p[0], p[1])
        if w is not None and invert:
            w = _div((1.0, 0.0), w)
        if w is None:
            return NUM
        return _out(w[0], w[1], p[2])
    except (OverflowError, ValueError, ZeroDivisionError):
        return NUM


def _log(z, base=None):
    p = _parse(z)
    if is_error(p):
        return p
    if p[0] == 0 and p[1] == 0:
        return NUM
    r, th = _polar(p[0], p[1])
    lr = _m.log(r)
    if base:
        lr, th = lr / base, th / base
    return _out(lr, th, p[2])


@register("COMPLEX", family=F, min_args=2, max_args=3)
def complex_(real, imag, suffix=None):
    x = num(real)
    if is_error(x):
        return x
    y = num(imag)
    if is_error(y):
        return y
    s = "i" if suffix is None else scalar(suffix)
    if is_error(s):
        return s
    if not isinstance(s, str) or s not in ("i", "j"):
        return VALUE
    return _out(x, y, s)


@register("IMREAL", family=F, min_args=1, max_args=1)
def imreal(z):
    p = _parse(z)
    return p if is_error(p) else p[0]


@register("IMAGINARY", family=F, min_args=1, max_args=1)
def imaginary(z):
    p = _parse(z)
    return p if is_error(p) else p[1]


@register("IMABS", family=F, min_args=1, max_args=1)
def imabs(z):
    p = _parse(z)
    return p if is_error(p) else _m.hypot(p[0], p[1])


@register("IMARGUMENT", family=F, min_args=1, max_args=1)
def imargument(z):
    p = _parse(z)
    if is_error(p):
        return p
    if p[0] == 0 and p[1] == 0:
        return DIV0
    return _m.atan2(p[1], p[0])


@register("IMCONJUGATE", family=F, min_args=1, max_args=1)
def imconjugate(z):
    p = _parse(z)
    return p if is_error(p) else _out(p[0], -p[1], p[2])


@register("IMSUM", family=F, min_args=1, max_args=None)
def imsum(*args):
    items = _many(args)
    if is_error(items):
        return items
    s = _suffix(*items)
    if is_error(s):
        return s
    return _out(sum(p[0] for p in items), sum(p[1] for p in items), s)


@register("IMPRODUCT", family=F, min_args=1, max_args=None)
def improduct(*args):
    items = _many(args)
    if is_error(items):
        return items
    s = _suffix(*items)
    if is_error(s):
        return s
    acc = (1.0, 0.0)
    for p in items:
        acc = _mul(acc, (p[0], p[1]))
    return _out(acc[0], acc[1], s)


@register("IMSUB", family=F, min_args=2, max_args=2)
def imsub(a, b):
    pa, pb = _parse(a), _parse(b)
    if is_error(pa):
        return pa
    if is_error(pb):
        return pb
    s = _suffix(pa, pb)
    if is_error(s):
        return s
    return _out(pa[0] - pb[0], pa[1] - pb[1], s)


@register("IMDIV", family=F, min_args=2, max_args=2)
def imdiv(a, b):
    pa, pb = _parse(a), _parse(b)
    if is_error(pa):
        return pa
    if is_error(pb):
        return pb
    s = _suffix(pa, pb)
    if is_error(s):
        return s
    w = _div((pa[0], pa[1]), (pb[0], pb[1]))
    return NUM if w is None else _out(w[0], w[1], s)


@register("IMPOWER", family=F, min_args=2, max_args=2)
def impower(z, n):
    p = _parse(z)
    if is_error(p):
        return p
    k = num(n)
    if is_error(k):
        return k
    x, y = p[0], p[1]
    if x == 0 and y == 0:
        return _out(0.0, 0.0, p[2]) if k > 0 else NUM
    try:
        if k == int(k) and abs(k) <= 1024:
            w = _ipow((x, y), int(abs(k)))
            if k < 0:
                w = _div((1.0, 0.0), w)
        else:
            r, th = _polar(x, y)
            rp = r ** k
            w = _clean(rp * _m.cos(k * th), rp * _m.sin(k * th))
        if w is None:
            return NUM
    except (OverflowError, ZeroDivisionError, ValueError):
        return NUM
    return _out(w[0], w[1], p[2])


@register("IMSQRT", family=F, min_args=1, max_args=1)
def imsqrt(z):
    p = _parse(z)
    if is_error(p):
        return p
    if p[0] == 0 and p[1] == 0:
        return _out(0.0, 0.0, p[2])
    r, th = _polar(p[0], p[1])
    s = _m.sqrt(r)
    re_, im = _clean(s * _m.cos(th / 2), s * _m.sin(th / 2))
    return _out(re_, im, p[2])


@register("IMEXP", family=F, min_args=1, max_args=1)
def imexp(z):
    p = _parse(z)
    if is_error(p):
        return p
    try:
        e = _m.exp(p[0])
    except OverflowError:
        return NUM
    return _out(e * _m.cos(p[1]), e * _m.sin(p[1]), p[2])


@register("IMLN", family=F, min_args=1, max_args=1)
def imln(z):
    return _log(z)


@register("IMLOG10", family=F, min_args=1, max_args=1)
def imlog10(z):
    return _log(z, _m.log(10))


@register("IMLOG2", family=F, min_args=1, max_args=1)
def imlog2(z):
    return _log(z, _m.log(2))


@register("IMSIN", family=F, min_args=1, max_args=1)
def imsin(z):
    return _apply(z, _sin)


@register("IMCOS", family=F, min_args=1, max_args=1)
def imcos(z):
    return _apply(z, _cos)


@register("IMSINH", family=F, min_args=1, max_args=1)
def imsinh(z):
    return _apply(z, _sinh)


@register("IMCOSH", family=F, min_args=1, max_args=1)
def imcosh(z):
    return _apply(z, _cosh)


@register("IMTAN", family=F, min_args=1, max_args=1)
def imtan(z):
    return _apply(z, lambda x, y: _div(_sin(x, y), _cos(x, y)))


@register("IMCOT", family=F, min_args=1, max_args=1)
def imcot(z):
    return _apply(z, lambda x, y: _div(_cos(x, y), _sin(x, y)))


@register("IMSEC", family=F, min_args=1, max_args=1)
def imsec(z):
    return _apply(z, _cos, invert=True)


@register("IMCSC", family=F, min_args=1, max_args=1)
def imcsc(z):
    return _apply(z, _sin, invert=True)


@register("IMSECH", family=F, min_args=1, max_args=1)
def imsech(z):
    return _apply(z, _cosh, invert=True)


@register("IMCSCH", family=F, min_args=1, max_args=1)
def imcsch(z):
    return _apply(z, _sinh, invert=True)



# ---- CONVERT -------------------------------------------------------------
# Our unit table (team rule, not yet checked against the published unit list):
# each unit is (kind, factor to the base unit of its kind). Temperature is
# not a factor: it is converted through kelvin. Units not in this table are
# not done yet and answer #N/A, as an unknown unit does.
_UNITS = {
    "g": ("mass", 1.0), "lbm": ("mass", 453.59237),
    "ozm": ("mass", 28.349523125), "stone": ("mass", 6350.29318),
    "ton": ("mass", 907184.74),
    "m": ("distance", 1.0), "mi": ("distance", 1609.344),
    "in": ("distance", 0.0254), "ft": ("distance", 0.3048),
    "yd": ("distance", 0.9144),
    "yr": ("time", 31557600.0), "day": ("time", 86400.0),
    "hr": ("time", 3600.0), "mn": ("time", 60.0),
    "sec": ("time", 1.0), "s": ("time", 1.0),
    "l": ("volume", 0.001), "lt": ("volume", 0.001), "L": ("volume", 0.001),
    "C": ("temperature", None), "cel": ("temperature", None),
    "F": ("temperature", None), "fah": ("temperature", None),
    "K": ("temperature", None), "kel": ("temperature", None),
}
_TEMP_SCALE = {"C": "C", "cel": "C", "F": "F", "fah": "F", "K": "K", "kel": "K"}
_PREFIX = {"Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9,
           "M": 1e6, "k": 1e3, "d": 1e-1, "c": 1e-2, "m": 1e-3, "u": 1e-6,
           "n": 1e-9, "p": 1e-12, "f": 1e-15, "a": 1e-18, "z": 1e-21,
           "y": 1e-24}
_PREFIXABLE = ("g", "m")                 # the only units we take a prefix on


def _unit(name):
    """(kind, factor, scale) of a unit name, or None. A unit name is exact
    (case-sensitive), or a metric prefix and a prefixable unit, as in kg."""
    if name in _UNITS:
        kind, f = _UNITS[name]
        return kind, f, _TEMP_SCALE.get(name)
    if len(name) > 1 and name[0] in _PREFIX and name[1:] in _PREFIXABLE:
        kind, f = _UNITS[name[1:]]
        return kind, f * _PREFIX[name[0]], None
    return None


def _to_kelvin(x, scale):
    if scale == "C":
        return x + 273.15
    if scale == "F":
        return (x - 32.0) * 5.0 / 9.0 + 273.15
    return x


def _from_kelvin(k, scale):
    if scale == "C":
        return k - 273.15
    if scale == "F":
        return (k - 273.15) * 9.0 / 5.0 + 32.0
    return k


@register("CONVERT", family=F, min_args=3, max_args=3)
def convert(number, from_unit, to_unit):
    x = num(number)
    if is_error(x):
        return x
    a = scalar(from_unit)
    if is_error(a):
        return a
    b = scalar(to_unit)
    if is_error(b):
        return b
    if not isinstance(a, str) or not isinstance(b, str):
        return VALUE
    ua, ub = _unit(a), _unit(b)
    if ua is None or ub is None or ua[0] != ub[0]:
        return NA                                    # unknown unit, or two kinds
    if ua[0] == "temperature":
        if ua[2] is None or ub[2] is None:
            return NA
        out = _from_kelvin(_to_kelvin(x, ua[2]), ub[2])
    else:
        out = x * ua[1] / ub[1]
    # 15 significant digits: 12 feet to inches is 12, not 12.000000000000002
    return float("%.15g" % out)
