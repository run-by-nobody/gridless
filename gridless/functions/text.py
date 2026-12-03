"""Text functions. Positions are 1-based, as in a spreadsheet."""
import math as _m
import re
from gridless.functions import register
from gridless.values import (BLANK, RangeValue, VALUE, NUM, NA, is_error,
                             to_number, to_text, to_bool)
from gridless.functions._util import scalar, num, round_dec, is_num
from gridless.functions import _criteria
from gridless.numfmt import format_value

F = "text"


def _txt(v):
    return to_text(scalar(v))


def _count(v, default=None):
    """A length or position argument: truncated, an error stays an error."""
    if v is None or v is BLANK:
        if default is not None:
            return default
    n = num(v)
    return n if is_error(n) else int(n)


@register("LEN", family=F, min_args=1, max_args=1)
def len_(s):
    s = _txt(s)
    return s if is_error(s) else float(len(s))


@register("LEFT", family=F, min_args=1, max_args=2)
def left(s, n=None):
    s, n = _txt(s), _count(n, 1)
    if is_error(s):
        return s
    if is_error(n):
        return n
    return VALUE if n < 0 else s[:n]


@register("RIGHT", family=F, min_args=1, max_args=2)
def right(s, n=None):
    s, n = _txt(s), _count(n, 1)
    if is_error(s):
        return s
    if is_error(n):
        return n
    if n < 0:
        return VALUE
    return s[len(s) - n:] if 0 < n < len(s) else (s if n else "")


@register("MID", family=F, min_args=3, max_args=3)
def mid(s, start, n):
    s, start, n = _txt(s), _count(start), _count(n)
    for v in (s, start, n):
        if is_error(v):
            return v
    if start < 1 or n < 0:
        return VALUE
    return s[start - 1:start - 1 + n]


def _locate(needle, hay, start, wild):
    needle, hay, start = _txt(needle), _txt(hay), _count(start, 1)
    for v in (needle, hay, start):
        if is_error(v):
            return v
    if start < 1 or start > len(hay) + (1 if needle == "" else 0):
        return VALUE
    if not wild:
        i = hay.find(needle, start - 1)
        return VALUE if i < 0 else float(i + 1)
    rx = _criteria.wildcard(needle + "*")
    for i in range(start - 1, len(hay) + 1):
        if rx.match(hay[i:]):
            return float(i + 1)
    return VALUE


@register("FIND", family=F, min_args=2, max_args=3)
def find(needle, hay, start=None):
    """Case matters, no wildcards. Not found: #VALUE!."""
    return _locate(needle, hay, start, False)


@register("SEARCH", family=F, min_args=2, max_args=3)
def search(needle, hay, start=None):
    """Without case, with the wildcards ? * and ~. Not found: #VALUE!."""
    return _locate(needle, hay, start, True)


@register("SUBSTITUTE", family=F, min_args=3, max_args=4)
def substitute(s, old, new, instance=None):
    s, old, new = _txt(s), _txt(old), _txt(new)
    for v in (s, old, new):
        if is_error(v):
            return v
    if instance is None or instance is BLANK:
        return s.replace(old, new) if old else s
    k = _count(instance)
    if is_error(k):
        return k
    if k < 1:
        return VALUE
    if not old:
        return s
    i = -1
    for _ in range(k):
        i = s.find(old, i + 1)
        if i < 0:
            return s
    return s[:i] + new + s[i + len(old):]


@register("REPLACE", family=F, min_args=4, max_args=4)
def replace(s, start, n, new):
    s, start, n, new = _txt(s), _count(start), _count(n), _txt(new)
    for v in (s, start, n, new):
        if is_error(v):
            return v
    if start < 1 or n < 0:
        return VALUE
    return s[:start - 1] + new + s[start - 1 + n:]


@register("TRIM", family=F, min_args=1, max_args=1)
def trim(s):
    """Only the space character: leading, trailing, and runs between words."""
    s = _txt(s)
    return s if is_error(s) else " ".join(p for p in s.split(" ") if p)


@register("CLEAN", family=F, min_args=1, max_args=1)
def clean(s):
    s = _txt(s)
    return s if is_error(s) else "".join(ch for ch in s if ord(ch) >= 32)


@register("UPPER", family=F, min_args=1, max_args=1)
def upper(s):
    s = _txt(s)
    return s if is_error(s) else s.upper()


@register("LOWER", family=F, min_args=1, max_args=1)
def lower(s):
    s = _txt(s)
    return s if is_error(s) else s.lower()


@register("PROPER", family=F, min_args=1, max_args=1)
def proper(s):
    """A letter is a capital when the character before it is not a letter."""
    s = _txt(s)
    if is_error(s):
        return s
    out, prev = [], False
    for ch in s:
        out.append(ch.lower() if prev else ch.upper())
        prev = ch.isalpha()
    return "".join(out)


def _pieces(args):
    out = []
    for a in args:
        vals = a.flat() if isinstance(a, RangeValue) else [a]
        for v in vals:
            if is_error(v):
                return v
            out.append(v)
    return out


@register("CONCAT", family=F, min_args=1)
def concat(*args):
    vals = _pieces(args)
    return vals if is_error(vals) else "".join(to_text(v) for v in vals)


@register("CONCATENATE", family=F, min_args=1)
def concatenate(*args):
    """The old one: no ranges, only values."""
    out = []
    for a in args:
        s = _txt(a)
        if is_error(s):
            return s
        out.append(s)
    return "".join(out)


@register("TEXTJOIN", family=F, min_args=3)
def textjoin(delimiter, ignore_empty, *args):
    d, skip = _txt(delimiter), to_bool(scalar(ignore_empty))
    if is_error(d):
        return d
    if is_error(skip):
        return skip
    vals = _pieces(args)
    if is_error(vals):
        return vals
    texts = [to_text(v) for v in vals]
    if skip:
        texts = [t for t in texts if t != ""]
    out = d.join(texts)
    return VALUE if len(out) > 32767 else out


@register("REPT", family=F, min_args=2, max_args=2)
def rept(s, n):
    s, n = _txt(s), _count(n)
    if is_error(s):
        return s
    if is_error(n):
        return n
    if n < 0 or len(s) * n > 32767:
        return VALUE
    return s * n


@register("EXACT", family=F, min_args=2, max_args=2)
def exact(a, b):
    a, b = _txt(a), _txt(b)
    if is_error(a):
        return a
    return b if is_error(b) else a == b


@register("CHAR", family=F, min_args=1, max_args=1)
def char(n):
    n = _count(n)
    if is_error(n):
        return n
    return VALUE if n < 1 or n > 255 else chr(n)


@register("UNICHAR", family=F, min_args=1, max_args=1)
def unichar(n):
    n = _count(n)
    if is_error(n):
        return n
    return VALUE if n < 1 or n > 0x10FFFF or 0xD800 <= n <= 0xDFFF else chr(n)


@register("CODE", "UNICODE", family=F, min_args=1, max_args=1)
def code(s):
    s = _txt(s)
    if is_error(s):
        return s
    return VALUE if s == "" else float(ord(s[0]))


@register("T", family=F, min_args=1, max_args=1)
def t(v):
    v = scalar(v)
    return v if isinstance(v, str) else ""


def parse_number(s):
    """Text as a number, the way VALUE reads it: spaces, thousands commas,
    a percent sign, a currency sign, parentheses for a negative."""
    t = s.strip()
    if not t:
        return VALUE
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1].strip()
    pct = t.endswith("%")
    if pct:
        t = t[:-1].strip()
    if t[:1] in "$€£":
        t = t[1:]
    elif t[:2] in ("-$", "+$"):
        t = t[0] + t[2:]
    if "," in t:
        head = t.split(".")[0].lstrip("+-")
        groups = head.split(",")
        if not groups[0] or len(groups[0]) > 3 or any(len(g) != 3 for g in groups[1:]):
            return VALUE
        t = t.replace(",", "")
    if not t or t.lower().strip("+-") in ("inf", "infinity", "nan") or "_" in t:
        return VALUE
    try:
        x = float(t)
    except ValueError:
        return VALUE
    if pct:
        x /= 100
    return -x if neg else x


@register("VALUE", family=F, min_args=1, max_args=1)
def value(v):
    v = scalar(v)
    if is_error(v):
        return v
    if isinstance(v, bool):
        return VALUE                   # VALUE(TRUE) is an error, unlike TRUE+0
    if is_num(v):
        return float(v)
    if v is BLANK:
        return 0.0
    return parse_number(v)


@register("FIXED", family=F, min_args=1, max_args=3)
def fixed(x, decimals=None, no_commas=None):
    x, d = num(x), _count(decimals, 2)
    if is_error(x):
        return x
    if is_error(d):
        return d
    plain = to_bool(scalar(no_commas)) if no_commas is not None else False
    if is_error(plain):
        return plain
    x = round_dec(x, d, "half")
    s = "%.*f" % (max(d, 0), x) if plain else "{:,.{p}f}".format(x, p=max(d, 0))
    return s


@register("TEXT", family=F, min_args=2, max_args=2)
def text(v, fmt):
    """A value written with a number format code: numbers, dates, times, fractions,
    sections and conditions (gridless/numfmt.py). A code it cannot apply is #VALUE!."""
    v, fmt = scalar(v), _txt(fmt)
    if is_error(v):
        return v
    if is_error(fmt):
        return fmt
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, str):
        n = parse_number(v)
        if not is_error(n):
            v = n                       # text that reads as a number is formatted as one
    elif v is BLANK:
        v = 0.0
    if fmt == "":
        return ""
    out = format_value(v if isinstance(v, str) else to_number(v), fmt)
    return VALUE if out is None else out


@register("DOLLAR", family=F, min_args=1, max_args=2)
def dollar(x, decimals=None):
    """x as currency text: $#,##0.00, negatives in parentheses; decimals < 0 rounds left of the point."""
    x, d = num(x), _count(decimals, 2)
    if is_error(x):
        return x
    if is_error(d):
        return d
    if d > 127:
        return VALUE
    x = round_dec(x, d, "half")
    body = "$#,##0" + ("." + "0" * d if d > 0 else "")
    out = format_value(x, body + ";(" + body + ")")
    return VALUE if out is None else out
