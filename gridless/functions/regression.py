"""Regression and two-sample tests (family statistics), split out of
statistics.py: LINEST, LOGEST, TREND, FORECAST[.LINEAR], RSQ, STEYX,
COVARIANCE.P/S, T.TEST, CHISQ.TEST.

LINEST/LOGEST/TREND answer arrays and so are registered arrays=True: they
receive whole ranges, not one cell at a time (docs/ARRAYS.md A3).  The t and
chi-square tail probabilities reuse distributions.py (beta_i, gamma_q)."""
import math as _m

from gridless.functions import register
from gridless.values import (RangeValue, VALUE, NUM, DIV0, NA, is_error)
from gridless.functions._util import is_num, grid
from gridless.functions.distributions import beta_i, gamma_q

F = "statistics"


# ---- shared linear algebra -------------------------------------------------

def _flat_nums(v):
    """Every cell of an argument as a flat list of floats, in reading order.
    An error cell is returned as the error; a non-number cell is #VALUE!."""
    out = []
    for row in grid(v):
        for x in row:
            if is_error(x):
                return x
            if not is_num(x):
                return VALUE
            out.append(float(x))
    return out


def _design(known_ys, known_xs, const):
    """Build (y, X, k, orient) for least squares.

    y is the flat observation vector (length n).  X is a list of n rows, each
    a list of the predictor values for that observation (a leading 1.0 when
    const).  k is the number of independent variables.  orient is the shape
    of known_ys ('col', 'row' or 'cell') so TREND can shape its answer.
    Returns an ErrorValue instead on bad input."""
    gy = grid(known_ys)
    nrows, ncols = len(gy), (len(gy[0]) if gy else 0)
    orient = "row" if (nrows == 1 and ncols > 1) else "col"
    y = _flat_nums(known_ys)
    if is_error(y):
        return y
    n = len(y)
    if n == 0:
        return VALUE

    if known_xs is None:
        xcols = [[float(i + 1)] for i in range(n)]   # x = 1,2,...,n
        k = 1
    else:
        gx = grid(known_xs)
        # error / type check on every x cell
        xv = _flat_nums(known_xs)
        if is_error(xv):
            return xv
        xr, xc = len(gx), (len(gx[0]) if gx else 0)
        if xr * xc == n:
            # one variable laid out the same way as y (or a plain line)
            k = 1
            xcols = [[v] for v in xv]
        elif orient == "col" and xr == n:
            k = xc
            xcols = [[float(gx[i][j]) for j in range(xc)] for i in range(n)]
        elif orient == "row" and xc == n:
            k = xr
            xcols = [[float(gx[i][j]) for i in range(xr)] for j in range(n)]
        else:
            return NA                      # xs and ys do not line up
    X = [([1.0] + row) if const else row[:] for row in xcols]
    return y, X, k, orient


def _matmul_t(X):
    """X^T X and the dimensions."""
    n = len(X)
    p = len(X[0])
    xtx = [[_m.fsum(X[i][a] * X[i][b] for i in range(n)) for b in range(p)]
           for a in range(p)]
    return xtx, n, p


def _solve_and_inverse(xtx, xty):
    """Solve (X^T X) coef = X^T y and return (coef, inverse of X^T X).
    Gauss-Jordan on the augmented matrix; None if singular."""
    p = len(xtx)
    aug = [list(xtx[i]) + [1.0 if j == i else 0.0 for j in range(p)] + [xty[i]]
           for i in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda i: abs(aug[i][c]))
        if abs(aug[piv][c]) < 1e-300:
            return None
        aug[c], aug[piv] = aug[piv], aug[c]
        d = aug[c][c]
        aug[c] = [v / d for v in aug[c]]
        for i in range(p):
            if i != c and aug[i][c] != 0.0:
                f = aug[i][c]
                aug[i] = [a - f * b for a, b in zip(aug[i], aug[c])]
    inv = [[aug[i][p + j] for j in range(p)] for i in range(p)]
    coef = [aug[i][2 * p] for i in range(p)]
    return coef, inv


def _fit(y, X, const):
    """Least squares.  Returns a dict with coef (intercept first when const),
    predictions, residual sums, or an ErrorValue if the system is singular."""
    xtx, n, p = _matmul_t(X)
    xty = [_m.fsum(X[i][a] * y[i] for i in range(n)) for a in range(p)]
    sol = _solve_and_inverse(xtx, xty)
    if sol is None:
        return NUM
    coef, inv = sol
    yhat = [_m.fsum(coef[a] * X[i][a] for a in range(p)) for i in range(n)]
    ssresid = _m.fsum((y[i] - yhat[i]) ** 2 for i in range(n))
    if const:
        ybar = _m.fsum(y) / n
        sstot = _m.fsum((v - ybar) ** 2 for v in y)
    else:
        sstot = _m.fsum(v * v for v in y)
    ssreg = sstot - ssresid
    return {"coef": coef, "inv": inv, "yhat": yhat, "n": n, "p": p,
            "ssresid": ssresid, "ssreg": ssreg, "sstot": sstot}


def _linest_array(fit, k, const, stats):
    """The LINEST/LOGEST answer as a list of rows (k+1 columns)."""
    coef = fit["coef"]
    # Excel order: m_k, ..., m_1, b.  coef is [b, m_1, ..., m_k] when const.
    if const:
        b = coef[0]
        ms = coef[1:]
    else:
        b = 0.0
        ms = coef
    row1 = list(reversed(ms)) + [b]
    if not stats:
        return [row1]

    n, p = fit["n"], fit["p"]
    df = n - p                                   # residual degrees of freedom
    ssresid, ssreg, sstot = fit["ssresid"], fit["ssreg"], fit["sstot"]
    sey2 = ssresid / df if df > 0 else 0.0
    sey = _m.sqrt(sey2) if sey2 > 0 else 0.0
    inv = fit["inv"]
    # standard errors: sqrt(sey^2 * diag of (X^T X)^-1), same order as coef
    se = [_m.sqrt(sey2 * inv[i][i]) if sey2 * inv[i][i] > 0 else 0.0
          for i in range(p)]
    if const:
        se_b = se[0]
        se_ms = se[1:]
    else:
        se_b = NA
        se_ms = se
    row2 = list(reversed(se_ms)) + [se_b]
    r2 = ssreg / sstot if sstot != 0 else 1.0
    dfreg = k                                    # number of x variables
    f = (ssreg / dfreg) / sey2 if sey2 > 0 and dfreg > 0 else NUM
    width = k + 1
    pad = [NA] * (width - 2) if width > 2 else []
    row3 = [r2, sey] + pad
    row4 = [f, float(df)] + pad
    row5 = [ssreg, ssresid] + pad
    return [row1, row2, row3, row4, row5]


# ---- LINEST / LOGEST / TREND -----------------------------------------------

@register("LINEST", family=F, min_args=1, max_args=4, arrays=True)
def linest(known_ys, known_xs=None, const=None, stats=None):
    c = True if const is None else _truthy(const)
    s = False if stats is None else _truthy(stats)
    d = _design(known_ys, known_xs, c)
    if is_error(d):
        return d
    y, X, k, _ = d
    fit = _fit(y, X, c)
    if is_error(fit):
        return fit
    return RangeValue(_linest_array(fit, k, c, s))


@register("LOGEST", family=F, min_args=1, max_args=4, arrays=True)
def logest(known_ys, known_xs=None, const=None, stats=None):
    c = True if const is None else _truthy(const)
    s = False if stats is None else _truthy(stats)
    # take ln of every y; y must be positive
    yv = _flat_nums(known_ys)
    if is_error(yv):
        return yv
    if any(v <= 0 for v in yv):
        return NUM
    d = _design(known_ys, known_xs, c)
    if is_error(d):
        return d
    y, X, k, _ = d
    yln = [_m.log(v) for v in y]
    fit = _fit(yln, X, c)
    if is_error(fit):
        return fit
    arr = _linest_array(fit, k, c, s)
    # row 1 coefficients are exponentiated; stats rows stay as computed
    arr[0] = [_m.exp(v) for v in arr[0]]
    return RangeValue(arr)


@register("TREND", family=F, min_args=1, max_args=4, arrays=True)
def trend(known_ys, known_xs=None, new_xs=None, const=None):
    c = True if const is None else _truthy(const)
    d = _design(known_ys, known_xs, c)
    if is_error(d):
        return d
    y, X, k, orient = d
    fit = _fit(y, X, c)
    if is_error(fit):
        return fit
    coef = fit["coef"]
    # build the predictor rows for the points to predict
    if new_xs is None:
        px = [row[1:] if c else row[:] for row in X]   # strip the 1.0
        shape_rows = len(px)
        out_shape = (shape_rows, 1) if orient == "col" else (1, shape_rows)
    else:
        gx = grid(new_xs)
        nr, nc = len(gx), (len(gx[0]) if gx else 0)
        if k == 1:
            flat = _flat_nums(new_xs)
            if is_error(flat):
                return flat
            px = [[v] for v in flat]
            out_shape = (nr, nc)
        elif orient == "col" and nc == k:
            px = [[float(gx[i][j]) for j in range(nc)] for i in range(nr)]
            out_shape = (nr, 1)
        elif orient == "row" and nr == k:
            px = [[float(gx[i][j]) for i in range(nr)] for j in range(nc)]
            out_shape = (1, nc)
        else:
            return NA
    preds = []
    for row in px:
        xr = ([1.0] + row) if c else row
        preds.append(_m.fsum(coef[a] * xr[a] for a in range(len(coef))))
    r, cc = out_shape
    return RangeValue([preds[i * cc:(i + 1) * cc] for i in range(r)])


def _truthy(v):
    from gridless.values import to_bool
    b = to_bool(v)
    return bool(b) if not is_error(b) else True


# ---- FORECAST / RSQ / STEYX / COVARIANCE -----------------------------------

def _pairs(ys, xs):
    """Numeric (y, x) pairs; #N/A if the two series differ in length."""
    a, b = [], []
    for row in grid(ys):
        for v in row:
            if is_error(v):
                return v
            a.append(v)
    for row in grid(xs):
        for v in row:
            if is_error(v):
                return v
            b.append(v)
    if len(a) != len(b):
        return NA
    out = [(float(y), float(x)) for y, x in zip(a, b)
           if is_num(y) and is_num(x)]
    return out


def _sums(pairs):
    n = len(pairs)
    my = _m.fsum(p[0] for p in pairs) / n
    mx = _m.fsum(p[1] for p in pairs) / n
    sxy = _m.fsum((y - my) * (x - mx) for y, x in pairs)
    sxx = _m.fsum((x - mx) ** 2 for _, x in pairs)
    syy = _m.fsum((y - my) ** 2 for y, _ in pairs)
    return n, my, mx, sxy, sxx, syy


@register("FORECAST", "FORECAST.LINEAR", family=F, min_args=3, max_args=3,
          refs=True)
def forecast(x, known_ys, known_xs):
    from gridless.functions._util import num
    xv = num(x)
    if is_error(xv):
        return xv
    pairs = _pairs(known_ys, known_xs)
    if is_error(pairs):
        return pairs
    if not pairs:
        return DIV0
    n, my, mx, sxy, sxx, _ = _sums(pairs)
    if sxx == 0:
        return DIV0
    b = sxy / sxx
    return my + b * (xv - mx)


@register("RSQ", family=F, min_args=2, max_args=2, refs=True)
def rsq(known_ys, known_xs):
    pairs = _pairs(known_ys, known_xs)
    if is_error(pairs):
        return pairs
    if len(pairs) < 2:
        return DIV0
    _, _, _, sxy, sxx, syy = _sums(pairs)
    if sxx == 0 or syy == 0:
        return DIV0
    r = sxy / _m.sqrt(sxx * syy)
    return r * r


@register("STEYX", family=F, min_args=2, max_args=2, refs=True)
def steyx(known_ys, known_xs):
    pairs = _pairs(known_ys, known_xs)
    if is_error(pairs):
        return pairs
    n = len(pairs)
    if n < 3:
        return DIV0
    _, _, _, sxy, sxx, syy = _sums(pairs)
    if sxx == 0:
        return DIV0
    val = (syy - sxy * sxy / sxx) / (n - 2)
    return _m.sqrt(val) if val > 0 else 0.0


@register("COVARIANCE.P", "COVAR", family=F, min_args=2, max_args=2, refs=True)
def covariance_p(a, b):
    pairs = _pairs(a, b)
    if is_error(pairs):
        return pairs
    if not pairs:
        return DIV0
    n, _, _, sxy, _, _ = _sums(pairs)
    return sxy / n


@register("COVARIANCE.S", family=F, min_args=2, max_args=2, refs=True)
def covariance_s(a, b):
    pairs = _pairs(a, b)
    if is_error(pairs):
        return pairs
    n = len(pairs)
    if n < 2:
        return DIV0
    _, _, _, sxy, _, _ = _sums(pairs)
    return sxy / (n - 1)


# ---- T.TEST / CHISQ.TEST ----------------------------------------------------

def _numlist(v):
    """Numbers in a range, text/blank/boolean skipped; first error returned."""
    out = []
    for row in grid(v):
        for x in row:
            if is_error(x):
                return x
            if is_num(x):
                out.append(float(x))
    return out


def _t_tail(t, df):
    """P(|T| > |t|) for df degrees of freedom (one tail is half of this)."""
    return beta_i(df / 2.0, 0.5, df / (df + t * t))


@register("T.TEST", "TTEST", family=F, min_args=4, max_args=4, refs=True)
def t_test(array1, array2, tails, ttype):
    from gridless.functions._util import num
    tl, ty = num(tails), num(ttype)
    for e in (tl, ty):
        if is_error(e):
            return e
    tl, ty = _m.trunc(tl), _m.trunc(ty)
    if tl not in (1, 2) or ty not in (1, 2, 3):
        return NUM
    if ty == 1:                                   # paired
        pairs = _pairs(array1, array2)
        if is_error(pairs):
            return pairs
        n = len(pairs)
        if n < 2:
            return DIV0
        diffs = [y - x for y, x in pairs]
        md = _m.fsum(diffs) / n
        sd2 = _m.fsum((d - md) ** 2 for d in diffs) / (n - 1)
        if sd2 == 0:
            return DIV0
        t = md / _m.sqrt(sd2 / n)
        df = n - 1
    else:
        a, b = _numlist(array1), _numlist(array2)
        if is_error(a):
            return a
        if is_error(b):
            return b
        n1, n2 = len(a), len(b)
        if n1 < 2 or n2 < 2:
            return DIV0
        m1, m2 = _m.fsum(a) / n1, _m.fsum(b) / n2
        v1 = _m.fsum((x - m1) ** 2 for x in a) / (n1 - 1)
        v2 = _m.fsum((x - m2) ** 2 for x in b) / (n2 - 1)
        if ty == 2:                               # equal variance (pooled)
            sp2 = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
            denom = sp2 * (1.0 / n1 + 1.0 / n2)
            df = n1 + n2 - 2
        else:                                     # unequal variance (Welch)
            denom = v1 / n1 + v2 / n2
            num_df = (v1 / n1 + v2 / n2) ** 2
            den_df = (v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1)
            df = num_df / den_df if den_df > 0 else (n1 + n2 - 2)
        if denom <= 0:
            return DIV0
        t = (m1 - m2) / _m.sqrt(denom)
    tail = _t_tail(t, df)
    return tail if tl == 2 else tail / 2.0


@register("CHISQ.TEST", "CHITEST", family=F, min_args=2, max_args=2, refs=True)
def chisq_test(actual, expected):
    ga, ge = grid(actual), grid(expected)
    r, c = len(ga), (len(ga[0]) if ga else 0)
    if r != len(ge) or (ge and c != len(ge[0])):
        return NA
    chi = 0.0
    cells = 0
    for i in range(r):
        for j in range(c):
            a, e = ga[i][j], ge[i][j]
            if is_error(a):
                return a
            if is_error(e):
                return e
            if not is_num(a) or not is_num(e):
                return VALUE
            if e == 0:
                return DIV0
            chi += (float(a) - float(e)) ** 2 / float(e)
            cells += 1
    if r == 1 or c == 1:
        df = cells - 1
    else:
        df = (r - 1) * (c - 1)
    if df < 1:
        return NA
    return gamma_q(df / 2.0, chi / 2.0)
