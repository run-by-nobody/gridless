"""The numerical core of gridless/functions/distributions.py, checked against
itself: every inverse undoes its cumulative function, the two tails add to 1.
(The values themselves are checked by corpus/distributions.jsonl.)"""
import math
import unittest
from gridless.functions import distributions as D


class CoreTest(unittest.TestCase):
    def test_normal_inverse_round_trip(self):
        for p in (1e-300, 1e-12, 0.001, 0.02425, 0.3, 0.5, 0.97575, 0.999, 1 - 1e-12):
            x = D.phi_inv(p)
            got = D.phi_cdf(x) if p < 0.5 else 1 - 0.5 * math.erfc(x / math.sqrt(2))
            self.assertAlmostEqual(got / p, 1.0, delta=1e-12)

    def test_gamma_tails_add_to_one(self):
        for a in (0.3, 1, 2.5, 40, 400):
            for x in (0.01, 0.5, a, a + 1, 3 * a + 5):
                self.assertAlmostEqual(D.gamma_p(a, x) + D.gamma_q(a, x), 1.0, delta=1e-13)

    def test_beta_symmetry(self):
        for a, b in ((0.5, 0.5), (2, 5), (8, 10), (300, 2)):
            for x in (0.001, 0.2, 0.5, 0.9):
                self.assertAlmostEqual(D.beta_i(a, b, x) + D.beta_i(b, a, 1 - x), 1.0, delta=1e-12)

    def test_t_inverse_round_trip(self):
        for v in (1, 2, 5, 30, 1000):
            for p in (1e-9, 0.01, 0.4, 0.75, 0.999):
                t = D._t_inv(p, v)
                self.assertAlmostEqual(D._t_cdf(t, v), p, delta=1e-12 + 1e-9 * p)

    def test_binomial_cdf_is_the_sum_of_the_pmf(self):
        for n, p in ((10, 0.5), (37, 0.13), (200, 0.9)):
            s = 0.0
            for k in range(n + 1):
                s += D._binom_pmf(k, n, p)
                self.assertAlmostEqual(D._binom_cdf(k, n, p), min(s, 1.0), delta=1e-11)


if __name__ == "__main__":
    unittest.main()
