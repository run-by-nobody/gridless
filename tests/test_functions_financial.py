"""Financial family. Every expected value is justified in a comment: by hand,
by the closed formula, or by an identity that must hold (the parts of a payment
add up to the payment; the principal parts add up to the loan)."""
import unittest
from fnhelp import call, R, col
from gridless.values import VALUE, NA, DIV0, NUM


class Annuity(unittest.TestCase):
    def test_pmt_sign_and_closed_formula(self):
        # one period: borrow 100 at 10%, pay back 110. Received +, paid -.
        self.assertAlmostEqual(call("PMT", 0.1, 1, 100), -110.0)
        self.assertAlmostEqual(call("PMT", 0.1, 1, -100), 110.0)
        # two periods at 10%: pmt = pv*r / (1 - 1.1^-2) = 10/(1-1/1.21) = 121/2.1
        self.assertAlmostEqual(call("PMT", 0.1, 2, 100), -121 / 2.1)
        # rate 0: pmt*nper + pv + fv = 0
        self.assertEqual(call("PMT", 0, 10, 1000), -100.0)
        self.assertEqual(call("PMT", 0, 4, 1000, 200), -300.0)
        # saving toward fv: 2 payments at the end, 10%: pmt*(1.1 + 1) = 210
        self.assertAlmostEqual(call("PMT", 0.1, 2, 0, -210), 100.0)

    def test_pmt_type(self):
        # paid at the start, each payment is worth (1+rate) more: pmt_begin = pmt_end / 1.1
        end = call("PMT", 0.1, 2, 100)
        self.assertAlmostEqual(call("PMT", 0.1, 2, 100, 0, 1), end / 1.1)
        self.assertAlmostEqual(call("PMT", 0.1, 2, 100, 0, 0), end)
        self.assertAlmostEqual(call("PMT", 0.1, 2, 100, None, None), end)     # left empty
        self.assertAlmostEqual(call("PMT", 0.1, 2, 100, 0, True), end / 1.1)
        # one payment at the start of the only period: it repays the loan at once
        self.assertAlmostEqual(call("PMT", 0.1, 1, 100, 0, 1), -100.0)

    def test_pmt_errors(self):
        self.assertIs(call("PMT", 0.1, 0, 1000), NUM)        # no period
        self.assertIs(call("PMT", 0, 0, 1000), NUM)
        self.assertIs(call("PMT", "x", 2, 100), VALUE)
        self.assertIs(call("PMT", 0.1, NA, 100), NA)
        self.assertIs(call("PMT", 0.1, 2), VALUE)            # too few arguments
        self.assertEqual(call("PMT", "0.1", "1", "100"), call("PMT", 0.1, 1, 100))

    def test_pv(self):
        self.assertAlmostEqual(call("PV", 0.1, 1, 0, -110), 100.0)           # 110 / 1.1
        self.assertAlmostEqual(call("PV", 0.1, 2, -100), 100 / 1.1 + 100 / 1.21)
        self.assertAlmostEqual(call("PV", 0.1, 2, -100, 0, 1), 100 + 100 / 1.1)   # at the start
        self.assertEqual(call("PV", 0, 10, -100), 1000.0)
        self.assertEqual(call("PV", 0, 10, -100, -50), 1050.0)
        self.assertIs(call("PV", -1, 2, -100), DIV0)         # (1+rate)^nper = 0

    def test_fv(self):
        self.assertAlmostEqual(call("FV", 0.1, 1, 0, -100), 110.0)
        self.assertAlmostEqual(call("FV", 0.1, 2, -100), 100 * 1.1 + 100)    # end of period
        self.assertAlmostEqual(call("FV", 0.1, 2, -100, 0, 1), 100 * 1.21 + 100 * 1.1)
        self.assertEqual(call("FV", 0, 10, -100), 1000.0)
        self.assertAlmostEqual(call("FV", 0.1, 2, 0, -100), 121.0)

    def test_round_trip(self):
        # the four functions solve the same equation
        p = call("PMT", 0.07 / 12, 60, 20000, -3000, 1)
        self.assertAlmostEqual(call("PV", 0.07 / 12, 60, p, -3000, 1), 20000.0, places=6)
        self.assertAlmostEqual(call("FV", 0.07 / 12, 60, p, 20000, 1), -3000.0, places=6)
        self.assertAlmostEqual(call("NPER", 0.07 / 12, p, 20000, -3000, 1), 60.0, places=8)
        self.assertAlmostEqual(call("RATE", 60, p, 20000, -3000, 1), 0.07 / 12, places=9)

    def test_nper(self):
        self.assertEqual(call("NPER", 0, -100, 1000), 10.0)
        self.assertAlmostEqual(call("NPER", 0.1, 0, -100, 121), 2.0)         # 100 * 1.1^n = 121
        self.assertAlmostEqual(call("NPER", 0.1, -110, 100), 1.0)
        self.assertIs(call("NPER", 0, 0, 1000), DIV0)
        # the payment only covers the interest (10 a period on 100): never repaid
        self.assertIs(call("NPER", 0.1, -10, 100), NUM)
        self.assertIs(call("NPER", 0.1, -5, 100), NUM)
        self.assertIs(call("NPER", -1, -5, 100), NUM)


class Rate(unittest.TestCase):
    def test_rate(self):
        self.assertAlmostEqual(call("RATE", 1, 0, -100, 110), 0.1, places=9)
        self.assertAlmostEqual(call("RATE", 2, 0, -100, 121), 0.1, places=9)
        self.assertAlmostEqual(call("RATE", 1, -110, 100), 0.1, places=9)
        # the root is 0: 10 payments of 100 repay 1000
        self.assertAlmostEqual(call("RATE", 10, -100, 1000), 0.0, places=9)
        # the root really solves the equation: PMT at that rate gives the payment back
        r = call("RATE", 48, -200, 8000)
        self.assertAlmostEqual(call("PMT", r, 48, 8000), -200.0, places=6)
        self.assertAlmostEqual(r, 0.0077014725, places=9)
        # a negative rate: 100 becomes 81 in two periods
        self.assertAlmostEqual(call("RATE", 2, 0, -100, 81), -0.1, places=9)

    def test_rate_guess(self):
        self.assertAlmostEqual(call("RATE", 2, 0, -100, 121, 0, 0.5), 0.1, places=9)
        self.assertAlmostEqual(call("RATE", 2, 0, -100, 121, 0, None), 0.1, places=9)

    def test_rate_fails_to_num(self):
        # all the money goes the same way: no rate balances it
        self.assertIs(call("RATE", 10, 100, 1000), NUM)
        self.assertIs(call("RATE", 0, -100, 1000), NUM)
        self.assertIs(call("RATE", 10, -100, 1000, 0, 0, -1), NUM)   # a guess of -100%
        self.assertIs(call("RATE", "x", -100, 1000), VALUE)


class InterestAndPrincipal(unittest.TestCase):
    def test_first_period(self):
        # interest of period 1 = balance * rate; nothing accrued yet when paid at the start
        self.assertAlmostEqual(call("IPMT", 0.1, 1, 2, 100), -10.0)
        self.assertEqual(call("IPMT", 0.1, 1, 2, 100, 0, 1), 0.0)

    def test_two_period_loan_by_hand(self):
        # 100 at 10% over 2 periods: pmt = 121/2.1 = 57.619...
        p = 121 / 2.1
        self.assertAlmostEqual(call("PPMT", 0.1, 1, 2, 100), -(p - 10))
        # balance after 1: 110 - p; its interest:
        self.assertAlmostEqual(call("IPMT", 0.1, 2, 2, 100), -(110 - p) * 0.1)
        self.assertAlmostEqual(call("PPMT", 0.1, 2, 2, 100), -(110 - p))

    def test_parts_add_up(self):
        for t in (0, 1):
            pmt = call("PMT", 0.01, 12, 5000, 0, t)
            total = 0.0
            for per in range(1, 13):
                i = call("IPMT", 0.01, per, 12, 5000, 0, t)
                p = call("PPMT", 0.01, per, 12, 5000, 0, t)
                self.assertAlmostEqual(i + p, pmt, places=9)
                total += p
            self.assertAlmostEqual(total, -5000.0, places=7)   # the principal is the loan

    def test_type_1_second_period(self):
        # 100 at 10%, 2 payments at the start: p = 121/2.1/1.1 = 52.38...
        # after the first payment the balance is 100 - p; its interest is paid in period 2
        p = 121 / 2.1 / 1.1
        self.assertAlmostEqual(call("IPMT", 0.1, 2, 2, 100, 0, 1), -(100 - p) * 0.1)

    def test_errors(self):
        self.assertIs(call("IPMT", 0.1, 0, 2, 100), NUM)
        self.assertIs(call("IPMT", 0.1, 3, 2, 100), NUM)
        self.assertIs(call("PPMT", 0.1, 0, 2, 100), NUM)
        self.assertIs(call("PPMT", 0.1, 3, 2, 100), NUM)
        self.assertIs(call("IPMT", 0.1, 1, 2, "x"), VALUE)

    def test_cumulative(self):
        p = 121 / 2.1
        self.assertAlmostEqual(call("CUMIPMT", 0.1, 2, 100, 1, 1, 0), -10.0)
        self.assertAlmostEqual(call("CUMIPMT", 0.1, 2, 100, 1, 2, 0), -(2 * p - 100))   # all paid minus the loan
        self.assertAlmostEqual(call("CUMPRINC", 0.1, 2, 100, 1, 2, 0), -100.0)
        self.assertAlmostEqual(call("CUMPRINC", 0.1, 2, 100, 2, 2, 0), -(110 - p))
        # first month of a 125000 loan at 9% a year: 125000 * 0.0075
        self.assertAlmostEqual(call("CUMIPMT", 0.09 / 12, 360, 125000, 1, 1, 0), -937.5)
        self.assertEqual(call("CUMIPMT", 0.1, 2, 100, 1, 1, 1), 0.0)
        self.assertAlmostEqual(call("CUMPRINC", 0.01, 12, 5000, 1, 12, 1), -5000.0, places=7)

    def test_cumulative_errors(self):
        for name in ("CUMIPMT", "CUMPRINC"):
            self.assertIs(call(name, 0, 2, 100, 1, 2, 0), NUM)       # rate <= 0
            self.assertIs(call(name, 0.1, 0, 100, 1, 2, 0), NUM)     # nper <= 0
            self.assertIs(call(name, 0.1, 2, -100, 1, 2, 0), NUM)    # pv <= 0
            self.assertIs(call(name, 0.1, 2, 100, 0, 2, 0), NUM)     # start < 1
            self.assertIs(call(name, 0.1, 2, 100, 2, 1, 0), NUM)     # start > end
            self.assertIs(call(name, 0.1, 2, 100, 1, 3, 0), NUM)     # end after the last period
            self.assertIs(call(name, 0.1, 2, 100, 1, 2, 2), NUM)     # type is 0 or 1
            self.assertIs(call(name, 0.1, 2, 100, 1, 2), VALUE)      # type is required


class CashFlows(unittest.TestCase):
    def test_npv(self):
        self.assertAlmostEqual(call("NPV", 0.1, 110), 100.0)
        self.assertAlmostEqual(call("NPV", 0.1, 110, 121), 200.0)
        self.assertAlmostEqual(call("NPV", 0.1, col(110, 121)), 200.0)
        self.assertAlmostEqual(call("NPV", 0, 1, 2, 3), 6.0)
        # in a range: text, booleans and blanks do not take a period
        self.assertAlmostEqual(call("NPV", 0.1, col(110, "x", None, True, 121)), 200.0)
        self.assertAlmostEqual(call("NPV", 0.1, "110"), 100.0)       # typed text is converted
        self.assertIs(call("NPV", 0.1, col(110, NA)), NA)
        self.assertIs(call("NPV", -1, 110), DIV0)
        self.assertAlmostEqual(call("NPV", R([0.1]), 110), 100.0)    # the rate as a reference

    def test_irr(self):
        self.assertAlmostEqual(call("IRR", col(-100, 110)), 0.1, places=9)
        self.assertAlmostEqual(call("IRR", col(-100, 0, 121)), 0.1, places=9)
        self.assertAlmostEqual(call("IRR", col(-100, 100)), 0.0, places=9)
        self.assertAlmostEqual(call("IRR", col(-100, 50)), -0.5, places=9)
        # -100 + 230/(1+r) - 132/(1+r)^2 = 0 has two roots, 10% and 20%: the guess picks
        self.assertAlmostEqual(call("IRR", col(-100, 230, -132), 0.05), 0.1, places=7)
        self.assertAlmostEqual(call("IRR", col(-100, 230, -132), 0.3), 0.2, places=7)
        # text and blanks in the range are ignored
        self.assertAlmostEqual(call("IRR", col(-100, "x", None, 110)), 0.1, places=9)

    def test_irr_is_the_root_of_npv(self):
        flows = (-70000, 12000, 15000, 18000, 21000, 26000)
        r = call("IRR", col(*flows))
        self.assertAlmostEqual(call("NPV", r, *flows[1:]) + flows[0], 0.0, places=4)

    def test_irr_errors(self):
        self.assertIs(call("IRR", col(100, 110)), NUM)       # no negative value
        self.assertIs(call("IRR", col(-100, -110)), NUM)     # no positive value
        self.assertIs(call("IRR", col("a", "b")), NUM)
        self.assertIs(call("IRR", col(-100, NA)), NA)
        self.assertIs(call("IRR", col(-100, 110), -1), NUM)  # a guess of -100%

    def test_xnpv(self):
        # 365 days apart is exactly one period
        self.assertAlmostEqual(call("XNPV", 0.1, col(-100, 110), col(45292, 45292 + 365)), 0.0)
        self.assertAlmostEqual(call("XNPV", 0.1, col(0, 121), col(45292, 45292 + 730)), 100.0)
        self.assertAlmostEqual(call("XNPV", 0.21, col(0, 110), col(45292, 45292 + 182.5)), 110 / 1.1 ** (182 / 182.5),
                               places=9)                     # dates are truncated to whole days: 182
        self.assertAlmostEqual(call("XNPV", 0, col(1, 2, 3), col(1, 50, 900)), 6.0)
        # order of the dates is free, as long as none is before the first
        self.assertAlmostEqual(call("XNPV", 0.1, col(0, 121, 110), col(10, 740, 375)), 200.0)

    def test_xnpv_errors(self):
        self.assertIs(call("XNPV", 0.1, col(-100, 110), col(45292)), NUM)             # counts differ
        self.assertIs(call("XNPV", 0.1, col(-100, 110), col(45292, 45000)), NUM)      # before the first date
        self.assertIs(call("XNPV", 0.1, col(-100, "x"), col(45292, 45300)), VALUE)
        self.assertIs(call("XNPV", 0.1, col(-100, 110), col(45292, "x")), VALUE)
        self.assertIs(call("XNPV", 0.1, col(-100, NA), col(45292, 45300)), NA)
        self.assertIs(call("XNPV", -1, col(-100, 110), col(45292, 45300)), NUM)

    def test_xirr(self):
        self.assertAlmostEqual(call("XIRR", col(-100, 110), col(45292, 45292 + 365)), 0.1, places=9)
        self.assertAlmostEqual(call("XIRR", col(-100, 121), col(45292, 45292 + 730)), 0.1, places=9)
        # 73 days is a fifth of a year: (1+r)^(1/5) = 1.1 -> r = 1.1^5 - 1
        self.assertAlmostEqual(call("XIRR", col(-100, 110), col(45292, 45292 + 73)), 1.1 ** 5 - 1, places=8)
        self.assertAlmostEqual(call("XIRR", col(-100, 110), col(45292, 45292 + 365), 0.5), 0.1, places=9)
        # the root is the root of XNPV
        v, d = col(-10000, 2750, 4250, 3250, 2750), col(39448, 39508, 39751, 39859, 39904)
        r = call("XIRR", v, d)
        self.assertAlmostEqual(call("XNPV", r, v, d), 0.0, places=5)

    def test_xirr_errors(self):
        self.assertIs(call("XIRR", col(100, 110), col(45292, 45657)), NUM)            # one sign only
        self.assertIs(call("XIRR", col(-100, 110), col(45292)), NUM)
        self.assertIs(call("XIRR", col(-100, 110), col(45292, 45000)), NUM)
        self.assertIs(call("XIRR", col(-100, "x"), col(45292, 45657)), VALUE)


class Depreciation(unittest.TestCase):
    def test_sln(self):
        self.assertEqual(call("SLN", 30000, 7500, 10), 2250.0)
        self.assertIs(call("SLN", 1000, 100, 0), DIV0)
        self.assertIs(call("SLN", "x", 100, 5), VALUE)

    def test_syd(self):
        # life 3: weights 3/6, 2/6, 1/6 of 600
        self.assertAlmostEqual(call("SYD", 700, 100, 3, 1), 300.0)
        self.assertAlmostEqual(call("SYD", 700, 100, 3, 2), 200.0)
        self.assertAlmostEqual(call("SYD", 700, 100, 3, 3), 100.0)
        self.assertIs(call("SYD", 700, 100, 3, 4), NUM)
        self.assertIs(call("SYD", 700, 100, 3, 0), NUM)
        self.assertIs(call("SYD", 700, -1, 3, 1), NUM)

    def test_db(self):
        # 1000 -> 125 in 3 years: rate = 1 - (1/8)^(1/3) = 0.5 exactly
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 1), 500.0)
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 2), 250.0)
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 3), 125.0)
        # 6 months in the first year: 1000*0.5*6/12, then (1000-250)*0.5, then 187.5,
        # and a fourth, partial period: (1000-812.5)*0.5*6/12
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 1, 6), 250.0)
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 2, 6), 375.0)
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 3, 6), 187.5)
        self.assertAlmostEqual(call("DB", 1000, 125, 3, 4, 6), 46.875)

    def test_db_rate_is_rounded_to_three_decimals(self):
        # 1 - 0.1^(1/6) = 0.31870... -> 0.319 (the documented example: 1,000,000 * 0.319 * 7/12)
        self.assertAlmostEqual(call("DB", 1000000, 100000, 6, 1, 7), 1000000 * 0.319 * 7 / 12)
        self.assertAlmostEqual(call("DB", 1000000, 100000, 6, 2, 7),
                               (1000000 - 1000000 * 0.319 * 7 / 12) * 0.319)

    def test_db_errors(self):
        self.assertIs(call("DB", 1000, 125, 3, 4), NUM)          # after the life, 12 months
        self.assertIs(call("DB", 1000, 125, 3, 5, 6), NUM)
        self.assertIs(call("DB", 1000, 125, 3, 0), NUM)
        self.assertIs(call("DB", 1000, 125, 0, 1), NUM)
        self.assertIs(call("DB", 1000, -1, 3, 1), NUM)
        self.assertIs(call("DB", 1000, 125, 3, 1, 13), NUM)
        self.assertIs(call("DB", 1000, 125, 3, 1, 0), NUM)
        self.assertEqual(call("DB", 0, 0, 3, 1), 0.0)

    def test_ddb(self):
        self.assertAlmostEqual(call("DDB", 2400, 300, 10, 1), 480.0)        # 2400 * 2/10
        self.assertAlmostEqual(call("DDB", 2400, 300, 10, 2), 384.0)        # 1920 * 0.2
        self.assertAlmostEqual(call("DDB", 2400, 300, 10, 2, 1.5), 306.0)   # 2040 * 0.15
        # never below salvage: 1000, salvage 400, life 4: 500, then only 100 is left, then 0
        self.assertAlmostEqual(call("DDB", 1000, 400, 4, 1), 500.0)
        self.assertAlmostEqual(call("DDB", 1000, 400, 4, 2), 100.0)
        self.assertEqual(call("DDB", 1000, 400, 4, 3), 0.0)
        # factor >= life: everything (down to salvage) in the first period
        self.assertAlmostEqual(call("DDB", 1000, 100, 2, 1, 3), 900.0)
        self.assertEqual(call("DDB", 1000, 100, 2, 2, 3), 0.0)

    def test_ddb_errors(self):
        self.assertIs(call("DDB", 2400, 300, 10, 11), NUM)
        self.assertIs(call("DDB", 2400, 300, 10, 0), NUM)
        self.assertIs(call("DDB", 2400, 300, 0, 1), NUM)
        self.assertIs(call("DDB", 2400, -1, 10, 1), NUM)
        self.assertIs(call("DDB", 2400, 300, 10, 1, 0), NUM)
        self.assertIs(call("DDB", -1, 300, 10, 1), NUM)


class Rates(unittest.TestCase):
    def test_effect(self):
        self.assertAlmostEqual(call("EFFECT", 0.1, 1), 0.1)
        self.assertAlmostEqual(call("EFFECT", 0.1, 2), 0.1025)             # 1.05^2 - 1
        self.assertAlmostEqual(call("EFFECT", 0.12, 12), 1.01 ** 12 - 1)
        self.assertAlmostEqual(call("EFFECT", 0.1, 2.9), 0.1025)           # npery is truncated
        self.assertIs(call("EFFECT", 0, 4), NUM)
        self.assertIs(call("EFFECT", -0.1, 4), NUM)
        self.assertIs(call("EFFECT", 0.1, 0), NUM)
        self.assertIs(call("EFFECT", 0.1, 0.9), NUM)
        self.assertIs(call("EFFECT", "x", 4), VALUE)

    def test_nominal(self):
        self.assertAlmostEqual(call("NOMINAL", 0.1025, 2), 0.1)
        self.assertAlmostEqual(call("NOMINAL", 0.21, 2), 0.2)              # 2*(1.1 - 1)
        self.assertAlmostEqual(call("NOMINAL", call("EFFECT", 0.07, 12), 12), 0.07)
        self.assertIs(call("NOMINAL", 0, 4), NUM)
        self.assertIs(call("NOMINAL", 0.1, 0), NUM)
        self.assertIs(call("NOMINAL", 0.1, "x"), VALUE)


class ThroughFormulas(unittest.TestCase):
    """The same functions called from a formula, with references."""

    def test_formulas(self):
        from gridless import Workbook
        wb = Workbook()
        for k, v in {"A1": -100, "A2": 110, "B1": 45292, "B2": 45657, "C1": 0.1}.items():
            wb.set(k, v)
        self.assertAlmostEqual(wb.evaluate("=IRR(A1:A2)"), 0.1, places=9)
        self.assertAlmostEqual(wb.evaluate("=XIRR(A1:A2,B1:B2)"), 0.1, places=9)
        self.assertAlmostEqual(wb.evaluate("=XNPV(C1,A1:A2,B1:B2)"), 0.0, places=9)
        self.assertAlmostEqual(wb.evaluate("=NPV(C1,A2)+A1"), 0.0, places=9)
        self.assertAlmostEqual(wb.evaluate("=PMT(C1,1,-A1)"), -110.0, places=9)
        self.assertAlmostEqual(wb.evaluate("=pmt(10%,1,100,,1)"), -100.0, places=9)
        self.assertEqual(wb.evaluate("=PMT(1/0,1,100)").code, "#DIV/0!")
        self.assertEqual(wb.evaluate("=IRR(A2:A2)").code, "#NUM!")


class TheRest(unittest.TestCase):
    """VDB, MIRR, ISPMT, FVSCHEDULE, RRI, PDURATION, TBILL*: identities only.
    The values themselves are graded by corpus/financial2.jsonl (Priya's)."""

    def test_vdb_whole_life_is_cost_minus_salvage(self):
        # switching to straight line at the right moment lands exactly on salvage
        for life in (5, 10, 7):
            self.assertAlmostEqual(call("VDB", 2400, 300, life, 0, life), 2100.0)

    def test_vdb_parts_add_up(self):
        # whole periods add up, with and without the switch; fractional bounds
        # add up without the switch. A fractional start past half the life,
        # with the switch, does NOT add up (VDB(...,7.5,10)): see corpus/UNSURE.md.
        for ns in (False, True):
            whole = call("VDB", 2400, 300, 10, 0, 10, 2, ns)
            parts = sum(call("VDB", 2400, 300, 10, a, b, 2, ns)
                        for a, b in ((0, 3), (3, 7), (7, 10)))
            self.assertAlmostEqual(parts, whole)
        whole = call("VDB", 2400, 300, 10, 0, 10, 2, True)
        parts = sum(call("VDB", 2400, 300, 10, a, b, 2, True)
                    for a, b in ((0, 3), (3, 7.5), (7.5, 10)))
        self.assertAlmostEqual(parts, whole)

    def test_vdb_first_period_is_ddb(self):
        self.assertAlmostEqual(call("VDB", 2400, 300, 10, 0, 1), call("DDB", 2400, 300, 10, 1))

    def test_mirr_equals_irr_at_the_irr(self):
        # financing and reinvesting at the IRR itself gives back the IRR
        flows = col(-1000, 300, 400, 500)
        irr = call("IRR", flows)
        self.assertAlmostEqual(call("MIRR", flows, irr, irr), irr, places=9)
        self.assertIs(call("MIRR", col(1, 2), 0.1, 0.1), DIV0)

    def test_fvschedule_constant_rate_is_compound_interest(self):
        self.assertAlmostEqual(call("FVSCHEDULE", 100, col(0.05, 0.05, 0.05)), 100 * 1.05 ** 3)

    def test_rri_and_pduration_invert_each_other(self):
        r = call("RRI", 8, 100, 250)
        self.assertAlmostEqual(call("PDURATION", r, 100, 250), 8.0)
        self.assertIs(call("RRI", 0, 100, 200), NUM)
        self.assertIs(call("PDURATION", 0, 100, 200), NUM)

    def test_ispmt_interest_of_even_principal(self):
        # 3 periods, 300 borrowed at 10 %: before period 1 (per 0) owes 300, then 200, then 100
        self.assertAlmostEqual(call("ISPMT", 0.1, 0, 3, 300), -30.0)
        self.assertAlmostEqual(call("ISPMT", 0.1, 1, 3, 300), -20.0)
        self.assertAlmostEqual(call("ISPMT", 0.1, 2, 3, 300), -10.0)
        self.assertIs(call("ISPMT", 0.1, 1, 0, 300), DIV0)

    def test_tbill_yield_inverts_price(self):
        for days in (30, 91, 182, 300):
            p = call("TBILLPRICE", 45292, 45292 + days, 0.05)
            self.assertAlmostEqual(call("TBILLYIELD", 45292, 45292 + days, p),
                                   (100 - p) / p * 360 / days)
            self.assertAlmostEqual(p, 100 * (1 - 0.05 * days / 360))
        self.assertIs(call("TBILLPRICE", 45292, 45292, 0.05), NUM)
        self.assertIs(call("TBILLPRICE", 45292, 45292 + 367, 0.05), NUM)
        # 1 Jan 2024 to 1 Jan 2025 is 366 days: one calendar year, still allowed
        self.assertFalse(call("TBILLPRICE", 45292, 45292 + 366, 0.05) is NUM)

    def test_tbilleq_both_branches_meet_at_half_a_year(self):
        # the quadratic beyond 182 days must start where the simple formula stops
        a = call("TBILLEQ", 45292, 45292 + 182, 0.05)
        b = call("TBILLEQ", 45292, 45292 + 183, 0.05)
        self.assertAlmostEqual(a, b, places=3)


class Bonds(unittest.TestCase):
    """Dates are serials (call DATE); every value is either the documented
    example, an identity that must hold, or a hand check."""

    def D(self, y, m, d):
        return call("DATE", y, m, d)

    def test_price_documented_example(self):
        # PRICE page: 15-Feb-2008 settle, 15-Nov-2017 maturity, 5.75% coupon,
        # 6.5% yield, 100 redemption, semiannual, basis 0 -> 94.63436.
        s, m = self.D(2008, 2, 15), self.D(2017, 11, 15)
        self.assertAlmostEqual(call("PRICE", s, m, 0.0575, 0.065, 100, 2, 0),
                               94.63436162132213, places=6)

    def test_yield_inverts_price(self):
        # YIELD of the price PRICE gave must return the 6.5% we put in.
        s, m = self.D(2008, 2, 15), self.D(2017, 11, 15)
        p = call("PRICE", s, m, 0.0575, 0.065, 100, 2, 0)
        self.assertAlmostEqual(call("YIELD", s, m, 0.0575, p, 100, 2, 0), 0.065,
                               places=7)

    def test_duration_and_mduration_documented(self):
        # DURATION page example: 1-Jan-2008 to 1-Jan-2016, 8% coupon, 9% yield,
        # semiannual, basis 1 -> 5.99377; MDURATION = that / (1 + 0.09/2).
        s, m = self.D(2008, 1, 1), self.D(2016, 1, 1)
        dur = call("DURATION", s, m, 0.08, 0.09, 2, 1)
        self.assertAlmostEqual(dur, 5.993774955545185, places=6)
        self.assertAlmostEqual(call("MDURATION", s, m, 0.08, 0.09, 2, 1),
                               dur / (1 + 0.09 / 2), places=9)

    def test_accrint_documented_example(self):
        # ACCRINT page: issue 1-Mar, first interest 31-Aug, settle 1-May, 10%,
        # 1000 par, semiannual, basis 0 -> 16.666667 (a third of a 50 coupon).
        i, f, s = self.D(2008, 3, 1), self.D(2008, 8, 31), self.D(2008, 5, 1)
        self.assertAlmostEqual(call("ACCRINT", i, f, s, 0.10, 1000, 2, 0),
                               1000 * 0.05 / 3, places=6)

    def test_coupon_days_add_up_on_every_basis(self):
        # COUPDAYBS + COUPDAYSNC = COUPDAYS. Holds on bases 0, 1, 3, 4; basis 2
        # (actual/360) counts the ends actual but reports COUPDAYS as 360/freq,
        # so it is left out, as Excel does and as the corpus (107-110) tests.
        s, m = self.D(2008, 2, 15), self.D(2017, 11, 15)
        for b in (0, 1, 3, 4):
            bs = call("COUPDAYBS", s, m, 2, b)
            nc = call("COUPDAYSNC", s, m, 2, b)
            self.assertAlmostEqual(bs + nc, call("COUPDAYS", s, m, 2, b),
                                   msg="basis %d" % b)

    def test_coupon_counts_agree_with_yearfrac(self):
        # The done-criterion: the coupon day count is YEARFRAC's day count.
        # Basis 0 and 4 are 30/360, so COUPDAYBS = YEARFRAC(pcd, settle) * 360.
        s, m = self.D(2008, 2, 15), self.D(2017, 11, 15)
        for b in (0, 4):
            pcd = call("COUPPCD", s, m, 2, b)
            self.assertAlmostEqual(call("COUPDAYBS", s, m, 2, b),
                                   call("YEARFRAC", pcd, s, b) * 360, places=6,
                                   msg="basis %d" % b)
        # Basis 1/2/3 count actual days: COUPDAYBS = settle - pcd.
        for b in (1, 2, 3):
            pcd = call("COUPPCD", s, m, 2, b)
            self.assertAlmostEqual(call("COUPDAYBS", s, m, 2, b), s - pcd,
                                   msg="basis %d" % b)

    def test_end_of_month_maturity_keeps_end_of_month(self):
        # Maturity 31-Aug: coupons fall on the last day of Feb/Aug, not a
        # drifting 28th. Settle on leap 29-Feb-2008 -> previous coupon is that day.
        s, m = self.D(2008, 2, 29), self.D(2010, 8, 31)
        self.assertEqual(call("COUPPCD", s, m, 2, 0), self.D(2008, 2, 29))
        self.assertEqual(call("COUPNCD", s, m, 2, 0), self.D(2008, 8, 31))

    def test_bad_arguments(self):
        s, m = self.D(2008, 2, 15), self.D(2017, 11, 15)
        self.assertIs(call("PRICE", m, s, 0.0575, 0.065, 100, 2, 0), NUM)   # settle>maturity
        self.assertIs(call("PRICE", s, m, 0.0575, 0.065, 100, 3, 0), NUM)   # freq not 1/2/4
        self.assertIs(call("PRICE", s, m, 0.0575, 0.065, 100, 2, 5), NUM)   # basis out of 0-4
        self.assertIs(call("PRICE", s, m, -0.01, 0.065, 100, 2, 0), NUM)    # negative coupon
        self.assertIs(call("COUPNUM", "bad", m, 2, 0), VALUE)               # not a date


if __name__ == "__main__":
    unittest.main()
