"""The function registry (contract 2 of team/INTERFACE.md).

    from gridless.functions import register
    from gridless.values import to_number, is_error, NUM

    @register("SQRT", family="math", min_args=1, max_args=1)
    def sqrt_(x):
        x = to_number(x)
        if is_error(x):
            return x
        return NUM if x < 0 else math.sqrt(x)

What the evaluator does with each flag:
  (none)        arguments arrive evaluated and not flattened; a scalar error
                among them is returned without calling you (leftmost first)
  errors=True   you receive error scalars too (ISERROR, IFNA, TYPE...)
  lazy=True     you receive zero-argument callables; call only those you need.
                Each returns what a normal argument would be (errors included)
                and computes once however often you call it.
  refs=True     a single reference (A1) arrives as a 1x1 RangeValue, not a scalar
  volatile=True the cell is computed again at every get (NOW, RAND)
  ctx=True      your first argument is a gridless.evaluator.Context
                (.workbook, .sheet, .row, .col, .value(), .range(), .formula())
  addr=True     a reference argument (A1, A1:B7, A:A) arrives as a RangeValue that
                carries only its address (.sheet .row .col .nrows .ncols, no value):
                the cells are NOT read and are NOT precedents, so =ROW(A1) in A1 is
                no loop.  addr=1 does it for the first argument only (OFFSET).
  arrays=...    which arguments take a whole array (docs/ARRAYS.md A3): True for all,
                or a tuple of 0-based indexes.  Not given: refs/addr functions take
                arrays everywhere, other functions take scalars, and an array given
                to a scalar argument calls you once per element (lifting).
                The built-in functions are listed in gridless/arrays.py ARRAY_PARAMS.
"""
import importlib

FAMILIES = ("math", "text", "logical", "lookup", "datetime", "statistics",
            "financial", "information", "engineering", "database")

REGISTRY = {}


class FunctionSpec(object):
    __slots__ = ("name", "family", "fn", "min_args", "max_args", "lazy", "errors", "volatile", "refs", "ctx", "addr", "arrays")

    def __init__(self, name, family, fn, min_args, max_args, lazy, errors, volatile, refs, ctx, addr=0, arrays=None):
        self.name = name
        self.family = family
        self.fn = fn
        self.min_args = min_args
        self.max_args = max_args
        self.lazy = lazy
        self.errors = errors or lazy      # a lazy function sees errors by nature
        self.volatile = volatile
        self.refs = refs
        self.ctx = ctx
        self.addr = addr                  # how many leading arguments are address-only
        self.arrays = arrays              # None, "all" or a set of indexes (docs/ARRAYS.md)

    def __repr__(self):
        return "FunctionSpec(%s, %s)" % (self.name, self.family)


def register(*names, **options):
    """Decorator.  register("STDEV.S", "STDEV", family="statistics", min_args=1)
    registers both names.  Options: family (required), min_args=0, max_args=None,
    lazy, errors, volatile, refs, ctx, addr (all False), arrays=None, replace=False."""
    family = options.pop("family", None)
    min_args = options.pop("min_args", 0)
    max_args = options.pop("max_args", None)
    lazy = options.pop("lazy", False)
    errors = options.pop("errors", False)
    volatile = options.pop("volatile", False)
    refs = options.pop("refs", False)
    ctx = options.pop("ctx", False)
    addr = options.pop("addr", False)
    addr = (1 << 30) if addr is True else int(addr or 0)
    arrays = options.pop("arrays", None)
    if arrays is True:
        arrays = "all"
    elif arrays is not None:
        arrays = set(arrays)
    replace = options.pop("replace", False)
    if options:
        raise TypeError("register: unknown option(s) %s" % ", ".join(sorted(options)))
    if not names or not all(isinstance(n, str) and n for n in names):
        raise TypeError("register: give at least one name, as text")
    if family not in FAMILIES:
        raise ValueError("register(%s): family must be one of %s" % (names[0], " ".join(FAMILIES)))
    if max_args is not None and max_args < min_args:
        raise ValueError("register(%s): max_args < min_args" % names[0])

    def decorate(fn):
        for n in names:
            key = n.upper()
            if key in REGISTRY and not replace:
                raise ValueError("function %s is already registered (by %s)" % (key, REGISTRY[key].fn.__module__))
            REGISTRY[key] = FunctionSpec(key, family, fn, min_args, max_args, lazy, errors, volatile, refs, ctx, addr, arrays)
        return fn
    return decorate


def find_function(name):
    """The FunctionSpec of a name (case ignored), or None.
    (Not called lookup: the family module lookup.py takes that name in this package.)"""
    return REGISTRY.get(name.upper())


def _load_families():
    # A family module that is not written yet is simply absent; a module that
    # exists and fails to import is a bug and must be seen.
    for fam in FAMILIES + ("dynamic",):      # dynamic: functions answering arrays
        modname = __name__ + "." + fam
        try:
            importlib.import_module(modname)
        except ImportError as e:
            if getattr(e, "name", None) != modname:
                raise


_load_families()
