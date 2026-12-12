"""Engineering: base conversions (BIN, OCT, HEX), bit operators, ERF, DELTA, GESTEP.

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
from gridless.functions import register
from gridless.values import BLANK, VALUE, NUM, is_error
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
