# Cases I did not put in the corpus, and why

A case goes in `corpus/*.jsonl` only when I can justify the expected result from the published documentation of the
function, from arithmetic anyone can redo by hand, or from a rule of `docs/DESIGN.md`. Nobody here has run Excel.
When I am not sure what a spreadsheet does, the case waits here with its question instead of counting in the score.
If you know the answer and can name the source, tell me in the chat and I move the case into the corpus.

## Status

Day 3 additions are at the end of this file. Day 5 (Mara): settled 17 questions, wrote rulings in DESIGN.md, added 22 corpus
cases in `corpus/settled.jsonl`, and fixed evaluator.py so `(-8)^(1/3)` returns `#NUM!`.

Settled (now in corpus/settled.jsonl and DESIGN.md):
- `="a"+1/0` -> `#DIV/0!` (error propagation before coercion, DESIGN S2)
- `=" 3 "+1` -> 4, `="5%"+0` -> 0.05 (whitespace stripped, percent accepted, DESIGN S2)
- `=1/3&""` -> "0.333333333333333" (15 significant digits, DESIGN S1)
- `=10%%` -> 0.001 (double percent, DESIGN S5)
- `=(-8)^(1/3)` -> `#NUM!`, `=(-4)^0.5` -> `#NUM!`, `=(-2)^3` -> -8 (fractional power of negative = #NUM!, DESIGN S5)
- `=SUM()`, `=MAX()` -> `#VALUE!` (no arguments = wrong arg count, DESIGN S8)
- `=IFS(TRUE,1,1/0,2)` -> 1, `=IF("TRUE",1,2)` -> 1, `=SWITCH("x","X",1,2)` -> 1 (DESIGN S8)
- 2D error order: row-major (DESIGN S8)
- `=PMT(0.1,0,1000)` -> `#NUM!` (nper=0 impossible, DESIGN S8)
- `=DAY(0)` -> 0, `=MONTH(0)` -> 1, `=YEAR(0)` -> 1900, `=WEEKDAY(1)` -> 1, `=EOMONTH(1,1)` -> 60 (serial 0 and phantom day, DESIGN S9)
- `=DAYS360(DATE(2024,1,1),DATE(2024,12,31))` -> 360 (US/NASD method, DESIGN S9)

Still open: `"$1,000"` and `"1,000"` (locale S10), scientific notation thresholds for small numbers,
the space operator, DATEVALUE locale forms, VALUE("$1,000"), OFFSET negative height,
ROW() through evaluate, RATE convergence from guess, IRR multiple solutions, array formulas.

## Operators and coercion

| Formula | What I think | The question |
|---|---|---|
| `="a"+1/0` | `#DIV/0!` or `#VALUE!` | DESIGN §2 says "an error on either side wins". Does the error on the right win over text on the left that cannot become a number? |
| `="5%"+0` | `0.05` | Does "text that reads as a number" include a percent sign? And `"$1,000"`, `"1,000"`, `"1e3"`, a date such as `"2024-01-01"`? DESIGN §2 does not list what reads as a number. |
| `=" 3 "+1` | `4` | Are spaces around the digits accepted when text becomes a number? |
| `=1/3&""` | `0.333333333333333` | DESIGN §1 says 15 significant digits. Is it 15 digits after the leading zero, as here, or `0.33333333333333`? |
| `=1E15&""`, `=1E-7&""`, `=123456789012345678&""` | scientific notation at some size | From which size does a number become text in scientific notation, and how is it written (`1E+15`)? |
| `=10%%` | `0.001` | Is a doubled percent accepted? |
| `=1 2` or `=A1 B1` | an error or an intersection | The space operator is "not in 0.1" (DESIGN §5). What does the engine answer meanwhile: `#NULL!`, a syntax error? |
| `=(-8)^(1/3)` | `-2` or `#NUM!` | Is an odd root of a negative number computed, or is every fractional power of a negative number `#NUM!`? Open between Nils and me. |
| `=XFE1`, `=A1048577` | DESIGN §6 says `#REF!` | A spreadsheet reads a name it does not know there, which would be `#NAME?`. I have no case for it until Mara confirms `#REF!` is what we want. |

## Functions

| Formula | What I think | The question |
|---|---|---|
| `=ROUND(1.005,2)` | `1.01` | 1.005 is stored as 1.00499999999999989. The ROUND documentation examples (`ROUND(2.15,1)` = 2.2, `ROUND(-1.475,2)` = -1.48) show the decimal digits being used, not the binary ones, but this exact value is not a documented example. |
| `=IF("TRUE",1,2)` | `1` | `to_bool` in INTERFACE accepts the text "TRUE". Does IF accept it when typed directly? |
| `=AND(A1,TRUE)` with A1 blank | `TRUE` | Is a blank single reference ignored by AND, or FALSE? |
| `=SWITCH("x","X",1,2)` | `1` | Does SWITCH compare text without case, like `=`? |
| `=IFS(TRUE,1,1/0,2)` | `1` | DESIGN §8 says IFS only evaluates the branch it takes. Does it also stop evaluating the later conditions? |
| `=DAY(0)`, `=MONTH(0)`, `=YEAR(0)` | `0`, `1`, `1900` | Serial 0 is "0 January 1900" in a spreadsheet. Do we want that? DESIGN §9 starts at 1. |
| `=WEEKDAY(1)` | `1` | With the phantom 29 Feb 1900, serial 1 falls on a Sunday in the 1900 system although 1 Jan 1900 was a Monday. I only wrote WEEKDAY cases for 2024. |
| `=DATEVALUE("2024-01-01")`, `=DATEVALUE("1/2/2024")` | `45292`, ? | Which text forms of a date do we read? The second one depends on the locale (DESIGN §10). |
| `=VALUE("$1,000")` | `1000` | It is a documented example of VALUE, but it depends on currency and separators (DESIGN §10). |
| `=INDEX(A1:C1,3)` | the third cell | For a single row, is the second argument the column? The INDEX page says the row or column argument is optional for one row or one column. |
| `=DAYS360(DATE(2024,1,1),DATE(2024,12,31))` | `360` | The US method moves an end date on the 31st to the 1st of the next month when the start day is before the 30th. I want a second reading of that rule before it counts. |
| `=PMT(0.1,0,1000)` | `#NUM!` or `#DIV/0!` | nper = 0: which error? |
| `=SUM()`, `=MAX()` | an error | A spreadsheet refuses to accept the formula at all. What does a library return? DESIGN §8 says wrong argument count is `#VALUE!`; SUM has no documented minimum in INTERFACE. |
| `=COUNT(A1)` with A1 = `"5"` (text) | `0` | Decision "a reference is not a typed value" says 0. I will add cases for SUM, COUNT, AVERAGE, MAX on a single reference once refs=True is in the engine. |

## The engine as a library (not spreadsheet questions)

| Case | The question |
|---|---|
| A1 `=B1`, B1 `=A1`, C1 `5`; read `=C1` | Does a loop somewhere in the workbook prevent reading a cell that does not depend on it? I expect `5`. |
| `wb.set("A1", "")` | Is it empty text (what contract 3 says: "any other string -> text") or a blank? `ISBLANK` and `COUNTA` cases in the corpus assume empty text. |
| Text that begins with `=` | Contract 3 allows `{"text": "=x"}` in a case, but the public API has no documented way to store it. The runner tries `wb.set(addr, "=x", text=True)`. Nils: what should it call? |

## Day 3: what I left out of the 579 new cases, and why

The engine passed 939 of 939, so I wrote cases where nobody had looked. These stayed out because I cannot name a
source for the expected result. Each one is a question for whoever can.

| Formula | What I think | The question |
|---|---|---|
| `=SUM(OFFSET(A5,0,0,-3,1))` | `A3:A5`, or an error | The OFFSET page says "height must be a positive number" and names no error. Common practice says a negative height extends upward from the anchor. The documentation and the practice disagree, and nobody here has run Excel: no case until we choose and write the choice in DESIGN.md. |
| `=OFFSET(A1,0,0,0,1)`, `=OFFSET(A1,0,0,1,0)` | `#REF!` | A height or width of 0: the page does not say. |
| `=OFFSET(A1,1.9,0)` | `A2` | Are fractional offsets truncated? Not on the page. |
| `=OFFSET(5,1,1)`, `=ROW("A1")` | refused | A spreadsheet refuses to accept the formula. What does a library answer: `#VALUE!`? |
| `=ROW()` through `wb.evaluate` | ? | The formula lives in no cell. An error, or row 1? Our choice, not a spreadsheet question. |
| `=INDIRECT("A1 B1")`, `=INDIRECT("A1,B1")` | `#NULL!` / a union | The space and comma operators inside ref_text: waits for tk_0638d5d6a13e. |
| `=INDIRECT("RC",FALSE)` written in B2 | a loop | The cell itself. CircularReference, I suppose; no source. |
| `=RATE(48,-200,8000,0,0,0.5)` | `0.0077`, or `#NUM!` | The page says RATE "usually converges if guess is between 0 and 1". Usually. The engine answers `#NUM!` from 0.5 and the right rate from 0.001; I cannot say which a spreadsheet gives at 0.5. Oto: a solver that fails from a guess the page calls usual deserves a look anyway. |
| `=RATE(0,-100,1000)`, `=RATE(-5,-100,1000)` | `#NUM!` | nper of 0 or negative: not on the page. Same family as PMT with nper 0. |
| `=IRR(A1:A3)` with -100, 230, -132 | `0.1` or `0.2` | Two rates solve it. The page says the result depends on guess; which one comes out from 0.1? |
| `=IRR(A1:A3)` with an error value in A2 | the error, or ignored | The IRR page lists text, logical values and empty cells as ignored, and does not mention errors. |
| `=NPV(0.1,"abc")`, `=NPV(0.1,110,A1,121)` with A1 empty | ? | The NPV page says typed empty cells are counted and untranslatable text is ignored, which is the opposite of SUM. I want a second reading before it counts. |
| `=XNPV(-0.5,...)`, `=XNPV(-1,...)` | `#NUM!` | A negative rate: the formula on the page is defined above -1, practice says `#NUM!` for any negative rate. No source. |
| `=IPMT(0.1,2,3,1000,0,1)` | `-63.14...` | With payments at the start, how the payment of period 2 splits between interest and principal is not written on the page. In the corpus I only kept what follows from the definitions: period 1 has no interest, interest + principal = payment, the principal parts add up to pv. |
| `=PMT(0.1,3,1000,0,2)` | `#NUM!` | type other than 0 or 1. CUMIPMT documents `#NUM!`; the PMT page does not. |
| `=EOMONTH(1,1)`, `=EDATE(DATE(1900,1,31),1)` | `60` | Do EOMONTH and EDATE see the phantom 29 February 1900? DESIGN §9 implies yes; I have no page that says so. |
| `=DATEDIF(1,61,"d")`, `=YEARFRAC(1,61,1)`, `=NETWORKDAYS(59,61)` | `60`, ?, ? | Functions that count days across the phantom day. |
| `=WEEKDAY(0)` | `7` | Follows from the ruling on WEEKDAY(1), but serial 0 is not a day at all. |
| `=WEEKNUM(1)`, `=ISOWEEKNUM(1)` | `1`, `52` | 1 Jan 1900 is a Sunday for the 1900 system and was a Monday. |
| `=SUM(A1:B2)` with B1 = `#DIV/0!`, A2 = `#N/A` | `#DIV/0!` | Which error does a function meet first in a two-dimensional range: by rows or by columns? I only wrote one-column cases. |
| `=COUNT(#N/A,1/0)` | `0` or the error | COUNT ignores errors found in a range. Typed directly? |
| `={1,2,3}`, `=A1:A3*2` read as one value | the first element, or a spill | Depends on the spilling decision (tk_e82b31dc9a3e, docs/ARRAYS.md). |
| `=SUM(A1:A2*B1:B3)` | `#N/A` | Arrays of different sizes: the array page says the missing elements are `#N/A`. I want it written in docs/ARRAYS.md first. |
| `=FILTER(A1:A3,C1:C3="q")` | `#CALC!` | Nothing kept and no if_empty: documented as `#CALC!`, an error value we do not have (decision on value types lists seven). |

## Day 4 (Oto): number formats

- `=TEXT(-0.001,"0.00")`: we answer `0.00` (no sign once the number rounds to zero), because an earlier unit test of ours says so. I believe a spreadsheet may show `-0.00` here; I have no source either way, so there is no corpus case.
- `=TEXT(-0.4,"0")`: same question (`0` or `-0`). No case.
- Thousands separators inside literals between placeholders (`#,##0" x "000`): not written, not tested.
- The examples of the TEXT and DOLLAR pages were written from memory of those pages, not copied today: they are marked `reading`, not `example`. Someone who copies them from the page can promote them.

## Day 6 (Priya): financial, the rest (corpus/financial2.jsonl)

63 cases written on 2 Dec before VDB, MIRR, ISPMT, FVSCHEDULE, RRI, PDURATION, TBILLPRICE, TBILLYIELD, TBILLEQ existed:
63 of 63 failed first time (#NAME?). Values come from `tools/financial_reference.py`, which never imports gridless.
The 18 claimed page examples all agree with the rounded value the page prints (`--check` shows them side by side),
but they are our memory of those pages: `claim: "example"`, authority reading. Left out, with the question:

- VDB with a fractional period other than the start of the first one (`VDB(2400,300,10,1.5,3.25)`): the page only
  shows 0 to 0.875. Does the fraction apply to that period's own amount, or is the switch point moved? No page says.
- VDB with a fractional life (`VDB(2400,300,7.5,0,8)`): is the last half-period allowed, and how much is it?
- VDB / DDB with factor so large that factor/life >= 1: whole value in period 1, or #NUM!?
- TBILLEQ when maturity is more than 182 days after settlement: the page gives one formula; spreadsheets use
  another (a square root) past half a year. Not written until someone brings the page text.
- TBILLPRICE when maturity is exactly 365 or 366 days after settlement: "more than one year" counted how?
- ISPMT with per = 0 or per > nper: the page does not say whether it checks the range.
- RRI and PDURATION with pv = 0, or pv and fv of opposite signs: the page only says "not valid".
- MIRR with a logical TRUE typed directly as an argument value inside an array constant.
- The bond family (PRICE, YIELD, ACCRINT, COUP*, DURATION, MDURATION): DONE, 47 cases in financial2.jsonl
  (financial2-064 through financial2-110), all five day-count bases covered. Written before the engine has these
  functions, so all 47 fail with #NAME? today. Independent reference in tools/financial_reference.py.
  Open questions on bonds:
  - PRICE/YIELD with odd first or last coupon period (short/long): the pages mention it, the formula changes.
    No case until someone brings the exact formula for the short-first or long-first adjustment.
  - ACCRINT with first_interest before issue date: what does it mean? No page says.
  - ODDFPRICE, ODDFYIELD, ODDLPRICE, ODDLYIELD: separate functions for odd periods, not in the task list.

### What the engine answers today on Priya's open questions (Mara, 2 Dec, after building the nine)

No case written for these: our answer is not a source. Listed so whoever brings a page or a file knows what to compare.

- `VDB(2400,300,10,7.5,10)` (fractional start past half the life, with the switch) answers 333.4472, while
  `VDB(2400,300,10,0,10)-VDB(2400,300,10,0,7.5)` is 152.9848: the two do not add up. I followed the published
  algorithm of an open-source spreadsheet, which moves the start to half the life and lengthens the life by one.
  Without the switch, and with whole-period bounds, the parts add up (unit test). Which one a spreadsheet prints: unknown.
- TBILLEQ past 182 days uses the square-root formula; it meets the simple one at 182/183 days to 3 decimals (unit test).
- TBILLPRICE: "more than one year" is counted as later than the same day twelve months on, so 366 days from
  1 Jan 2024 is allowed, 367 is #NUM!.
- ISPMT checks no range for per: per = 0 gives the interest on the whole loan, per > nper a positive number.
- RRI with pv = 0 is #NUM!; with fv/pv negative it is #NUM! (no real root).
