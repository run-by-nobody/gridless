"""Database functions: DSUM, DCOUNT, DCOUNTA, DAVERAGE, DMAX, DMIN, DGET.

    DSUM(database, field, criteria)

database: a range whose first row is the headers of the fields.
field:    a header (text, not case sensitive) or its column number from 1.
criteria: a range whose first row names fields, then one row per set of
          criteria. Cells in one row must all hold (AND), rows are alternatives
          (OR), a blank cell is no condition. A criteria range with only its
          header row takes every record.

Our rules (not copied from a page): a field that is not in the database, or a
criteria header that is not, is #VALUE!. DGET with no record is #VALUE!, with
more than one is #NUM!. DMAX and DMIN with no record give 0, as the pages say.
"""
from gridless.functions import register
from gridless.values import BLANK, VALUE, NUM, DIV0, ErrorValue, is_error
from gridless.functions._util import grid, is_num, scalar
from gridless.functions import _criteria

F = "database"


def _field(field, headers):
    f = scalar(field)
    if is_error(f):
        return f
    if is_num(f):
        k = int(f)
        return k - 1 if 1 <= k <= len(headers) else VALUE
    if isinstance(f, str):
        low = f.lower()
        for i, h in enumerate(headers):
            if isinstance(h, str) and h.lower() == low:
                return i
    return VALUE


def _records(database, field, criteria):
    """(index of the field column, the matching records) or an error."""
    db = grid(database)
    if not db or not db[0]:
        return VALUE
    headers = db[0]
    fi = _field(field, headers)
    if isinstance(fi, ErrorValue):
        return fi
    cr = grid(criteria)
    if not cr:
        return VALUE
    cols = []                                  # (column in criteria, column in db)
    for j, h in enumerate(cr[0]):
        if h is BLANK:
            continue
        found = None
        if isinstance(h, str):
            for i, dh in enumerate(headers):
                if isinstance(dh, str) and dh.lower() == h.lower():
                    found = i
                    break
        if found is None:
            return VALUE
        cols.append((j, found))
    rows = []                                  # each criteria row: its conditions
    for row in cr[1:]:
        rows.append([(dbi, _criteria.make(row[j])) for j, dbi in cols
                     if row[j] is not BLANK])
    hits = []
    for rec in db[1:]:
        if not rows or any(all(p(rec[i]) for i, p in conds) for conds in rows):
            hits.append(rec)
    return fi, hits


def _values(database, field, criteria):
    got = _records(database, field, criteria)
    if isinstance(got, ErrorValue):
        return got
    fi, hits = got
    return [rec[fi] for rec in hits]


def _numbers(vals):
    """The numbers of a field; the first error among them is returned."""
    out = []
    for v in vals:
        if is_error(v):
            return v
        if is_num(v):
            out.append(float(v))
    return out


@register("DSUM", family=F, min_args=3, max_args=3, refs=True)
def dsum(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    nums = _numbers(vals)
    return nums if is_error(nums) else float(sum(nums))


@register("DCOUNT", family=F, min_args=3, max_args=3, refs=True)
def dcount(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    nums = _numbers(vals)
    return nums if is_error(nums) else float(len(nums))


@register("DCOUNTA", family=F, min_args=3, max_args=3, refs=True)
def dcounta(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    return float(sum(1 for v in vals if v is not BLANK))


@register("DAVERAGE", family=F, min_args=3, max_args=3, refs=True)
def daverage(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    nums = _numbers(vals)
    if is_error(nums):
        return nums
    return DIV0 if not nums else sum(nums) / len(nums)


@register("DMAX", family=F, min_args=3, max_args=3, refs=True)
def dmax(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    nums = _numbers(vals)
    return nums if is_error(nums) else (max(nums) if nums else 0.0)


@register("DMIN", family=F, min_args=3, max_args=3, refs=True)
def dmin(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    nums = _numbers(vals)
    return nums if is_error(nums) else (min(nums) if nums else 0.0)


@register("DGET", family=F, min_args=3, max_args=3, refs=True)
def dget(database, field, criteria):
    vals = _values(database, field, criteria)
    if isinstance(vals, ErrorValue):
        return vals
    if not vals:
        return VALUE
    if len(vals) > 1:
        return NUM
    v = vals[0]
    return 0.0 if v is BLANK else v
