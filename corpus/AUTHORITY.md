# Who vouches for each expected result (authority)

Written by Priya on 26 Nov 2026. The rule applied by `tools/sort_authority.py` and checked by `tests/test_corpus_authority.py`.
Nobody on this team has run Excel, and no documentation page is copied into this workshop.

## The rule

- **example**: the case carries `quote` (the formula and the result exactly as the page prints them) and `page` (its title or address). Without the copy it is not an example, it is our memory of one. **4 Dec: 72 cases** (Mara): the ROUND/ROUNDUP/ROUNDDOWN/MOD/EVEN/ODD/CEILING/FLOOR/QUOTIENT/GCD/LCM/MROUND/SUMIF/MID/LEFT/RIGHT/UPPER/LOWER/PROPER/SEARCH examples, each fetched from its Microsoft Support page and the printed result matched our value. Listed in the 4 Dec section below. (On 24 Nov 33 cases marked `example` had no copy and were demoted; this is the first time the copy is really in the file.)
- **reading**: the case cites a published page, and the expected result is what we understood from it, or computed from a formula the page gives. **1455 cases** (run of 2 Dec, financial2 included).
- **team**: the result needs a rule only we wrote (docs/DESIGN.md, team/INTERFACE.md, a ruling, a decision). When a case cites a page AND one of our rules, the weakest link decides: if the result needs our rule, it is team, and `why_team` says which rule. **481 cases** on 2 Dec (10 of them moved from the unsorted pile on 26 Nov, listed below).
- **file**: the cached value in a file saved by a real spreadsheet. **0 cases**: no such file exists here yet (the road: `python tools/corpus_exam.py write exam/` makes the whole corpus into .xlsx files; a person opens and saves them in a real spreadsheet; `grade` reads the answers back).
- `claim: "example"` marks a reading whose source says the page prints that example. **210 cases** left on 4 Dec (72 promoted to `example`, 22 dropped the claim because the page's example table does not print them; see the 4 Dec section). They are the first to promote: bring the page text in as `quote` + `page`, check the value, change `authority` to `example`.

A mention of DESIGN that is only about scope ("DESIGN section 10 says not in 0.1", "INTERFACE says day two") does not make a case team.
SUM / AVERAGE cases citing DESIGN section 3 and date cases citing DESIGN section 9 stay reading where section 3 or 9 restates what the function page says (numbers typed as text count, text in a range is skipped, the 1900 serial system with its phantom 29 Feb, which the date pages and the leap-year support article describe). That is my judgement, and the one most worth a second reader.

## The 10 moved to team today

| Id | Why our rule is needed |
|---|---|
| datetime-037 | YEAR of a negative serial is #NUM!: DESIGN section 9, not on the page |
| datetime-038 | YEAR of non-numeric text is #VALUE!: DESIGN section 2 |
| logical-007 | IF with a text condition: #VALUE! is DESIGN section 2, no IF page says it |
| logical-008 | IF(A1=0,0,1/A1) gives 0 only if IF is lazy: DESIGN section 8 |
| logical-010 | the branch not taken holds 1/0: laziness is DESIGN section 8 |
| logical-011 | the branch not taken holds 1/0: laziness is DESIGN section 8 |
| logical-012 | an error as condition is returned: DESIGN section 8 |
| logical-013 | an error as condition is returned: DESIGN section 8 |
| logical-016 | a blank cell as condition is FALSE: INTERFACE to_bool |
| lookup-013 | text "2" not matching 2 in VLOOKUP is DESIGN section 4 |

## The 205 claimed examples, waiting for the page text

By family: arrays 9, context 5, datetime 10, financial 32, logical 1, lookup 4, math 72, statistics 9, text 63. The column 'passes' is today's run (version of this push).

| Family | Source written in the case | Cases | Ids | Passes |
|---|---|---:|---|---:|
| arrays | Array constants documentation, with the documentation of the function: ROWS example | 1 | arrays-061 | 1 |
| arrays | Array constants documentation, with the documentation of the function: COLUMNS example | 1 | arrays-062 | 1 |
| arrays | Array constants documentation, with the documentation of the function: SUMPRODUCT example | 1 | arrays-063 | 1 |
| arrays | Array constants documentation, with the documentation of the function: HLOOKUP example | 1 | arrays-066 | 1 |
| arrays | Array constants documentation, with the documentation of the function: LOOKUP example (array form) | 2 | arrays-067, arrays-068 | 2 |
| arrays | Array constants documentation, with the documentation of the function: MDETERM example | 2 | arrays-072, arrays-073 | 0 |
| arrays | MDETERM documentation example: an array that is not square is #VALUE! | 1 | arrays-092 | 0 |
| context | OFFSET documentation example: D3 moved 3 rows up and 3 columns left is off the sheet | 1 | context-095 | 1 |
| context | ADDRESS documentation example | 4 | context-133, context-134, context-135, context-136 | 4 |
| datetime | DATE documentation: examples and overflow rules | 8 | datetime-017, datetime-019, datetime-020, datetime-021, datetime-022, datetime-025, datetime-026, datetime-027 | 8 |
| datetime | DATE documentation example: 2 September 2007 | 1 | datetime-023 | 1 |
| datetime | DATE documentation example: 16 December 2007 | 1 | datetime-024 | 1 |
| financial | IRR documentation example: the rate for which NPV is 0 (documented -2.1% and 8.7%) | 3 | financial-022, financial-023, financial-025 | 3 |
| financial | RATE documentation example: a four-year 8000 loan paid 200 a month (documented 1% monthly, 9.24% a year) | 2 | financial-026, financial-027 | 2 |
| financial | SLN / SYD / DDB documentation examples | 6 | financial-028, financial-029, financial-030, financial-031, financial-032, financial-033 | 6 |
| financial | IPMT / PPMT documentation examples (interest of period 1 is the balance times the rate; principal is the payment minus the interest) | 2 | financial-035, financial-036 | 2 |
| financial | FV documentation example, value computed from the annuity equation of the PV page: pv*(1+rate)^nper + pmt*(1+rate*type)*((1+rate)^nper-1)/rate + fv = 0 (documented 82846.25; pv left empty is 0) | 1 | financial-042 | 1 |
| financial | FV documentation example, value computed from the annuity equation of the PV page: pv*(1+rate)^nper + pmt*(1+rate*type)*((1+rate)^nper-1)/rate + fv = 0 (documented 2301.40) | 1 | financial-043 | 1 |
| financial | PV documentation example, value computed from the annuity equation of the PV page: pv*(1+rate)^nper + pmt*(1+rate*type)*((1+rate)^nper-1)/rate + fv = 0 (documented -59777.15; fv left empty is 0) | 1 | financial-044 | 1 |
| financial | CUMIPMT documentation example (documented -11135.23213) | 1 | financial-065 | 1 |
| financial | CUMIPMT documentation example (documented -937.5) | 1 | financial-066 | 1 |
| financial | CUMPRINC documentation example (documented -934.1071234) | 1 | financial-067 | 1 |
| financial | CUMPRINC documentation example (documented -68.27827118) | 1 | financial-068 | 1 |
| financial | XNPV documentation: sum of P_i / (1+rate)^((d_i - d_1)/365) (the documented example, 2086.65) | 1 | financial-119 | 1 |
| financial | XIRR documentation: the rate for which XNPV is 0 (the documented example, 0.373362535) | 1 | financial-131 | 1 |
| financial | DB documentation example (documented 186083.33): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-155 | 1 |
| financial | DB documentation example (documented 259639.42): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-156 | 1 |
| financial | DB documentation example (documented 176814.44): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-157 | 1 |
| financial | DB documentation example (documented 120410.64): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-158 | 1 |
| financial | DB documentation example (documented 81999.64): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-159 | 1 |
| financial | DB documentation example (documented 55841.76): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-160 | 1 |
| financial | DB documentation example (documented 15845.10): rate = 1 - (salvage/cost)^(1/life) rounded to three decimals; first and last period are partial years | 1 | financial-161 | 1 |
| financial | DDB documentation example: Min((cost - total depreciation) * (factor/life), cost - salvage - total depreciation) (documented 1.32) | 1 | financial-164 | 1 |
| financial | DDB documentation example: Min((cost - total depreciation) * (factor/life), cost - salvage - total depreciation) | 1 | financial-165 | 1 |
| financial | DDB documentation example: Min((cost - total depreciation) * (factor/life), cost - salvage - total depreciation) (documented 22.12) | 1 | financial-166 | 1 |
| logical | CHOOSE documentation example: CHOOSE can return a range | 1 | logical-074 | 1 |
| lookup | ADDRESS documentation examples | 4 | lookup-053, lookup-054, lookup-055, lookup-056 | 4 |
| math | ROUND documentation examples | 7 | math-029, math-030, math-031, math-032, math-033, math-034, math-035 | 7 |
| math | ROUNDUP documentation examples | 5 | math-040, math-041, math-042, math-043, math-044 | 5 |
| math | ROUNDDOWN documentation examples | 5 | math-045, math-046, math-047, math-048, math-049 | 5 |
| math | MOD documentation examples: the result has the sign of the divisor | 6 | math-050, math-051, math-052, math-053, math-054, math-055 | 6 |
| math | QUOTIENT documentation examples | 4 | math-068, math-069, math-070, math-071 | 4 |
| math | FACT / COMBIN / PERMUT documentation examples | 10 | math-086, math-087, math-088, math-089, math-090, math-091, math-092, math-093, math-094, math-095 | 10 |
| math | GCD / LCM documentation examples | 8 | math-096, math-097, math-098, math-099, math-100, math-101, math-102, math-103 | 8 |
| math | CEILING documentation examples | 5 | math-104, math-105, math-106, math-107, math-108 | 5 |
| math | FLOOR documentation examples | 5 | math-109, math-110, math-111, math-112, math-113 | 5 |
| math | EVEN / ODD documentation examples | 9 | math-114, math-115, math-116, math-117, math-118, math-119, math-120, math-121, math-122 | 9 |
| math | MROUND documentation examples | 4 | math-123, math-124, math-125, math-126 | 4 |
| math | SUMIF documentation example | 4 | math-127, math-128, math-129, math-130 | 4 |
| statistics | MEDIAN / MODE documentation examples | 7 | statistics-029, statistics-030, statistics-031, statistics-032, statistics-033, statistics-034, statistics-035 | 7 |
| statistics | PERCENTILE.INC documentation example: 1,3,2,4 at 0.3 is 1.9 | 1 | statistics-082 | 1 |
| statistics | QUARTILE documentation example | 1 | statistics-086 | 1 |
| text | LEFT / RIGHT documentation examples | 11 | text-010, text-011, text-012, text-013, text-014, text-015, text-016, text-017, text-018, text-019, text-020 | 11 |
| text | MID documentation examples | 6 | text-021, text-022, text-023, text-024, text-025, text-026 | 6 |
| text | UPPER / LOWER / PROPER documentation examples | 9 | text-027, text-028, text-029, text-030, text-031, text-032, text-033, text-034, text-035 | 9 |
| text | FIND documentation examples: case-sensitive, no wildcards | 7 | text-047, text-048, text-049, text-050, text-051, text-052, text-053 | 7 |
| text | SEARCH documentation examples: not case-sensitive, wildcards allowed | 6 | text-054, text-055, text-056, text-057, text-058, text-059 | 6 |
| text | SUBSTITUTE documentation examples | 5 | text-060, text-061, text-062, text-064, text-065 | 5 |
| text | REPLACE documentation examples | 3 | text-066, text-067, text-068 | 3 |
| text | CHAR / CODE documentation examples | 7 | text-081, text-082, text-083, text-084, text-085, text-086, text-087 | 7 |
| text | FIXED documentation examples | 4 | text-091, text-092, text-093, text-094 | 4 |
| text | TEXT documentation examples (number formats, DESIGN §10 says not in 0.1) | 5 | text-095, text-096, text-097, text-098, text-099 | 5 |

## 2 Dec: 18 more claimed examples (Priya, corpus/financial2.jsonl)

Written before the functions existed, values from `tools/financial_reference.py`; each source names the value the page prints.
financial2-001 FVSCHEDULE, 006 RRI, 013-014 PDURATION, 020-021 ISPMT, 025-027 MIRR, 032-037 VDB, 050 TBILLPRICE, 051 TBILLYIELD, 052 TBILLEQ.

## 2 Dec: 59 more claimed examples (Oto, corpus/distributions.jsonl, 250 cases)

- 59 carry `claim: "example"`: each distribution page's example as I remember it (NORM.DIST(42,40,1.5,TRUE) = 0.9087888...), with `tol` set to the digits the page prints. Memory, not a copy: reading until someone brings the page text in. All 59 also agree, within that tol, with an independent statistics library (scipy 1.15) run on my machine, never with Gridless.
- 3 are team (error propagation, array rule A2, argument count), with `why_team`.
- The rest are reading: the documented definition of the distribution, value computed by that independent library.

## 4 Dec: 46 promoted to example, 18 claims dropped (Mara)

Each Microsoft Support page below was fetched, and the formula and result in the case
match what the page's example table prints. `quote` holds the page's own formula and
result (its spacing kept; `->` for the result column); `page` holds the title and URL.

| Function | Page | Promoted ids |
|---|---|---|
| ROUND | ROUND function, support.microsoft.com | math-029..035 (7) |
| ROUNDUP | ROUNDUP function | math-040..044 (5) |
| ROUNDDOWN | ROUNDDOWN function | math-045..049 (5) |
| MOD | MOD function | math-050..053 (4) |
| QUOTIENT | QUOTIENT function | math-068, math-069, math-070 (3) |
| GCD | GCD function | math-096..099 (4) |
| LCM | LCM function | math-101, math-102 (2) |
| CEILING | CEILING function | math-104..108 (5) |
| FLOOR | FLOOR function | math-109..113 (5) |
| MROUND | MROUND function | math-123..126 (4) |
| SUMIF | SUMIF function (A2:A5 property values, B2:B5 commissions) | math-127, math-128, math-129 (3) |
| EVEN | EVEN function | math-114..117 (4) |
| ODD | ODD function | math-118..122 (5) |
| MID | MID function (A2="Fluid Flow") | text-021, text-022, text-023 (3) |
| LEFT | LEFT function | text-010, text-011 (2) |
| RIGHT | RIGHT function | text-016, text-017 (2) |
| UPPER | UPPER function | text-027, text-028 (2) |
| LOWER | LOWER function | text-029, text-030 (2) |
| PROPER | PROPER function | text-032, text-033, text-034 (3) |
| SEARCH | SEARCH function | text-054, text-055 (2) |

Claims dropped (value is correct and still `reading`, but the page's example table does
not print it; most are stated only in the page's Remarks, so they are not a copied example):
math-054, math-055 (MOD(5,0), MOD(10,5)); text-012..015, text-020 (LEFT edge cases);
text-018, text-019 (RIGHT); text-024, text-025, text-026 (MID); text-035 (UPPER A1);
text-031 (LOWER of a number); text-056..059 (SEARCH wildcards / not-found);
math-071 (QUOTIENT(1,0)); math-100 (GCD(-1,2)); math-103 (LCM(-1,2)); math-130 (SUMIF "<0").
FACT/COMBIN/PERMUT (math-086..095) left for the next researcher: the FACT Support page URL I
had 404s; find the live page and bring its table in.

Not done, for the next researcher: FIND (text-047..053) — its Microsoft page is retired
("This article has been retired"), so the printed examples could not be fetched; left as
`reading` with the claim kept. Still claimed and unfetched: datetime (19), financial (32),
financial2 (18), distributions (59), arrays (9), context (5), lookup (4), statistics (9),
numfmt (13), logical (1), and the rest of math/text. 240 claims remain.

## 6 Dec: regression family, 5 promoted to example, 1 claim dropped (Mara)

The regression cases (Oto, 5 Dec) carried 6 `claim: "example"` tags; Oto and Priya asked which
were real. I fetched each Microsoft Support page and matched the printed example to our case,
and I re-derived each value with an engine-free script (not gridless). 5 match the page exactly
and are now `example`, each with `quote` (formula and result as printed) and `page` (URL):

| Id | Function | Printed quote | Page |
|---|---|---|---|
| regression-001 | FORECAST.LINEAR | =FORECAST.LINEAR(30,A2:A6,B2:B6) = 10.607253 | forecast-and-forecast-linear-functions-50ca49c9 |
| regression-003 | RSQ | =RSQ(A3:A9, B3:B9) = 0.05795 | rsq-function-d7161715 |
| regression-004 | STEYX | =STEYX(A3:A9,B3:B9) = 3.305719 | steyx-function-6ce74b2c |
| regression-005 | COVARIANCE.P | =COVARIANCE.P(A2:A6, B2:B6) = 5.2 | covariance-p-function-6f0e1e6d |
| regression-015 | T.TEST | =T.TEST(A2:A10,B2:B10,2,1) = 0.196016 | t-test-function-d4e08ec3 |

RSQ prints 0.05795 (5 figures); our stored value 0.05795019 rounds to it, so the quote is the
page's text and the case value is consistent with it.

Claim dropped (stays `reading`): **regression-006** (COVARIANCE.S). Our case reuses the
COVARIANCE.P data and expects 6.5, but the Microsoft COVARIANCE.S page example prints a
different dataset (`=COVARIANCE.S({2,4,8},{5,11,12}) = 9.666666667`). The value 6.5 is correct
(I re-derived it), but the page does not print it, so it is our reading, not a copied example.
example 127 -> 132, reading 1640 -> 1635, total unchanged (2253 of 2253).
