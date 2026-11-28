"""Server-side functions: distinct() and the orderBy family (ERDDAP's TableWriterOrderBy*)."""
from __future__ import annotations

import numpy as np

from .model import FLOAT_TYPES, INT_TYPES, Attr, Column, ResultTable
from .query import Function, order_by_key, parse_interval


def apply_functions(table: ResultTable, functions: list[Function]) -> ResultTable:
    for f in functions:
        if table.nrows == 0:
            break
        if f.name == "distinct":
            table = _distinct(table)
        elif f.name == "units":
            continue  # units are passed through unchanged (see docs/COMPATIBILITY.md)
        else:
            table = _ORDER_BY[f.name](table, f.args)
    return table


# ---------------------------------------------------------------- sort keys


def _plain_keys(col: Column) -> list[np.ndarray]:
    """Arrays for np.lexsort, most significant first.  Missing values sort last."""
    if col.is_string:
        vals = col.values
        lower = np.array([s.lower() for s in vals], dtype=object)
        return [lower, vals]
    if col.dtype in INT_TYPES:
        v = col.values.copy()
        v[col.mask] = np.iinfo(v.dtype).max
        return [v]
    return [col.as_float()]


def _rounded(col: Column, interval: str | None, nearest: bool = False) -> np.ndarray:
    """Group key for 'var/interval': floor (or nearest) multiple of the interval."""
    x = col.as_float()
    num, off, cal = parse_interval(interval, col.is_time)
    if cal:  # calendar months / years
        with np.errstate(invalid="ignore"):
            dt = np.where(np.isfinite(x), x, 0).astype("int64").astype("datetime64[s]")
        months = dt.astype("datetime64[M]").astype("int64").astype(np.float64)
        step = num * (12 if cal == "y" else 1)
        key = np.floor((months - off) / step) * step + off
        out = key.astype("int64").astype("datetime64[M]").astype("datetime64[s]").astype("int64")
        out = out.astype(np.float64)
        out[~np.isfinite(x)] = np.nan
        return out
    fn = np.rint if nearest else np.floor
    with np.errstate(invalid="ignore"):
        return fn((x - off) / num) * num + off


def _keys(table: ResultTable, args: list[str]) -> tuple[list[np.ndarray], list[Column], list]:
    """-> (lexsort arrays most-significant-first, key columns, per-key group arrays)."""
    arrays, cols, groups = [], [], []
    for a in args:
        name, interval = order_by_key(a)
        col = table.col(name)
        cols.append(col)
        if interval is not None and not col.is_string:
            r = _rounded(col, interval)
            arrays.append(r)
            groups.append(r)
        else:
            ks = _plain_keys(col)
            arrays.extend(ks)
            groups.append(ks[-1] if col.is_string else ks[0])
    return arrays, cols, groups


def _lexsort(arrays: list[np.ndarray], n: int) -> np.ndarray:
    if not arrays:
        return np.arange(n)
    return np.lexsort([_sortable(a) for a in reversed(arrays)])


def _sortable(a: np.ndarray) -> np.ndarray:
    if a.dtype == object:  # strings: rank them so lexsort gets a numeric array
        _, inv = np.unique(a.astype(str), return_inverse=True)
        return inv
    return a


def _group_starts(groups: list[np.ndarray], order: np.ndarray) -> np.ndarray:
    """Boolean array (in sorted order): True where a new group begins."""
    n = len(order)
    change = np.zeros(n, dtype=bool)
    if n:
        change[0] = True
    for g in groups:
        s = g[order]
        if s.dtype == object:
            diff = s[1:] != s[:-1]
        else:
            with np.errstate(invalid="ignore"):
                diff = ~((s[1:] == s[:-1]) | (_isnan(s[1:]) & _isnan(s[:-1])))
        change[1:] |= np.asarray(diff, dtype=bool)
    return change


def _isnan(a: np.ndarray) -> np.ndarray:
    return np.isnan(a) if a.dtype.kind == "f" else np.zeros(len(a), dtype=bool)


# ---------------------------------------------------------------- functions


def _distinct(table: ResultTable) -> ResultTable:
    arrays: list[np.ndarray] = []
    groups = []
    for col in table.columns:
        ks = _plain_keys(col)
        arrays.extend(ks)
        groups.append(ks[-1] if col.is_string else ks[0])
    order = _lexsort(arrays, table.nrows)
    starts = _group_starts(groups, order)
    return table.take(order[starts])


def _order_by(table: ResultTable, args: list[str]) -> ResultTable:
    arrays, _, _ = _keys(table, args)
    return table.take(_lexsort(arrays, table.nrows))


def _order_by_descending(table: ResultTable, args: list[str]) -> ResultTable:
    arrays, _, _ = _keys(table, args)
    n = table.nrows
    # stable descending: sort the reversed table ascending, then reverse
    rev = np.arange(n)[::-1]
    order = _lexsort([a[rev] for a in arrays], n)
    return table.take(rev[order][::-1])


def _drop_missing_last(table: ResultTable, args: list[str]) -> ResultTable:
    col = table.col(order_by_key(args[-1])[0])
    keep = ~col.mask
    return table.take(np.flatnonzero(keep)) if not keep.all() else table


def _extreme(table: ResultTable, args: list[str], which: str) -> ResultTable:
    table = _drop_missing_last(table, args)
    if table.nrows == 0:
        return table
    arrays, _, groups = _keys(table, args)
    order = _lexsort(arrays, table.nrows)
    starts = _group_starts(groups[:-1], order) if len(args) > 1 else _first_only(len(order))
    first = np.flatnonzero(starts)
    last = np.append(first[1:], len(order)) - 1
    if which == "min":
        pick = first
    elif which == "max":
        pick = last
    else:  # minmax: both rows of every group (a 1-row group yields that row twice)
        pick = np.column_stack([first, last]).ravel()
    return table.take(order[pick])


def _first_only(n: int) -> np.ndarray:
    s = np.zeros(n, dtype=bool)
    if n:
        s[0] = True
    return s


def _order_by_closest(table: ResultTable, args: list[str]) -> ResultTable:
    args = list(args)
    if order_by_key(args[-1])[1] is None and len(args) >= 2:  # legacy "a,time,2 hours"
        args = args[:-2] + [f"{args[-2]}/{args[-1].replace(' ', '')}"]
    table = _drop_missing_last(table, args)
    if table.nrows == 0:
        return table
    name, interval = order_by_key(args[-1])
    col = table.col(name)
    x = col.as_float()
    target = _rounded(col, interval, nearest=True)
    lead_arrays, _, lead_groups = _keys(table, args[:-1])
    dist = np.abs(x - target)
    order = _lexsort(lead_arrays + [target, dist, x], table.nrows)
    starts = _group_starts(lead_groups + [target], order)
    return table.take(order[starts])


def _order_by_limit(table: ResultTable, args: list[str]) -> ResultTable:
    limit = int(args[-1])
    keys = args[:-1]
    if not keys:
        return table.take(np.arange(min(limit, table.nrows)))
    arrays, _, groups = _keys(table, keys)
    order = _lexsort(arrays, table.nrows)
    starts = _group_starts(groups, order)
    gid = np.cumsum(starts) - 1
    first = np.flatnonzero(starts)
    rank = np.arange(len(order)) - first[gid]
    return table.take(order[rank < limit])


def _grouped(table: ResultTable, args: list[str]):
    arrays, cols, groups = _keys(table, args)
    order = _lexsort(arrays, table.nrows)
    starts = _group_starts(groups, order)
    first = np.flatnonzero(starts)
    gid = np.cumsum(starts) - 1
    return order, first, gid, cols, groups


def _key_columns(table, args, order, first, cols, groups, rounded_out: bool) -> dict[str, Column]:
    out = {}
    for a, col, g in zip(args, cols, groups):
        name, interval = order_by_key(a)
        taken = col.take(order[first])
        if rounded_out and interval is not None and not col.is_string:
            vals = g[order[first]]
            mask = ~np.isfinite(vals)
            if col.dtype in INT_TYPES:
                iv = np.where(mask, 0, vals).astype(col.values.dtype)
                iv[mask] = np.iinfo(iv.dtype).max
                taken = Column(col.name, col.dtype, iv, mask, col.attrs)
            else:
                taken = Column(col.name, col.dtype, vals.astype(col.values.dtype), mask, col.attrs)
        out[name] = taken
    return out


def _order_by_count(table: ResultTable, args: list[str]) -> ResultTable:
    order, first, gid, cols, groups = _grouped(table, args)
    keys = _key_columns(table, args, order, first, cols, groups, rounded_out=True)
    out = []
    for col in table.columns:
        if col.name in keys:
            out.append(keys[col.name])
            continue
        counts = np.add.reduceat((~col.mask[order]).astype(np.int32), first).astype(np.int32)
        attrs = {k: v for k, v in col.attrs.items() if k in ("long_name", "ioos_category")}
        attrs["units"] = Attr("String", ["count"])
        out.append(Column(col.name, "int", counts, np.zeros(len(counts), dtype=bool), attrs))
    return ResultTable(out, table.global_attrs)


def _aggregate(table: ResultTable, args: list[str], mean: bool) -> ResultTable:
    order, first, gid, cols, groups = _grouped(table, args)
    keys = _key_columns(table, args, order, first, cols, groups, rounded_out=True)
    ngroups = len(first)
    out = []
    for col in table.columns:
        if col.name in keys:
            out.append(keys[col.name])
            continue
        if col.is_string:
            # ERDDAP keeps a string only when it is constant within the group
            s = col.values[order]
            same = np.ones(ngroups, dtype=bool)
            if len(s) > 1:
                diff = (s[1:] != s[:-1]) & (gid[1:] == gid[:-1])
                np.logical_and.at(same, gid[1:][diff], False)
            vals = np.where(same, s[first], "").astype(object)
            out.append(Column(col.name, col.dtype, vals, np.array([v == "" for v in vals], bool),
                              col.attrs))
            continue
        x = col.as_float()[order]
        good = np.isfinite(x)
        sums = np.add.reduceat(np.where(good, x, 0.0), first)
        counts = np.add.reduceat(good.astype(np.int64), first)
        with np.errstate(invalid="ignore", divide="ignore"):
            vals = np.where(counts > 0, sums / counts if mean else sums, np.nan)
        attrs = {k: v for k, v in col.attrs.items()
                 if k not in ("_FillValue", "missing_value", "actual_range")}
        dtype = "double"
        if col.dtype == "float" or (col.dtype in FLOAT_TYPES and not mean):
            dtype = col.dtype if col.dtype in FLOAT_TYPES else "double"
        if col.is_time:
            dtype = "double"
        npv = vals.astype(np.float32 if dtype == "float" else np.float64)
        out.append(Column(col.name, dtype, npv, np.isnan(npv), attrs))
    return ResultTable(out, table.global_attrs)


_ORDER_BY = {
    "orderBy": _order_by,
    "orderByDescending": _order_by_descending,
    "orderByClosest": _order_by_closest,
    "orderByCount": _order_by_count,
    "orderByLimit": _order_by_limit,
    "orderByMax": lambda t, a: _extreme(t, a, "max"),
    "orderByMin": lambda t, a: _extreme(t, a, "min"),
    "orderByMinMax": lambda t, a: _extreme(t, a, "minmax"),
    "orderByMean": lambda t, a: _aggregate(t, a, mean=True),
    "orderBySum": lambda t, a: _aggregate(t, a, mean=False),
}
