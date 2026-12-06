# Gridless conformance report

Written by `python tests/run_corpus.py --report`. Every number below was obtained by running `corpus/*.jsonl` through the engine on the machine that built this file. Nobody here has run Excel: the expected results come from the published documentation and from `docs/DESIGN.md`. **`file` authority is 0** -- not one case has been checked against a value saved by a real spreadsheet. See `corpus/AUTHORITY.md` for what each authority means.

## Score by family

Each cell is the number of cases of that authority in the family (`example` copied from a page, `reading` our reading of a page, `team` a rule only we wrote, `file` saved by a real spreadsheet).

| Family | Pass | Cases | % | example | reading | team | file |
|---|---:|---:|---:|---:|---:|---:|---:|
| arrays | 167 | 167 | 100% | 0 | 165 | 2 | 0 |
| context | 136 | 136 | 100% | 0 | 133 | 3 | 0 |
| datetime | 212 | 212 | 100% | 0 | 139 | 73 | 0 |
| errors | 92 | 92 | 100% | 0 | 20 | 72 | 0 |
| financial | 279 | 279 | 100% | 38 | 237 | 4 | 0 |
| information | 67 | 67 | 100% | 0 | 67 | 0 | 0 |
| logical | 81 | 81 | 100% | 0 | 65 | 16 | 0 |
| lookup | 74 | 74 | 100% | 0 | 72 | 2 | 0 |
| math | 173 | 173 | 100% | 56 | 110 | 7 | 0 |
| operators | 225 | 225 | 100% | 0 | 5 | 220 | 0 |
| references | 74 | 74 | 100% | 0 | 0 | 74 | 0 |
| statistics | 383 | 383 | 100% | 22 | 352 | 9 | 0 |
| text | 337 | 337 | 100% | 16 | 317 | 4 | 0 |
| **all** | **2300** | **2300** | **100%** | **132** | **1682** | **486** | **0** |

**2300 of 2300 formula cases give the documented result.**

## Function coverage

312 of 312 registered functions have at least one corpus case.
 None is left untested.

## Failing cases

None: every case gives the documented result.
