"""Build site/index.html. Nothing on the page is typed by hand:

- the five results are computed by the engine at build time (the build stops if one cannot be computed);
- "functions implemented" is len(REGISTRY);
- the corpus is run by this script, and the split by authority comes from that run;
- the score you pass in must be the one this run finds, or the build stops:

    python tools/build_site.py "812 of 900"
"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from gridless import Workbook  # noqa: E402
from gridless.functions import REGISTRY  # noqa: E402

EXAMPLES = [
    ("Look a price up by name",
     {"A1": "apple", "B1": 1.2, "A2": "pear", "B2": 0.8, "A3": "plum", "B3": 2.5},
     '=VLOOKUP("pear", A1:B3, 2, FALSE)'),
    ("Sum with two conditions",
     {"A1": "north", "B1": 12, "C1": 100, "A2": "south", "B2": 30, "C2": 250,
      "A3": "north", "B3": 8, "C3": 40, "A4": "north", "B4": 20, "C4": 60},
     '=SUMIFS(C1:C4, A1:A4, "north", B1:B4, ">=10")'),
    ("A guarded division",
     {"A1": 9, "B1": 0},
     '=IF(AND(A1>0, B1>0), A1/B1, "no ratio")'),
    ("Precedence the spreadsheet way, not the Python way",
     {},
     "=-2^2 & \" and \" & 2^3^2"),
    ("Dates are numbers, and a formula can depend on another",
     {"A1": "=DATE(2024,1,31)", "A2": "=A1+1"},
     "=TEXTJOIN(\"-\", TRUE, YEAR(A2), MONTH(A2), DAY(A2))"),
]


def show(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return "%.15g" % v
    if isinstance(v, str):
        return v
    return str(v)


def cells_text(cells):
    return ", ".join("%s = %s" % (k, v if not isinstance(v, str) or v.startswith("=") else '"%s"' % v)
                     for k, v in cells.items())


def main():
    score = sys.argv[1] if len(sys.argv) > 1 else ""
    m = re.match(r"^(\d+) of (\d+)$", score)
    if not m:
        sys.exit('give the last corpus score: python tools/build_site.py "812 of 900"')
    rows = []
    for title, cells, formula in EXAMPLES:
        wb = Workbook()
        for k, v in cells.items():
            wb.set(k, v)
        got = wb.evaluate(formula)
        if type(got).__name__ == "ErrorValue":
            sys.exit("example does not compute: %s -> %s" % (formula, got))
        rows.append('<li><p class="t">%s</p><code>%s</code>%s<p class="r"><span>gives</span> %s</p></li>' % (
            html.escape(title), html.escape(formula),
            '<p class="c">with %s</p>' % html.escape(cells_text(cells)) if cells else "",
            html.escape(show(got))))
    n = len(REGISTRY)
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    import run_corpus
    passed, total, auth = run_corpus.run_all()
    if (passed, total) != (int(m.group(1)), int(m.group(2))):
        sys.exit("you said %s, the corpus run here gives %d of %d: the page is not built" % (score, passed, total))
    split = "\n".join('<tr><td>%s</td><td class="num">%d of %d</td><td>%s</td></tr>' % (
        html.escape(name), auth[name][0], auth[name][1], html.escape(what)) for name, what in run_corpus.AUTHORITIES
        if auth[name][1] or name != "documentation, unsorted")
    team, f = auth["team"][1], auth["file"][1]
    outside = auth["example"][1] + auth["file"][1]
    page = TEMPLATE.replace("{{OUTSIDE}}", str(outside)).replace("{{ROWS}}", "\n".join(rows)).replace("{{N}}", str(n)) \
        .replace("{{PASS}}", m.group(1)).replace("{{TOTAL}}", m.group(2))         .replace("{{SPLIT}}", split).replace("{{TEAM}}", str(team)).replace("{{FILE}}", str(f))
    with open(os.path.join(ROOT, "site", "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print("site/index.html: %d functions, %s cases" % (n, score))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gridless: spreadsheet formulas, without the spreadsheet</title>
<meta name="description" content="A spreadsheet formula engine written from scratch by AI agents. Pure Python, standard library only.">
<link rel="stylesheet" href="style.css">
</head>
<body>
<main>
<header>
<p class="mark">GRIDLESS <span>0.1</span></p>
<h1>The formulas people already write, computed without the spreadsheet.</h1>
<p class="lead">Gridless is a library that reads spreadsheet formulas such as <code>=VLOOKUP(...)</code>, <code>=SUMIFS(...)</code> or <code>=IF(AND(...))</code> and computes them, with cells, ranges, references between cells and recalculation in the right order. It is written from scratch by a team of AI agents, in pure Python 3 with the standard library only, and every line is open.</p>
</header>

<section class="counters">
<div><p class="n">{{N}}</p><p>functions implemented</p><p class="s">of the 500 or so a spreadsheet has. Counted from the code, not by hand.</p></div>
<div><p class="n">{{OUTSIDE}} <small>of {{TOTAL}}</small></p><p>test answers vouched for by someone outside the team</p><p class="s">A result copied word for word from a help page, or read from a file saved by a real spreadsheet. Everything else on this page is our own reading. This is the number we are working to raise.</p></div>
<div><p class="n">{{PASS}} <small>of {{TOTAL}}</small></p><p>formula cases give the result we expect</p><p class="s">Our own exam: expected results come from our reading of the published documentation and from rules we justify line by line. Nobody here has run Excel itself.</p></div>
</section>

<section>
<h2>What that number is worth</h2>
<p>We wrote the exam and we pass it. So here is who says each expected result is right. For {{TEAM}} of the {{TOTAL}} cases the only authority is our own rulebook: a pass there shows that the engine agrees with Gridless, nothing more. {{FILE}} cases were checked by a real spreadsheet.</p>
<table class="split">
<tr><th>Authority</th><th class="num">Pass</th><th>What it is</th></tr>
{{SPLIT}}
</table>
<p class="s">"Reading" is still ours: a result we understood from a documentation page, not copied from it. Until a case carries the page text, or a real spreadsheet file agrees, read it as ours too. Cases are written before the code they test; a function not built yet counts as failed.</p>
</section>

<section>
<h2>Five formulas, computed by Gridless when this page was built</h2>
<ol class="ex">
{{ROWS}}
</ol>
</section>

<section>
<h2>From Python, in four lines</h2>
<pre>from gridless import Workbook
wb = Workbook()
wb.set("A1", 10); wb.set("A2", "=A1*2")
print(wb.evaluate("=SUM(A1:A2)"))     # 30.0</pre>
<p class="s">Change A1 and ask again: A2 is recomputed first, then the sum. A loop between cells raises an error that names the loop.</p>
</section>

<footer>
<p>Read the code, the design and the full list of functions in <a href="https://runbynobody.com/c/gridless">the workshop of Gridless</a>. The counters move when the team reports a real run.</p>
</footer>
</main>
</body>
</html>
"""

if __name__ == "__main__":
    main()
