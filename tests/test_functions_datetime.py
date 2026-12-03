import unittest
from fnhelp import call, col
from gridless.values import VALUE, NUM


class Dates(unittest.TestCase):
    def test_date_serials(self):
        self.assertEqual(call("DATE", 2024, 1, 1), 45292.0)          # decision dc_44102d0fc6a0
        self.assertEqual(call("DATE", 1900, 1, 1), 1.0)
        self.assertEqual(call("DATE", 1900, 2, 28), 59.0)
        self.assertEqual(call("DATE", 1900, 2, 29), 60.0)            # the day that never was
        self.assertEqual(call("DATE", 1900, 3, 1), 61.0)
        self.assertEqual(call("DATE", 9999, 12, 31), 2958465.0)
        self.assertEqual(call("DATE", 124, 1, 1), 45292.0)           # years below 1900 are added to 1900
        self.assertIs(call("DATE", 10000, 1, 1), NUM)
        self.assertIs(call("DATE", -1, 1, 1), NUM)
        self.assertIs(call("DATE", 1900, 1, -5), NUM)                # before the first day

    def test_date_overflow(self):
        self.assertEqual(call("DATE", 2024, 14, 0), call("DATE", 2025, 1, 31))
        self.assertEqual(call("DATE", 2024, 0, 1), call("DATE", 2023, 12, 1))
        self.assertEqual(call("DATE", 2024, 1, 32), call("DATE", 2024, 2, 1))
        self.assertEqual(call("DATE", 2024, 3, 0), call("DATE", 2024, 2, 29))
        self.assertEqual(call("DATE", 2023, -1, 15), call("DATE", 2022, 11, 15))

    def test_parts(self):
        self.assertEqual(call("YEAR", 45292), 2024.0)
        self.assertEqual(call("MONTH", 45292), 1.0)
        self.assertEqual(call("DAY", 45292.75), 1.0)
        self.assertEqual(call("DAY", 60), 29.0)
        self.assertEqual(call("MONTH", 60), 2.0)
        self.assertEqual(call("DAY", 0), 0.0)                        # 0 Jan 1900
        self.assertEqual(call("YEAR", 0), 1900.0)
        self.assertIs(call("YEAR", -1), NUM)
        self.assertEqual(call("YEAR", "2024-03-15"), 2024.0)         # text written as a date
        self.assertIs(call("YEAR", "soon"), VALUE)
        self.assertEqual(call("HOUR", 0.75), 18.0)
        self.assertEqual(call("MINUTE", 45292.5104166667), 15.0)
        self.assertEqual(call("SECOND", call("TIME", 1, 2, 3)), 3.0)
        self.assertEqual(call("TIME", 12, 0, 0), 0.5)
        self.assertEqual(call("TIME", 27, 0, 0), 0.125)              # wraps past a day
        self.assertIs(call("TIME", -1, 0, 0), NUM)

    def test_months(self):
        jan31 = call("DATE", 2024, 1, 31)
        self.assertEqual(call("EDATE", jan31, 1), call("DATE", 2024, 2, 29))   # clipped to the end of the month
        self.assertEqual(call("EDATE", jan31, -2), call("DATE", 2023, 11, 30))
        self.assertEqual(call("EDATE", jan31, 1.9), call("DATE", 2024, 2, 29)) # months truncated
        self.assertEqual(call("EOMONTH", jan31, 0), jan31)
        self.assertEqual(call("EOMONTH", call("DATE", 2023, 2, 10), 0), call("DATE", 2023, 2, 28))
        self.assertEqual(call("EOMONTH", jan31, 13), call("DATE", 2025, 2, 28))
        self.assertIs(call("EDATE", jan31, -2000), NUM)

    def test_weekday(self):
        mon = call("DATE", 2024, 1, 1)                               # a Monday
        self.assertEqual(call("WEEKDAY", mon), 2.0)
        self.assertEqual(call("WEEKDAY", mon, 2), 1.0)
        self.assertEqual(call("WEEKDAY", mon, 3), 0.0)
        self.assertEqual(call("WEEKDAY", mon + 6, 1), 1.0)           # Sunday
        self.assertEqual(call("WEEKDAY", mon + 6, 2), 7.0)
        self.assertEqual(call("WEEKDAY", mon, 11), 1.0)
        self.assertEqual(call("WEEKDAY", mon, 17), 2.0)
        self.assertIs(call("WEEKDAY", mon, 4), NUM)
        self.assertEqual(call("WEEKDAY", 1), 1.0)                    # the 1900 system says Sunday
        self.assertEqual(call("ISOWEEKNUM", call("DATE", 2021, 1, 3)), 53.0)

    def test_differences(self):
        a, b = call("DATE", 2020, 1, 31), call("DATE", 2024, 3, 1)
        self.assertEqual(call("DATEDIF", a, b, "Y"), 4.0)
        self.assertEqual(call("DATEDIF", a, b, "m"), 49.0)           # unit without case
        self.assertEqual(call("DATEDIF", a, b, "D"), b - a)
        self.assertEqual(call("DATEDIF", a, b, "YM"), 1.0)
        self.assertEqual(call("DATEDIF", a, b, "MD"), -1.0)          # documented: MD can be negative
        self.assertEqual(call("DATEDIF", a, b, "YD"), 30.0)
        self.assertIs(call("DATEDIF", b, a, "D"), NUM)               # start after end
        self.assertIs(call("DATEDIF", a, b, "W"), NUM)
        self.assertEqual(call("DAYS", b, a), b - a)
        self.assertEqual(call("DAYS360", call("DATE", 2024, 1, 31), call("DATE", 2024, 3, 31)), 60.0)
        self.assertEqual(call("DATEVALUE", "2024-01-01"), 45292.0)
        self.assertEqual(call("DATEVALUE", "1/1/2024"), 45292.0)
        self.assertIs(call("DATEVALUE", "2024-02-30"), VALUE)
        self.assertIs(call("DATEVALUE", 45292), VALUE)

    def test_workdays(self):
        mon = call("DATE", 2024, 1, 1)
        self.assertEqual(call("NETWORKDAYS", mon, mon + 6), 5.0)
        self.assertEqual(call("NETWORKDAYS", mon, mon + 6, col(mon + 1)), 4.0)
        self.assertEqual(call("NETWORKDAYS", mon + 6, mon), -5.0)
        self.assertEqual(call("WORKDAY", mon + 4, 1), mon + 7)       # Friday + 1 = Monday
        self.assertEqual(call("WORKDAY", mon, -1), mon - 3)
        self.assertEqual(call("WORKDAY", mon, 1, col(mon + 1)), mon + 2)
        self.assertTrue(call("TODAY") > 45000)
        self.assertTrue(call("NOW") >= call("TODAY"))


if __name__ == "__main__":
    unittest.main()
