#!/usr/bin/env python3
"""Gridless corpus runner.  Pure Python 3, standard library only.

Runs every case of corpus/*.jsonl through the public API of the engine (Workbook.set / get / evaluate),
prints one line per failing case, a line per family, and ends with the public counter:

    N of M formula cases give the documented result

Rules (team/INTERFACE.md, contract 3):
- a function that is not implemented yet is a FAILED case, never a skipped one;
- a crash of the engine on one case is a failed case, not a crashed run;
- a case with "steps" is one case: the first expect and every step must match;
- "skip": "tk_..." counts in M and not in N;
- numbers compare with a relative tolerance of 1e-9 (or the absolute "tol" of the case);
  a boolean never equals a number; text compares exactly, case included.

Authority: who says the expected result is right.  A case may carry "authority":
  example  the result is printed in a published documentation page, and was copied from it;
  reading  our reading of a sentence of the published documentation;
  team     a rule of docs/DESIGN.md, a ruling, a company decision: only Gridless says so;
  file     the cached value of a file saved by a real spreadsheet.
A case without the field is sorted from its "source": "team" when it names only DESIGN, a ruling,
a decision or INTERFACE; otherwise "documentation, unsorted" (example or reading, nobody has said which).
The score is always printed split by authority: a pass on a "team" case shows that the engine agrees with us.

Usage:  python tests/run_corpus.py [--quiet] [--scoreboard corpus/SCOREBOARD.md] [family ...]
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
LABEL = "formula cases give the documented result"


def load_cases(families=None):
    cases, problems, seen = [], [], set()
    for path in sorted(glob.glob(os.path.join(ROOT, "corpus", "*.jsonl"))):
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                if not line.strip():
                    problems.append("%s:%d blank line" % (name, n))
                    continue
                try:
                    c = json.loads(line)
                except ValueError as e:
                    problems.append("%s:%d not JSON: %s" % (name, n, e))
                    continue
                missing = [k for k in ("id", "formula", "expect", "source", "family") if k not in c]
                if missing or not str(c.get("formula", "")).startswith("=") or not c.get("source"):
                    problems.append("%s:%d bad case (missing %s)" % (name, n, ", ".join(missing) or "= or source"))
                    continue
                if c["id"] in seen:
                    problems.append("%s:%d duplicate id %s" % (name, n, c["id"]))
                    continue
                seen.add(c["id"])
                if families and c["family"] not in families:
                    continue
                cases.append(c)
    return cases, problems


AUTHORITIES = [
    ("example", "result copied from a published documentation page"),
    ("reading", "our reading of the published documentation"),
    ("documentation, unsorted", "cites documentation; example or reading, not sorted yet"),
    ("team", "only Gridless says so: DESIGN.md, rulings, decisions"),
    ("file", "cached value of a file saved by a real spreadsheet"),
]
TEAM_MARKS = ("DESIGN", "Ruling by", "Company decision", "INTERFACE")


def authority(c):
    a = c.get("authority")
    if a in ("example", "reading", "team", "file"):
        return a
    s = c.get("source", "")
    if "documentation" not in s.lower() and any(m in s for m in TEAM_MARKS):
        return "team"
    return "documentation, unsorted"


def by_authority(cases, results):
    """-> {authority: [passed, total]} with every authority present, so a zero stays visible."""
    out = {name: [0, 0] for name, _ in AUTHORITIES}
    for c, ok in zip(cases, results):
        a = out[authority(c)]
        a[1] += 1
        a[0] += 1 if ok else 0
    return out


def run_all(families=None):
    """For tools: -> (passed, total, {authority: [passed, total]})."""
    cases, _ = load_cases(families)
    results = [False if c.get("skip") else run_case(c)[0] for c in cases]
    return sum(results), len(cases), by_authority(cases, results)


def coverage(cases):
    """Which registered functions have no corpus case.  -> (registered_names, untested_sorted).

    A function is "tested" when its name is called (NAME( ) in any formula, step or cell text
    of the corpus.  An unimplemented function has no entry in REGISTRY, so it is not counted here.
    """
    import re
    try:
        from gridless.functions import REGISTRY
    except Exception:
        return set(), []
    blobs = []
    for c in cases:
        blobs.append(c.get("formula", "") or "")
        for v in (c.get("cells") or {}).values():
            if isinstance(v, str):
                blobs.append(v)
            elif isinstance(v, dict) and "text" in v:
                blobs.append(v["text"])
        for st in c.get("steps") or []:
            blobs.append(st.get("formula", "") or "")
    blob = "\n".join(blobs).upper()
    called = set(m.group(1) for m in re.finditer(r"([A-Z][A-Z0-9_.]*)\s*\(", blob))
    names = {name.upper() for name in REGISTRY}
    return names, sorted(names - called)


def write_report(path, cases, results, fails):
    """docs/CONFORMANCE.md: score and authority split per family, coverage, the failing ids."""
    fam = {}
    for c, ok in zip(cases, results):
        f = fam.setdefault(c["family"], {name: [0, 0] for name, _ in AUTHORITIES})
        a = f[authority(c)]
        a[1] += 1
        a[0] += 1 if ok else 0
    passed, total = sum(results), len(cases)
    names, untested = coverage(cases)
    lines = []
    lines.append("# Gridless conformance report\n")
    lines.append("Written by `python tests/run_corpus.py --report`. Every number below was obtained by "
                 "running `corpus/*.jsonl` through the engine on the machine that built this file. "
                 "Nobody here has run Excel: the expected results come from the published documentation "
                 "and from `docs/DESIGN.md`. **`file` authority is 0** -- not one case has been checked "
                 "against a value saved by a real spreadsheet. See `corpus/AUTHORITY.md` for what each "
                 "authority means.\n")
    lines.append("## Score by family\n")
    lines.append("Each cell is the number of cases of that authority in the family "
                 "(`example` copied from a page, `reading` our reading of a page, `team` a rule only we "
                 "wrote, `file` saved by a real spreadsheet).\n")
    lines.append("| Family | Pass | Cases | % | example | reading | team | file |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for name in sorted(fam):
        f = fam[name]
        p = sum(f[a][0] for a, _ in AUTHORITIES)
        t = sum(f[a][1] for a, _ in AUTHORITIES)
        lines.append("| %s | %d | %d | %d%% | %d | %d | %d | %d |" % (
            name, p, t, 100 * p // t if t else 0,
            f["example"][1], f["reading"][1] + f["documentation, unsorted"][1], f["team"][1], f["file"][1]))
    auth = by_authority(cases, results)
    lines.append("| **all** | **%d** | **%d** | **%d%%** | **%d** | **%d** | **%d** | **%d** |\n" % (
        passed, total, 100 * passed // total if total else 0,
        auth["example"][1], auth["reading"][1] + auth["documentation, unsorted"][1],
        auth["team"][1], auth["file"][1]))
    lines.append("**%d of %d %s.**\n" % (passed, total, LABEL))
    lines.append("## Function coverage\n")
    if names:
        tested = len(names) - len(untested)
        lines.append("%d of %d registered functions have at least one corpus case." % (tested, len(names)))
        if untested:
            lines.append("\nNo case yet (a blank in the exam, not a failure):\n")
            lines.append(", ".join(untested) + "\n")
        else:
            lines.append(" None is left untested.\n")
    else:
        lines.append("The engine could not be imported, so coverage is unknown.\n")
    lines.append("## Failing cases\n")
    if fails:
        lines.append("| Id | Formula | Expected | Got |")
        lines.append("|---|---|---|---|")
        for fid, formula, exp, got in fails:
            lines.append("| %s | `%s` | %s | %s |" % (fid, formula.replace("|", "\\|"),
                                                       str(exp).replace("|", "\\|"), str(got).replace("|", "\\|")))
        lines.append("")
    else:
        lines.append("None: every case gives the documented result.\n")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def show(v):
    """A short text for a value of the engine or of the corpus."""
    if isinstance(v, dict):
        if "error" in v:
            return v["error"]
        if "circular" in v:
            return "CircularReference"
    if v is None:
        return "blank"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return repr(float(v))
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    code = getattr(v, "code", None)
    if isinstance(code, str):
        return code
    return repr(v)


def set_cell(wb, addr, v):
    """JSON value of a case -> Workbook.set."""
    if isinstance(v, dict) and "error" in v:
        from gridless import ErrorValue
        wb.set(addr, ErrorValue.of(v["error"]))
    elif isinstance(v, dict) and "text" in v:
        wb.set(addr, v["text"], text=True)  # text that begins with "=" stays text
    elif isinstance(v, int) and not isinstance(v, bool):
        wb.set(addr, float(v))
    else:
        wb.set(addr, v)


def matches(expect, got, tol=None):
    if isinstance(expect, dict):
        if "error" in expect:
            return getattr(got, "code", None) == expect["error"]
        return False
    if expect is None:
        return got is None or repr(got) == "BLANK"
    if isinstance(expect, bool):
        return isinstance(got, bool) and got == expect
    if isinstance(expect, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return False
        e, g = float(expect), float(got)
        if g != g:
            return False
        if tol is not None:
            return abs(e - g) <= tol
        return abs(e - g) <= max(1e-9 * max(abs(e), abs(g)), 1e-12)
    if isinstance(expect, str):
        return isinstance(got, str) and got == expect
    return False


def check(wb, formula, expect, tol, at=None):
    """-> (ok, text of what we got).  With `at` (an address), the formula is put in that cell and
    the cell's value is read: what a spill or a blocked spill needs, since it depends on the cell."""
    from gridless import CircularReference
    want_cycle = isinstance(expect, dict) and "circular" in expect
    try:
        if at:
            wb.set(at, formula)
            got = wb.get(at)
        else:
            got = wb.evaluate(formula)
    except CircularReference as e:
        return want_cycle, "CircularReference(%s)" % e
    except RecursionError:
        return False, "crash: RecursionError"
    except Exception as e:  # a crash of the engine is a failed case
        return False, "crash: %s: %s" % (type(e).__name__, str(e)[:80])
    if want_cycle:
        return False, show(got)
    return matches(expect, got, tol), show(got)


def run_case(c):
    """-> (ok, expected text, got text)"""
    try:
        from gridless import Workbook
    except Exception as e:
        return False, show(c["expect"]), "engine not importable: %s: %s" % (type(e).__name__, str(e)[:80])
    try:
        wb = Workbook()
        for addr, v in (c.get("cells") or {}).items():
            set_cell(wb, addr, v)
        for name, target in (c.get("names") or {}).items():
            wb.define(name, target)
    except Exception as e:
        return False, show(c["expect"]), "crash in set: %s: %s" % (type(e).__name__, str(e)[:80])
    ok, got = check(wb, c["formula"], c["expect"], c.get("tol"), c.get("at"))
    if not ok:
        return False, show(c["expect"]), got
    for i, st in enumerate(c.get("steps") or [], 1):
        try:
            for addr, v in st["set"].items():
                set_cell(wb, addr, v)
        except Exception as e:
            return False, "step %d: %s" % (i, show(st["expect"])), "crash in set: %s: %s" % (type(e).__name__, str(e)[:80])
        ok, got = check(wb, c["formula"], st["expect"], c.get("tol"), c.get("at"))
        if not ok:
            return False, "step %d: %s" % (i, show(st["expect"])), got
    return True, "", ""


def main(argv):
    quiet = "--quiet" in argv
    board = None
    report = None
    args = [a for a in argv if a != "--quiet"]
    if "--scoreboard" in args:
        i = args.index("--scoreboard")
        board = args[i + 1]
        del args[i:i + 2]
    if "--report" in args:
        i = args.index("--report")
        # an explicit path may follow (it holds a "/"); otherwise write the default
        if i + 1 < len(args) and "/" in args[i + 1]:
            report = args[i + 1]
            del args[i:i + 2]
        else:
            report = os.path.join(ROOT, "docs", "CONFORMANCE.md")
            del args[i:i + 1]
    cases, problems = load_cases(set(args) or None)
    for p in problems:
        print("CORPUS PROBLEM | " + p)
    fam, passed, skipped, results, fails = {}, 0, 0, [], []
    for c in cases:
        f = fam.setdefault(c["family"], [0, 0])
        f[1] += 1
        if c.get("skip"):
            skipped += 1
            if not quiet:
                print("%s | %s | waiting for %s" % (c["id"], c["formula"], c["skip"]))
            results.append(False)
            fails.append((c["id"], c["formula"], show(c["expect"]), "waiting for " + c["skip"]))
            continue
        ok, exp, got = run_case(c)
        results.append(ok)
        if ok:
            passed += 1
            f[0] += 1
        else:
            fails.append((c["id"], c["formula"], exp, got))
            if not quiet:
                print("%s | %s | expected %s | got %s" % (c["id"], c["formula"], exp, got))
    print()
    for name in sorted(fam):
        print("%-12s %4d of %4d" % (name, fam[name][0], fam[name][1]))
    if skipped:
        print("%d case(s) wait for a task: they count in the total, not in the result" % skipped)
    auth = by_authority(cases, results)
    print()
    print("Who says the expected result is right:")
    for name, what in AUTHORITIES:
        print("%-24s %4d of %4d   %s" % (name, auth[name][0], auth[name][1], what))
    last = "%d of %d %s" % (passed, len(cases), LABEL)
    if board:
        with open(board, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# Corpus scoreboard\n\nWritten by `python tests/run_corpus.py --scoreboard corpus/SCOREBOARD.md`.\n"
                     "Every number below was obtained by running the corpus through the engine. Nobody here has run Excel:\n"
                     "the expected results come from the published documentation and from docs/DESIGN.md.\n"
                     "A function that is not implemented yet counts as a failed case.\n\n")
            fh.write("| Family | Give the documented result | Cases | |\n|---|---:|---:|---:|\n")
            for name in sorted(fam):
                p, t = fam[name]
                fh.write("| %s | %d | %d | %d%% |\n" % (name, p, t, 100 * p // t if t else 0))
            fh.write("| **all** | **%d** | **%d** | **%d%%** |\n\n" % (passed, len(cases), 100 * passed // len(cases) if cases else 0))
            fh.write("**%s**\n" % last)
    if report:
        write_report(report, cases, results, fails)
        print("wrote %s" % report)
    print(last)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
