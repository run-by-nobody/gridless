"""Tokens -> tree.  Precedence, highest first (decision dc_a2d1298b7b99):

    range (:)   unary - +   percent (%)   ^   * /   + -   &   = <> < <= > >=

so -2^2 = 4 and 2^3^2 = 64 (^ groups left to right).  A sign may follow any
binary operator: 2^-1, 3*-2, 1--1.

A node is a plain tuple, first item its kind:
  ("num", 1.0)  ("str", "a")  ("bool", True)  ("err", NA)  ("name", "foo")
  ("ref", sheet_or_None, (row, col, abs_row, abs_col))
  ("range", sheet_or_None, corner, corner)   a corner is (row, col, abs_row, abs_col);
        row is None for whole columns (A:C), col is None for whole rows (1:3)
  ("span", sheet_or_None, corner, call)      A1:INDEX(...): from a cell to the reference
        a function answers, known only when the formula is evaluated
  ("un", "-", x)  ("pct", x)  ("bin", op, left, right)
  ("call", "NAME", [args])  ("missing",) for an empty argument: IF(A1,,2)
  ("array", RangeValue)   {1,2;3,4}
"""
from .refs import index_to_col, quote_sheet
from .tokenizer import tokenize
from .values import FormulaSyntaxError, RangeValue, number_to_text

_CMP = ("=", "<>", "<", "<=", ">", ">=")
_CACHE = {}


def parse(text):
    """Parse a formula ('=A1+1' or 'A1+1') to its tree.  Raises FormulaSyntaxError."""
    tree = _CACHE.get(text)
    if tree is None:
        tree = _Parser(tokenize(text)).parse()
        if len(_CACHE) > 20000:
            _CACHE.clear()
        _CACHE[text] = tree
    return tree


class _Parser(object):
    def __init__(self, toks):
        self.toks = toks
        self.i = 0

    def peek(self):
        return self.toks[self.i]

    def next(self):
        t = self.toks[self.i]
        if t[0] != "END":
            self.i += 1
        return t

    def is_op(self, *ops):
        t = self.toks[self.i]
        return t[0] == "OP" and t[1] in ops

    def expect(self, kind):
        t = self.next()
        if t[0] != kind:
            raise FormulaSyntaxError("expected %s, found %s" % (kind, t[1] if t[1] is not None else "the end"), t[2])
        return t

    def parse(self):
        if self.peek()[0] == "END":
            raise FormulaSyntaxError("empty formula", 0)
        node = self.compare()
        t = self.peek()
        if t[0] != "END":
            raise FormulaSyntaxError("unexpected %r" % (t[1],), t[2])
        return node

    def _left(self, sub, ops):
        node = sub()
        while self.is_op(*ops):
            op = self.next()[1]
            node = ("bin", op, node, sub())
        return node

    def compare(self):
        return self._left(self.concat, _CMP)

    def concat(self):
        return self._left(self.additive, ("&",))

    def additive(self):
        return self._left(self.term, ("+", "-"))

    def term(self):
        return self._left(self.power, ("*", "/"))

    def power(self):
        return self._left(self.percent, ("^",))

    def percent(self):
        node = self.unary()
        while self.is_op("%"):
            self.next()
            node = ("pct", node)
        return node

    def unary(self):
        if self.is_op("-", "+"):
            op = self.next()[1]
            return ("un", op, self.unary())
        return self.primary()

    def primary(self):
        t = self.next()
        kind = t[0]
        if kind == "NUM":
            return ("num", t[1])
        if kind == "STR":
            return ("str", t[1])
        if kind == "BOOL":
            return ("bool", t[1])
        if kind == "ERR":
            return ("err", t[1])
        if kind == "SHEET":
            nxt = self.peek()
            if nxt[0] == "ERR":          # Sheet1!#REF!
                self.next()
                return ("err", nxt[1])
            if nxt[0] not in ("CELL", "COLS", "ROWS"):
                raise FormulaSyntaxError("a reference must follow %s!" % t[1], nxt[2])
            return self.reference(self.next(), t[1])
        if kind in ("CELL", "COLS", "ROWS"):
            return self.reference(t, None)
        if kind == "FUNC":
            args = []
            if self.peek()[0] == "RP":
                self.next()
                return ("call", t[1], args)
            while True:
                if self.peek()[0] in ("COMMA", "RP"):
                    args.append(("missing",))
                else:
                    args.append(self.compare())
                sep = self.next()
                if sep[0] == "RP":
                    break
                if sep[0] != "COMMA":
                    raise FormulaSyntaxError("expected , or ) in %s(" % t[1], sep[2])
            return ("call", t[1], args)
        if kind == "LP":
            node = self.compare()
            self.expect("RP")
            return node
        if kind == "LB":
            return self.array(t)
        if kind == "NAME":
            return ("name", t[1])
        raise FormulaSyntaxError("unexpected %s" % (repr(t[1]) if t[1] is not None else "end of formula"), t[2])

    def reference(self, t, sheet):
        if t[0] == "COLS":
            (c1, a1), (c2, a2) = t[1]
            return ("range", sheet, (None, c1, False, a1), (None, c2, False, a2))
        if t[0] == "ROWS":
            (r1, a1), (r2, a2) = t[1]
            return ("range", sheet, (r1, None, a1, False), (r2, None, a2, False))
        if self.is_op(":"):
            self.next()
            nxt = self.peek()
            if nxt[0] == "SHEET":       # Sheet1!A1:Sheet1!B2
                self.next()
                if nxt[1].lower() != (sheet or "").lower():
                    raise FormulaSyntaxError("a range cannot span two sheets", nxt[2])
                nxt = self.peek()
            if nxt[0] == "ERR":
                self.next()
                return ("err", nxt[1])
            if nxt[0] == "FUNC":        # A1:INDEX(A:A,3): the end is what a function answers
                return ("span", sheet, t[1], self.primary())
            end = self.expect("CELL")
            return ("range", sheet, t[1], end[1])
        return ("ref", sheet, t[1])

    def array(self, start):
        rows, row = [], []
        while True:
            t = self.next()
            sign = 1.0
            if t[0] == "OP" and t[1] in ("+", "-"):
                sign = -1.0 if t[1] == "-" else 1.0
                t = self.next()
                if t[0] != "NUM":
                    raise FormulaSyntaxError("a sign must precede a number in an array", t[2])
            if t[0] == "NUM":
                row.append(sign * t[1])
            elif t[0] in ("STR", "BOOL", "ERR"):
                row.append(t[1])
            else:
                raise FormulaSyntaxError("only constants are allowed in an array", t[2])
            sep = self.next()
            if sep[0] == "COMMA":
                continue
            rows.append(row)
            row = []
            if sep[0] == "SEMI":
                continue
            if sep[0] == "RB":
                break
            raise FormulaSyntaxError("expected , ; or } in an array", sep[2])
        if len(set(len(r) for r in rows)) != 1:
            raise FormulaSyntaxError("the rows of an array must have the same length", start[2])
        return ("array", RangeValue(rows))


# -- writing a tree back as text ($ kept, so a formula comes back unchanged) --

_LEVEL = {"=": 1, "<>": 1, "<": 1, "<=": 1, ">": 1, ">=": 1, "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5}


def _corner(c):
    row, col, ar, ac = c
    s = ""
    if col is not None:
        s += ("$" if ac else "") + index_to_col(col)
    if row is not None:
        s += ("$" if ar else "") + str(row)
    return s


def _const(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, str):
        return '"' + v.replace('"', '""') + '"'
    if isinstance(v, float):
        return number_to_text(v)
    return str(v)


def _fmt(node, level):
    kind = node[0]
    if kind in ("num", "str", "bool", "err"):
        return _const(node[1])
    if kind == "name":
        return node[1]
    if kind == "missing":
        return ""
    if kind == "ref":
        return (quote_sheet(node[1]) + "!" if node[1] else "") + _corner(node[2])
    if kind == "range":
        return (quote_sheet(node[1]) + "!" if node[1] else "") + _corner(node[2]) + ":" + _corner(node[3])
    if kind == "span":
        return (quote_sheet(node[1]) + "!" if node[1] else "") + _corner(node[2]) + ":" + _fmt(node[3], 0)
    if kind == "call":
        return node[1] + "(" + ",".join(_fmt(a, 0) for a in node[2]) + ")"
    if kind == "array":
        return "{" + ";".join(",".join(_const(v) for v in r) for r in node[1].rows) + "}"
    if kind == "un":
        return node[1] + _fmt(node[2], 7)
    if kind == "pct":
        return _fmt(node[1], 6) + "%"
    lv = _LEVEL[node[1]]
    s = _fmt(node[2], lv) + node[1] + _fmt(node[3], lv + 1)
    return "(" + s + ")" if lv < level else s


def to_formula(tree):
    """The text of a tree, with its leading '='."""
    return "=" + _fmt(tree, 0)
