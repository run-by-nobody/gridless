"""The criteria language of SUMIF, COUNTIF, AVERAGEIF and the *IFS functions.

A criterion is a scalar:
  10, "10"        equal to 10 (number cells, and text cells that read as 10)
  ">=10" "<5"     comparison; with a number, only number cells are compared
  "<>x"           different from
  "a*" "?b" "~*"  wildcards on text, without case; ~ escapes * ? ~
  ""              blank cells and empty text;   "="  blank cells only
  "<>"            every cell that is not blank
"""
import re
from gridless.values import BLANK, is_error, to_number
from gridless.functions._util import is_num

_OPS = (">=", "<=", "<>", ">", "<", "=")


def _wild(pattern):
    out, i = [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "~" and i + 1 < len(pattern) and pattern[i + 1] in "*?~":
            out.append(re.escape(pattern[i + 1]))
            i += 2
            continue
        out.append(".*" if ch == "*" else "." if ch == "?" else re.escape(ch))
        i += 1
    return re.compile("".join(out) + r"\Z", re.I | re.S)


def wildcard(pattern):
    """Public: the compiled pattern of a wildcard text (MATCH, SEARCH, XLOOKUP)."""
    return _wild(pattern)


def _as_number(text):
    t = text.strip()
    if not t:
        return None
    n = to_number(t)
    return None if is_error(n) else n


def make(criterion):
    """Return a predicate cell_value -> bool for one criterion."""
    op, operand, bare = "=", criterion, True
    if isinstance(criterion, str):
        for o in _OPS:
            if criterion.startswith(o):
                op, operand, bare = o, criterion[len(o):], False
                break
    elif criterion is BLANK:
        operand = 0.0        # a reference to an empty cell is the criterion 0

    if isinstance(operand, bool) or (isinstance(operand, str)
                                     and operand.upper() in ("TRUE", "FALSE")):
        want = (operand if isinstance(operand, bool)
                else operand.upper() == "TRUE")
        if op == "=":
            return lambda v: isinstance(v, bool) and v == want
        if op == "<>":
            return lambda v: not (isinstance(v, bool) and v == want)
        return lambda v: False

    n = operand if is_num(operand) else (
        _as_number(operand) if isinstance(operand, str) else None)
    if n is not None:
        n = float(n)

        def eq(v):
            if is_num(v):
                return v == n
            if isinstance(v, str):
                m = _as_number(v)
                return m is not None and m == n
            return False
        if op == "=":
            return eq
        if op == "<>":
            return lambda v: not eq(v)
        test = {">": lambda a: a > n, "<": lambda a: a < n,
                ">=": lambda a: a >= n, "<=": lambda a: a <= n}[op]
        return lambda v: is_num(v) and test(v)

    text = operand if isinstance(operand, str) else ""
    if text == "":
        if op == "=" and bare:       # ""   blank cells and empty text
            return lambda v: v is BLANK or (isinstance(v, str) and v == "")
        if op == "=":                # "="  truly blank cells only
            return lambda v: v is BLANK
        if op == "<>":               # "<>" everything that is not blank
            return lambda v: v is not BLANK
        return lambda v: False
    if op in ("=", "<>"):
        rx = _wild(text)

        def match(v):
            return isinstance(v, str) and rx.match(v) is not None
        return match if op == "=" else (lambda v: not match(v))
    low = text.lower()
    test = {">": lambda a: a > low, "<": lambda a: a < low,
            ">=": lambda a: a >= low, "<=": lambda a: a <= low}[op]
    return lambda v: isinstance(v, str) and test(v.lower())


def matching(pairs):
    """Positions (r, c) where every (range, criterion) pair matches.

    pairs: list of (RangeValue or scalar, criterion). All ranges must have the
    same shape, otherwise None is returned (the caller answers #VALUE!).
    """
    from gridless.functions._util import grid
    grids = [grid(rng) for rng, _ in pairs]
    preds = [make(c) for _, c in pairs]
    nr, nc = len(grids[0]), len(grids[0][0]) if grids[0] else 0
    for g in grids:
        if len(g) != nr or (g and len(g[0]) != nc):
            return None
    out = []
    for r in range(nr):
        for c in range(nc):
            if all(p(g[r][c]) for g, p in zip(grids, preds)):
                out.append((r, c))
    return out
