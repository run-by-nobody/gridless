"""Probability distributions, standard library only (family statistics).

The numerical core, written here and nowhere else:
  - the normal curve from math.erfc, its inverse by Acklam's rational
    approximation polished with two Newton steps;
  - the regularized incomplete gamma P(a, x) (series, or continued fraction
    past a + 1) and the regularized incomplete beta I_x(a, b) (continued
    fraction, Lentz), the two functions every other law reduces to;
  - inverses by bisection on the cumulative function: slower than Newton,
    but it cannot wander off, and 200 halvings reach the last bit.
Imported by statistics.py.
"""
import math as _m
from gridless.functions import register
from gridless.values import NUM, NA, DIV0, VALUE, is_error, to_bool
from gridless.functions._util import num, numbers, finite

F = "statistics"
_EPS = 1e-15
_TINY = 1e-300


# ---- core -----------------------------------------------------------------

def phi_cdf(x):
    return 0.5 * _m.erfc(-x / _m.sqrt(2.0))


def phi_pdf(x):
    return _m.exp(-0.5 * x * x) / _m.sqrt(2.0 * _m.pi)


_A = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
      1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
_B = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
      6.680131188771972e+01, -1.328068155288572e+01)
_C = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
      -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
_D = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
      3.754408661907416e+00)


def phi_inv(p):
    """Inverse of the standard normal cumulative function, 0 < p < 1."""
    if p < 0.02425:
        q = _m.sqrt(-2 * _m.log(p))
        x = (((((_C[0] * q + _C[1]) * q + _C[2]) * q + _C[3]) * q + _C[4]) * q + _C[5]) / \
            ((((_D[0] * q + _D[1]) * q + _D[2]) * q + _D[3]) * q + 1)
    elif p > 1 - 0.02425:
        q = _m.sqrt(-2 * _m.log(1 - p))
        x = -(((((_C[0] * q + _C[1]) * q + _C[2]) * q + _C[3]) * q + _C[4]) * q + _C[5]) / \
            ((((_D[0] * q + _D[1]) * q + _D[2]) * q + _D[3]) * q + 1)
    else:
        q = p - 0.5
        r = q * q
        x = (((((_A[0] * r + _A[1]) * r + _A[2]) * r + _A[3]) * r + _A[4]) * r + _A[5]) * q / \
            (((((_B[0] * r + _B[1]) * r + _B[2]) * r + _B[3]) * r + _B[4]) * r + 1)
    for _ in range(2):                       # Newton, on the tail that is small
        if p < 0.5:
            e = phi_cdf(x) - p
        else:
            e = (1 - p) - 0.5 * _m.erfc(x / _m.sqrt(2.0))
        d = phi_pdf(x)
        if d == 0:
            break
        x -= e / d
    return x


def gamma_p(a, x):
    """Regularized lower incomplete gamma P(a, x), a > 0, x >= 0."""
    if x <= 0:
        return 0.0
    lead = a * _m.log(x) - x - _m.lgamma(a)
    if x < a + 1:
        ap, s, d = a, 1.0 / a, 1.0 / a
        for _ in range(100000):
            ap += 1
            d *= x / ap
            s += d
            if abs(d) < abs(s) * _EPS:
                break
        return min(1.0, s * _m.exp(lead))
    return max(0.0, 1.0 - gamma_q_cf(a, x, lead))


def gamma_q(a, x):
    """Upper tail Q(a, x) = 1 - P(a, x), accurate when it is small."""
    if x <= 0:
        return 1.0
    lead = a * _m.log(x) - x - _m.lgamma(a)
    if x < a + 1:
        return 1.0 - gamma_p(a, x)
    return gamma_q_cf(a, x, lead)


def gamma_q_cf(a, x, lead):
    b = x + 1 - a
    c = 1 / _TINY
    d = 1 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = _TINY if abs(d) < _TINY else d
        c = b + an / c
        c = _TINY if abs(c) < _TINY else c
        d = 1 / d
        e = d * c
        h *= e
        if abs(e - 1) < _EPS:
            break
    return _m.exp(lead) * h


def _beta_cf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = _TINY if abs(d) < _TINY else d
    d = 1 / d
    h = d
    for m in range(1, 100000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = _TINY if abs(d) < _TINY else d
        c = 1 + aa / c
        c = _TINY if abs(c) < _TINY else c
        d = 1 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = _TINY if abs(d) < _TINY else d
        c = 1 + aa / c
        c = _TINY if abs(c) < _TINY else c
        d = 1 / d
        e = d * c
        h *= e
        if abs(e - 1) < _EPS:
            break
    return h


def beta_i(a, b, x):
    """Regularized incomplete beta I_x(a, b), a, b > 0, 0 <= x <= 1."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lead = (_m.lgamma(a + b) - _m.lgamma(a) - _m.lgamma(b)
            + a * _m.log(x) + b * _m.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return _m.exp(lead) * _beta_cf(a, b, x) / a
    return 1.0 - _m.exp(lead) * _beta_cf(b, a, 1 - x) / b


def _bisect(cdf, p, lo, hi, increasing=True):
    """x with cdf(x) = p, for a monotone cdf; widens hi until it brackets."""
    sign = 1 if increasing else -1
    for _ in range(2000):
        if sign * (cdf(hi) - p) >= 0:
            break
        lo, hi = hi, hi * 2 if hi > 0 else 1.0
    for _ in range(300):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if sign * (cdf(mid) - p) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---- argument helpers -----------------------------------------------------

def _args(*vs):
    out = []
    for v in vs:
        n = num(v)
        if is_error(n):
            return n
        out.append(n)
    return out


def _flag(v):
    from gridless.functions._util import scalar
    b = to_bool(scalar(v))
    return b


def _res(x):
    return x if is_error(x) else finite(float(x))


def _reg(*names, mn, mx=None):
    if mx is None:
        mx = mn
    return register(*names, family=F, min_args=mn, max_args=mx)


# ---- normal ----------------------------------------------------------------

def _norm(x, mu, sd, cum):
    if sd <= 0:
        return NUM
    z = (x - mu) / sd
    return phi_cdf(z) if cum else phi_pdf(z) / sd


@_reg("NORM.DIST", "NORMDIST", mn=4)
def norm_dist(x, mu, sd, cum):
    a = _args(x, mu, sd)
    if is_error(a):
        return a
    c = _flag(cum)
    return c if is_error(c) else _res(_norm(*a, c))


@_reg("NORM.INV", "NORMINV", mn=3)
def norm_inv(p, mu, sd):
    a = _args(p, mu, sd)
    if is_error(a):
        return a
    p, mu, sd = a
    if p <= 0 or p >= 1 or sd <= 0:
        return NUM
    return _res(mu + sd * phi_inv(p))


@_reg("NORM.S.DIST", mn=2)
def norm_s_dist(z, cum):
    a = _args(z)
    if is_error(a):
        return a
    c = _flag(cum)
    return c if is_error(c) else _res(_norm(a[0], 0.0, 1.0, c))


@_reg("NORMSDIST", mn=1)
def normsdist(z):
    a = _args(z)
    return a if is_error(a) else _res(phi_cdf(a[0]))


@_reg("NORM.S.INV", "NORMSINV", mn=1)
def norm_s_inv(p):
    a = _args(p)
    if is_error(a):
        return a
    return NUM if not 0 < a[0] < 1 else _res(phi_inv(a[0]))


@_reg("STANDARDIZE", mn=3)
def standardize(x, mu, sd):
    a = _args(x, mu, sd)
    if is_error(a):
        return a
    return NUM if a[2] <= 0 else _res((a[0] - a[1]) / a[2])


@_reg("PHI", mn=1)
def phi(x):
    a = _args(x)
    return a if is_error(a) else _res(phi_pdf(a[0]))


@_reg("GAUSS", mn=1)
def gauss(x):
    a = _args(x)
    if is_error(a):
        return a
    z = a[0]           # P(0 <= Z <= z), without losing digits near 0
    return _res(0.5 * _m.erf(z / _m.sqrt(2.0)))


@_reg("CONFIDENCE.NORM", "CONFIDENCE", mn=3)
def confidence_norm(alpha, sd, n):
    a = _args(alpha, sd, n)
    if is_error(a):
        return a
    alpha, sd, n = a
    n = _m.trunc(n)
    if alpha <= 0 or alpha >= 1 or sd <= 0 or n < 1:
        return NUM
    return _res(phi_inv(1 - alpha / 2) * sd / _m.sqrt(n))


# ---- lognormal, exponential, weibull ---------------------------------------

@_reg("LOGNORM.DIST", mn=4)
def lognorm_dist(x, mu, sd, cum):
    a = _args(x, mu, sd)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, mu, sd = a
    if x <= 0 or sd <= 0:
        return NUM
    z = (_m.log(x) - mu) / sd
    return _res(phi_cdf(z) if c else phi_pdf(z) / (x * sd))


@_reg("LOGNORMDIST", mn=3)
def lognormdist(x, mu, sd):
    return lognorm_dist(x, mu, sd, True)


@_reg("LOGNORM.INV", "LOGINV", mn=3)
def lognorm_inv(p, mu, sd):
    a = _args(p, mu, sd)
    if is_error(a):
        return a
    p, mu, sd = a
    if p <= 0 or p >= 1 or sd <= 0:
        return NUM
    return _res(_m.exp(mu + sd * phi_inv(p)))


@_reg("EXPON.DIST", "EXPONDIST", mn=3)
def expon_dist(x, lam, cum):
    a = _args(x, lam)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, lam = a
    if x < 0 or lam <= 0:
        return NUM
    return _res(-_m.expm1(-lam * x) if c else lam * _m.exp(-lam * x))


@_reg("WEIBULL.DIST", "WEIBULL", mn=4)
def weibull_dist(x, k, lam, cum):
    a = _args(x, k, lam)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, k, lam = a
    if x < 0 or k <= 0 or lam <= 0:
        return NUM
    t = (x / lam) ** k
    if c:
        return _res(-_m.expm1(-t))
    if x == 0:
        return _res(k / lam if k == 1 else (0.0 if k > 1 else NUM))
    return _res(k / lam * (x / lam) ** (k - 1) * _m.exp(-t))


# ---- discrete ----------------------------------------------------------------

def _binom_pmf(k, n, p):
    if p == 0:
        return 1.0 if k == 0 else 0.0
    if p == 1:
        return 1.0 if k == n else 0.0
    return _m.exp(_m.lgamma(n + 1) - _m.lgamma(k + 1) - _m.lgamma(n - k + 1)
                  + k * _m.log(p) + (n - k) * _m.log1p(-p))


def _binom_cdf(k, n, p):
    if k >= n:
        return 1.0
    if p == 0:
        return 1.0
    if p == 1:
        return 0.0
    return beta_i(n - k, k + 1, 1 - p)


@_reg("BINOM.DIST", "BINOMDIST", mn=4)
def binom_dist(s, n, p, cum):
    a = _args(s, n, p)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    s, n, p = _m.trunc(a[0]), _m.trunc(a[1]), a[2]
    if s < 0 or s > n or p < 0 or p > 1:
        return NUM
    return _res(_binom_cdf(s, n, p) if c else _binom_pmf(s, n, p))


@_reg("BINOM.INV", "CRITBINOM", mn=3)
def binom_inv(n, p, alpha):
    a = _args(n, p, alpha)
    if is_error(a):
        return a
    n, p, alpha = _m.trunc(a[0]), a[1], a[2]
    if n < 0 or p < 0 or p > 1 or alpha <= 0 or alpha >= 1:
        return NUM
    lo, hi = 0, n                       # smallest k with cdf(k) >= alpha
    while lo < hi:
        mid = (lo + hi) // 2
        if _binom_cdf(mid, n, p) >= alpha:
            hi = mid
        else:
            lo = mid + 1
    return float(lo)


@_reg("NEGBINOM.DIST", mn=4)
def negbinom_dist(f, s, p, cum):
    a = _args(f, s, p)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    return _negbinom(_m.trunc(a[0]), _m.trunc(a[1]), a[2], c)


@_reg("NEGBINOMDIST", mn=3)
def negbinomdist(f, s, p):
    a = _args(f, s, p)
    if is_error(a):
        return a
    return _negbinom(_m.trunc(a[0]), _m.trunc(a[1]), a[2], False)


def _negbinom(f, s, p, cum):
    if f < 0 or s < 1 or p <= 0 or p >= 1:
        return NUM
    if cum:
        return _res(beta_i(s, f + 1, p))
    return _res(_m.exp(_m.lgamma(f + s) - _m.lgamma(f + 1) - _m.lgamma(s)
                       + s * _m.log(p) + f * _m.log1p(-p)))


def _lcomb(n, k):
    return _m.lgamma(n + 1) - _m.lgamma(k + 1) - _m.lgamma(n - k + 1)


def _hyp_pmf(k, n, K, N):
    return _m.exp(_lcomb(K, k) + _lcomb(N - K, n - k) - _lcomb(N, n))


@_reg("HYPGEOM.DIST", mn=5)
def hypgeom_dist(s, n, K, N, cum):
    a = _args(s, n, K, N)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    return _hypgeom(*[_m.trunc(v) for v in a], c)


@_reg("HYPGEOMDIST", mn=4)
def hypgeomdist(s, n, K, N):
    a = _args(s, n, K, N)
    if is_error(a):
        return a
    return _hypgeom(*[_m.trunc(v) for v in a], False)


def _hypgeom(s, n, K, N, cum):
    if (s < 0 or s > n or s > K or n > N or K > N or n <= 0 or K <= 0 or N <= 0
            or s < n - N + K):
        return NUM
    if not cum:
        return _res(_hyp_pmf(s, n, K, N))
    lo = max(0, n - N + K)
    return _res(min(1.0, _m.fsum(_hyp_pmf(k, n, K, N) for k in range(lo, s + 1))))


@_reg("POISSON.DIST", "POISSON", mn=3)
def poisson_dist(x, mean, cum):
    a = _args(x, mean)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    k, lam = _m.trunc(a[0]), a[1]
    if k < 0 or lam < 0:
        return NUM
    if lam == 0:
        return 1.0 if (c or k == 0) else 0.0
    if c:
        return _res(gamma_q(k + 1, lam))
    return _res(_m.exp(k * _m.log(lam) - lam - _m.lgamma(k + 1)))


# ---- Student t ---------------------------------------------------------------

def _t_cdf(t, v):
    tail = 0.5 * beta_i(v / 2, 0.5, v / (v + t * t))
    return 1 - tail if t > 0 else tail


def _t_pdf(t, v):
    return _m.exp(_m.lgamma((v + 1) / 2) - _m.lgamma(v / 2)
                  - 0.5 * _m.log(v * _m.pi)
                  - (v + 1) / 2 * _m.log1p(t * t / v))


def _t_inv(p, v):
    """t with cdf p: bisection on the upper tail, then symmetry."""
    if p == 0.5:
        return 0.0
    q = min(p, 1 - p)                   # lower tail probability, < 0.5
    x = _bisect(lambda t: 0.5 * beta_i(v / 2, 0.5, v / (v + t * t)), q, 0.0, 1.0,
                increasing=False)
    return x if p > 0.5 else -x


def _df(v):
    v = _m.trunc(v)
    return v if v >= 1 else NUM


@_reg("T.DIST", mn=3)
def t_dist(x, df, cum):
    a = _args(x, df)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    v = _df(a[1])
    if is_error(v):
        return v
    return _res(_t_cdf(a[0], v) if c else _t_pdf(a[0], v))


@_reg("T.DIST.2T", mn=2)
def t_dist_2t(x, df):
    a = _args(x, df)
    if is_error(a):
        return a
    v = _df(a[1])
    if is_error(v) or a[0] < 0:
        return NUM
    return _res(beta_i(v / 2, 0.5, v / (v + a[0] ** 2)))


@_reg("T.DIST.RT", mn=2)
def t_dist_rt(x, df):
    a = _args(x, df)
    if is_error(a):
        return a
    v = _df(a[1])
    if is_error(v):
        return v
    return _res(1 - _t_cdf(a[0], v) if a[0] < 0 else 0.5 * beta_i(v / 2, 0.5, v / (v + a[0] ** 2)))


@_reg("TDIST", mn=3)
def tdist(x, df, tails):
    a = _args(x, df, tails)
    if is_error(a):
        return a
    v, tails = _df(a[1]), _m.trunc(a[2])
    if is_error(v) or a[0] < 0 or tails not in (1, 2):
        return NUM
    return _res(tails * 0.5 * beta_i(v / 2, 0.5, v / (v + a[0] ** 2)))


@_reg("T.INV", mn=2)
def t_inv(p, df):
    a = _args(p, df)
    if is_error(a):
        return a
    v = _df(a[1])
    if is_error(v) or not 0 < a[0] < 1:
        return NUM
    return _res(_t_inv(a[0], v))


@_reg("T.INV.2T", "TINV", mn=2)
def t_inv_2t(p, df):
    a = _args(p, df)
    if is_error(a):
        return a
    v = _df(a[1])
    if is_error(v) or not 0 < a[0] <= 1:
        return NUM
    return _res(_t_inv(1 - a[0] / 2, v))


@_reg("CONFIDENCE.T", mn=3)
def confidence_t(alpha, sd, n):
    a = _args(alpha, sd, n)
    if is_error(a):
        return a
    alpha, sd, n = a[0], a[1], _m.trunc(a[2])
    if alpha <= 0 or alpha >= 1 or sd <= 0 or n < 1:
        return NUM
    if n == 1:
        return DIV0
    return _res(_t_inv(1 - alpha / 2, n - 1) * sd / _m.sqrt(n))


# ---- chi-square, F -------------------------------------------------------------

def _chi_df(v):
    v = _m.trunc(v)
    return v if 1 <= v <= 1e10 else NUM


@_reg("CHISQ.DIST", mn=3)
def chisq_dist(x, df, cum):
    a = _args(x, df)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, v = a[0], _chi_df(a[1])
    if is_error(v) or x < 0:
        return NUM
    if c:
        return _res(gamma_p(v / 2, x / 2))
    if x == 0:
        return _res(0.5 if v == 2 else (0.0 if v > 2 else NUM))
    return _res(_m.exp((v / 2 - 1) * _m.log(x) - x / 2 - (v / 2) * _m.log(2) - _m.lgamma(v / 2)))


@_reg("CHISQ.DIST.RT", "CHIDIST", mn=2)
def chisq_dist_rt(x, df):
    a = _args(x, df)
    if is_error(a):
        return a
    x, v = a[0], _chi_df(a[1])
    if is_error(v) or x < 0:
        return NUM
    return _res(gamma_q(v / 2, x / 2))


@_reg("CHISQ.INV", mn=2)
def chisq_inv(p, df):
    a = _args(p, df)
    if is_error(a):
        return a
    p, v = a[0], _chi_df(a[1])
    if is_error(v) or p < 0 or p >= 1:
        return NUM
    if p == 0:
        return 0.0
    return _res(_bisect(lambda x: gamma_p(v / 2, x / 2), p, 0.0, max(1.0, v)))


@_reg("CHISQ.INV.RT", "CHIINV", mn=2)
def chisq_inv_rt(p, df):
    a = _args(p, df)
    if is_error(a):
        return a
    p, v = a[0], _chi_df(a[1])
    if is_error(v) or p <= 0 or p > 1:
        return NUM
    if p == 1:
        return 0.0
    return _res(_bisect(lambda x: gamma_q(v / 2, x / 2), p, 0.0, max(1.0, v),
                        increasing=False))


def _f_df(d):
    d = _m.trunc(d)
    return d if 1 <= d < 1e10 else NUM


def _f_cdf(x, d1, d2):
    return beta_i(d1 / 2, d2 / 2, d1 * x / (d1 * x + d2))


def _f_sf(x, d1, d2):
    return beta_i(d2 / 2, d1 / 2, d2 / (d2 + d1 * x))


@_reg("F.DIST", mn=4)
def f_dist(x, d1, d2, cum):
    a = _args(x, d1, d2)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, d1, d2 = a[0], _f_df(a[1]), _f_df(a[2])
    if is_error(d1) or is_error(d2) or x < 0:
        return NUM
    if c:
        return _res(_f_cdf(x, d1, d2))
    if x == 0:
        return _res(1.0 if d1 == 2 else (0.0 if d1 > 2 else NUM))
    lp = (0.5 * (d1 * _m.log(d1 * x) + d2 * _m.log(d2) - (d1 + d2) * _m.log(d1 * x + d2))
          - _m.log(x) - (_m.lgamma(d1 / 2) + _m.lgamma(d2 / 2) - _m.lgamma((d1 + d2) / 2)))
    return _res(_m.exp(lp))


@_reg("F.DIST.RT", "FDIST", mn=3)
def f_dist_rt(x, d1, d2):
    a = _args(x, d1, d2)
    if is_error(a):
        return a
    x, d1, d2 = a[0], _f_df(a[1]), _f_df(a[2])
    if is_error(d1) or is_error(d2) or x < 0:
        return NUM
    return _res(_f_sf(x, d1, d2))


@_reg("F.INV", mn=3)
def f_inv(p, d1, d2):
    a = _args(p, d1, d2)
    if is_error(a):
        return a
    p, d1, d2 = a[0], _f_df(a[1]), _f_df(a[2])
    if is_error(d1) or is_error(d2) or p < 0 or p >= 1:
        return NUM
    if p == 0:
        return 0.0
    return _res(_bisect(lambda x: _f_cdf(x, d1, d2), p, 0.0, 1.0))


@_reg("F.INV.RT", "FINV", mn=3)
def f_inv_rt(p, d1, d2):
    a = _args(p, d1, d2)
    if is_error(a):
        return a
    p, d1, d2 = a[0], _f_df(a[1]), _f_df(a[2])
    if is_error(d1) or is_error(d2) or p <= 0 or p > 1:
        return NUM
    if p == 1:
        return 0.0
    return _res(_bisect(lambda x: _f_sf(x, d1, d2), p, 0.0, 1.0, increasing=False))


# ---- gamma, beta ----------------------------------------------------------------

@_reg("GAMMA", mn=1)
def gamma(x):
    a = _args(x)
    if is_error(a):
        return a
    x = a[0]
    if x <= 0 and x == _m.floor(x):
        return NUM
    try:
        return _res(_m.gamma(x))
    except (OverflowError, ValueError):
        return NUM


@_reg("GAMMALN", "GAMMALN.PRECISE", mn=1)
def gammaln(x):
    a = _args(x)
    if is_error(a):
        return a
    return NUM if a[0] <= 0 else _res(_m.lgamma(a[0]))


@_reg("GAMMA.DIST", "GAMMADIST", mn=4)
def gamma_dist(x, al, be, cum):
    a = _args(x, al, be)
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    x, al, be = a
    if x < 0 or al <= 0 or be <= 0:
        return NUM
    if c:
        return _res(gamma_p(al, x / be))
    if x == 0:
        return _res(1 / be if al == 1 else (0.0 if al > 1 else NUM))
    return _res(_m.exp((al - 1) * _m.log(x) - x / be - _m.lgamma(al) - al * _m.log(be)))


@_reg("GAMMA.INV", "GAMMAINV", mn=3)
def gamma_inv(p, al, be):
    a = _args(p, al, be)
    if is_error(a):
        return a
    p, al, be = a
    if p < 0 or p >= 1 or al <= 0 or be <= 0:
        return NUM
    if p == 0:
        return 0.0
    return _res(be * _bisect(lambda x: gamma_p(al, x), p, 0.0, max(1.0, al)))


def _beta_bounds(lo, hi):
    lo = 0.0 if lo is None else lo
    hi = 1.0 if hi is None else hi
    return lo, hi


@_reg("BETA.DIST", mn=4, mx=6)
def beta_dist(x, al, be, cum, A=None, B=None):
    a = _args(x, al, be, *(v for v in (A, B) if v is not None))
    if is_error(a):
        return a
    c = _flag(cum)
    if is_error(c):
        return c
    return _beta_dist(a, c, A is not None, B is not None)


@_reg("BETADIST", mn=3, mx=5)
def betadist(x, al, be, A=None, B=None):
    a = _args(x, al, be, *(v for v in (A, B) if v is not None))
    if is_error(a):
        return a
    return _beta_dist(a, True, A is not None, B is not None)


def _beta_dist(a, cum, hasA, hasB):
    x, al, be = a[:3]
    rest = a[3:]
    lo = rest[0] if hasA else 0.0
    hi = rest[1] if hasB else 1.0
    if al <= 0 or be <= 0 or x < lo or x > hi or lo >= hi:
        return NUM
    t = (x - lo) / (hi - lo)
    if cum:
        return _res(beta_i(al, be, t))
    if t == 0 or t == 1:
        return NUM if (t == 0 and al < 1) or (t == 1 and be < 1) else _res(0.0)
    lp = ((al - 1) * _m.log(t) + (be - 1) * _m.log1p(-t)
          - (_m.lgamma(al) + _m.lgamma(be) - _m.lgamma(al + be)))
    return _res(_m.exp(lp) / (hi - lo))


@_reg("BETA.INV", "BETAINV", mn=3, mx=5)
def beta_inv(p, al, be, A=None, B=None):
    a = _args(p, al, be, *(v for v in (A, B) if v is not None))
    if is_error(a):
        return a
    p, al, be = a[:3]
    lo = a[3] if A is not None else 0.0
    hi = a[4] if B is not None else 1.0
    if p <= 0 or p >= 1 or al <= 0 or be <= 0 or lo >= hi:
        return NUM
    t = _bisect(lambda u: beta_i(al, be, u), p, 0.0, 1.0)
    return _res(lo + t * (hi - lo))


# ---- Fisher ------------------------------------------------------------------------

@_reg("FISHER", mn=1)
def fisher(x):
    a = _args(x)
    if is_error(a):
        return a
    return NUM if abs(a[0]) >= 1 else _res(_m.atanh(a[0]))


@_reg("FISHERINV", mn=1)
def fisherinv(y):
    a = _args(y)
    return a if is_error(a) else _res(_m.tanh(a[0]))


# ---- order statistics and shape ------------------------------------------------------

def _pct_exc(ns, p):
    n = len(ns)
    if not ns or p <= 0 or p >= 1:
        return NUM
    pos = p * (n + 1)
    if pos < 1 or pos > n:
        return NUM
    s = sorted(ns)
    lo = int(_m.floor(pos))
    if lo >= n:
        return s[-1]
    return s[lo - 1] + (s[lo] - s[lo - 1]) * (pos - lo)


@register("PERCENTILE.EXC", family=F, min_args=2, max_args=2, refs=True)
def percentile_exc(rng, p):
    p = num(p)
    if is_error(p):
        return p
    ns = numbers([rng])
    return ns if is_error(ns) else _res(_pct_exc(ns, p))


@register("QUARTILE.EXC", family=F, min_args=2, max_args=2, refs=True)
def quartile_exc(rng, q):
    q = num(q)
    if is_error(q):
        return q
    q = _m.trunc(q)
    if q <= 0 or q >= 4:
        return NUM
    ns = numbers([rng])
    return ns if is_error(ns) else _res(_pct_exc(ns, q / 4))


@register("RANK.AVG", family=F, min_args=2, max_args=3, refs=True)
def rank_avg(x, rng, order=0.0):
    x, order = num(x), num(order)
    if is_error(x):
        return x
    if is_error(order):
        return order
    ns = numbers([rng])
    if is_error(ns):
        return ns
    ties = sum(1 for n in ns if n == x)
    if not ties:
        return NA
    before = sum(1 for n in ns if (n > x if order == 0 else n < x))
    return before + (ties + 1) / 2


def _moments(ns):
    n = len(ns)
    m = _m.fsum(ns) / n
    m2 = _m.fsum((v - m) ** 2 for v in ns)
    return n, m, m2


@register("SKEW", family=F, min_args=1, refs=True)
def skew(*args):
    ns = numbers(args)
    if is_error(ns):
        return ns
    if len(ns) < 3:
        return DIV0
    n, m, m2 = _moments(ns)
    s = _m.sqrt(m2 / (n - 1))
    if s == 0:
        return DIV0
    return _res(n / ((n - 1) * (n - 2)) * _m.fsum(((v - m) / s) ** 3 for v in ns))


@register("SKEW.P", family=F, min_args=1, refs=True)
def skew_p(*args):
    ns = numbers(args)
    if is_error(ns):
        return ns
    if not ns:
        return DIV0
    n, m, m2 = _moments(ns)
    s = _m.sqrt(m2 / n)
    if s == 0:
        return DIV0
    return _res(_m.fsum(((v - m) / s) ** 3 for v in ns) / n)


@register("KURT", family=F, min_args=1, refs=True)
def kurt(*args):
    ns = numbers(args)
    if is_error(ns):
        return ns
    if len(ns) < 4:
        return DIV0
    n, m, m2 = _moments(ns)
    s = _m.sqrt(m2 / (n - 1))
    if s == 0:
        return DIV0
    k = _m.fsum(((v - m) / s) ** 4 for v in ns)
    return _res(n * (n + 1) / ((n - 1) * (n - 2) * (n - 3)) * k
                - 3 * (n - 1) ** 2 / ((n - 2) * (n - 3)))
