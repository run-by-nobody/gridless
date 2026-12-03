"""Formula text -> tokens.  The tokenizer decides what every piece is; the
parser only arranges them.

A token is (kind, value, pos):
  NUM   float                      STR   str (doubled quotes already undone)
  BOOL  bool                       ERR   ErrorValue
  CELL  (row, col, abs_row, abs_col)        A1, $A$1, A$1, $A1
  COLS  ((col, abs), (col, abs))            A:C, $A:$C
  ROWS  ((row, abs), (row, abs))            1:3, $1:$3
  SHEET str   the name before '!'  FUNC  str  NAME upper-cased, '(' consumed
  NAME  str   a bare word that is nothing else (evaluates to #NAME?)
  OP    one of + - * / ^ & = <> < <= > >= % :
  LP RP COMMA LB RB SEMI           ( ) , { } ;
  END
"""
import re

from .refs import MAX_COL, MAX_ROW, col_to_index
from .values import ERRORS, REF, FormulaSyntaxError

_WS = re.compile(r"[ \t\r\n]+")
_NUM = re.compile(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ERR = re.compile(r"#(?:NULL!|DIV/0!|VALUE!|REF!|NAME\?|NUM!|N/A)", re.I)
_QSHEET = re.compile(r"'((?:[^']|'')+)'!")
_SHEET = re.compile(r"([A-Za-z_][A-Za-z0-9_.]*)!")
_CELL = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)(\d{1,7})(?![A-Za-z0-9_.(])")
_COLS = re.compile(r"(\$?)([A-Za-z]{1,3}):(\$?)([A-Za-z]{1,3})(?![A-Za-z0-9_.($])")
_ROWS = re.compile(r"(\$?)(\d{1,7}):(\$?)(\d{1,7})(?![A-Za-z0-9_.])")
_WORD = re.compile(r"[A-Za-z_\\][A-Za-z0-9_.]*")
_OPS2 = ("<>", "<=", ">=")
_OPS1 = "+-*/^&=<>%:"
_PUNCT = {"(": "LP", ")": "RP", ",": "COMMA", "{": "LB", "}": "RB", ";": "SEMI"}


def tokenize(text):
    """List of tokens for a formula.  A leading '=' is accepted and dropped."""
    toks = []
    i, n = 0, len(text)
    m = _WS.match(text, i)
    if m:
        i = m.end()
    if i < n and text[i] == "=":
        i += 1
    while i < n:
        ch = text[i]
        m = _WS.match(text, i)
        if m:
            i = m.end()
            continue
        if ch == '"':
            j, buf = i + 1, []
            while True:
                k = text.find('"', j)
                if k < 0:
                    raise FormulaSyntaxError("text without closing quote", i)
                buf.append(text[j:k])
                if k + 1 < n and text[k + 1] == '"':
                    buf.append('"')
                    j = k + 2
                    continue
                break
            toks.append(("STR", "".join(buf), i))
            i = k + 1
            continue
        if ch == "#":
            m = _ERR.match(text, i)
            if not m:
                raise FormulaSyntaxError("unknown error literal", i)
            toks.append(("ERR", ERRORS[m.group(0).upper()], i))
            i = m.end()
            continue
        if ch == "'":
            m = _QSHEET.match(text, i)
            if not m:
                raise FormulaSyntaxError("a quoted sheet name must end with '!", i)
            toks.append(("SHEET", m.group(1).replace("''", "'"), i))
            i = m.end()
            continue
        m = _SHEET.match(text, i)
        if m:
            toks.append(("SHEET", m.group(1), i))
            i = m.end()
            continue
        m = _COLS.match(text, i)
        if m:
            c1, c2 = col_to_index(m.group(2)), col_to_index(m.group(4))
            if c1 > MAX_COL or c2 > MAX_COL:
                toks.append(("NAME", m.group(0), i))
            else:
                toks.append(("COLS", ((c1, bool(m.group(1))), (c2, bool(m.group(3)))), i))
            i = m.end()
            continue
        m = _ROWS.match(text, i)
        if m:
            r1, r2 = int(m.group(2)), int(m.group(4))
            if not (1 <= r1 <= MAX_ROW and 1 <= r2 <= MAX_ROW):
                toks.append(("ERR", REF, i))
            else:
                toks.append(("ROWS", ((r1, bool(m.group(1))), (r2, bool(m.group(3)))), i))
            i = m.end()
            continue
        m = _CELL.match(text, i)
        if m:
            row, col = int(m.group(4)), col_to_index(m.group(2))
            if 1 <= row <= MAX_ROW and col <= MAX_COL:
                toks.append(("CELL", (row, col, bool(m.group(3)), bool(m.group(1))), i))
            else:
                # beyond the grid it is not a reference but a name nobody defined: #NAME?
                toks.append(("NAME", m.group(0), i))
            i = m.end()
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
            m = _NUM.match(text, i)
            toks.append(("NUM", float(m.group(0)), i))
            i = m.end()
            continue
        m = _WORD.match(text, i)
        if m:
            word, j = m.group(0), m.end()
            if j < n and text[j] == "(":
                toks.append(("FUNC", word.upper(), i))
                i = j + 1
                continue
            up = word.upper()
            if up == "TRUE" or up == "FALSE":
                toks.append(("BOOL", up == "TRUE", i))
            else:
                toks.append(("NAME", word, i))
            i = j
            continue
        if text[i:i + 2] in _OPS2:
            toks.append(("OP", text[i:i + 2], i))
            i += 2
            continue
        if ch in _OPS1:
            toks.append(("OP", ch, i))
            i += 1
            continue
        if ch in _PUNCT:
            toks.append((_PUNCT[ch], ch, i))
            i += 1
            continue
        raise FormulaSyntaxError("unexpected character %r" % ch, i)
    toks.append(("END", None, n))
    return toks
