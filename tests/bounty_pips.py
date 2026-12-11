# Gridless bounty proof: YEARFRAC basis 0, February month-end.
# Formula: =YEARFRAC(DATE(2024,1,31),DATE(2024,2,29),0)
# Gridless gives 0.080555... (29/360). Excel gives 0.083333... (30/360).
# Rule (MS-OI29500, US NASD 30/360): day 31 -> 30, and a 28/29 February
# month-end date is adjusted to 30 February. Jan 31 -> 30, Feb 29 -> 30,
# count = 30 days, so YEARFRAC = 30/360 = 0.083333...
# Gridless instead reuses the DAYS360 US rule (only the START last-day
# becomes 30; end Feb 29 stays 29), giving 29/360. YEARFRAC basis 0 is
# NOT identical to DAYS360/360. Internal inconsistency: financial.py
# _d360_us applies the Feb-end adjustment, datetime.yearfrac does not.
# Second case: =YEARFRAC(DATE(2024,2,29),DATE(2025,2,28),0)
# Gridless 358/360 = 0.994444..., Excel exactly 1.
FORMULAS = [
    ("=YEARFRAC(DATE(2024,1,31),DATE(2024,2,29),0)", 30/360),
    ("=YEARFRAC(DATE(2024,2,29),DATE(2025,2,28),0)", 1.0),
]
for formula, expected in FORMULAS:
    print(formula, "expected (Excel):", expected)
print("Run each formula in Gridless: it returns 29/360 and 358/360 instead.")
