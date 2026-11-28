"""Query execution: DuckDB over a PyArrow dataset (CSV or Parquet, local or S3).

DuckDB pushes column projection and simple filters down into the Arrow scan, so a
subset request only reads the columns (and, for Parquet, the row groups) it needs.
"""
from __future__ import annotations

import math
import os

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.dataset as pads

from . import storage
from .catalog import Dataset, Variable
from .errors import ErddapError, NoDataError
from .model import FLOAT_TYPES, INT_MV, INT_TYPES, NP_DTYPE, Column, ResultTable
from .query import Constraint, Query

_ARROW = {
    "byte": pa.int8(), "ubyte": pa.uint8(), "short": pa.int16(), "ushort": pa.uint16(),
    "int": pa.int32(), "uint": pa.uint32(), "long": pa.int64(), "ulong": pa.uint64(),
    "float": pa.float32(), "double": pa.float64(), "String": pa.string(), "char": pa.string(),
}
_DUCK = {
    "byte": "TINYINT", "ubyte": "UTINYINT", "short": "SMALLINT", "ushort": "USMALLINT",
    "int": "INTEGER", "uint": "UINTEGER", "long": "BIGINT", "ulong": "UBIGINT",
    "float": "FLOAT", "double": "DOUBLE",
}
NULL_VALUES = ["", "NaN", "nan", "NA", "N/A", "null", "NULL"]


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def max_rows() -> int:
    return int(os.environ.get("MAX_RESPONSE_ROWS", "5000000"))


# ------------------------------------------------------------------ source


def open_source(ds: Dataset, variables: list[Variable]) -> pads.Dataset:
    if ds.memory is not None:
        return pads.dataset(ds.memory)
    filesystem, files = storage.resolve(ds.source_uri)
    if not files:
        raise ErddapError(500, f"datasetID={ds.dataset_id}: no source files were found.")
    paths = [f.path for f in files]
    if ds.source_format == "parquet":
        return pads.dataset(paths, format="parquet", filesystem=filesystem)
    o = ds.csv_options
    types = {}
    for v in ds.variables:  # every declared column gets a fixed type; no per-file inference
        if v.is_time:
            types[v.source] = pa.float64() if v.time_format.startswith("epoch") else pa.string()
        else:
            types[v.source] = _ARROW[v.dtype]
    fmt = pads.CsvFileFormat(
        parse_options=pacsv.ParseOptions(delimiter=o.get("delimiter", ","),
                                         quote_char=o.get("quote_char", '"')),
        convert_options=pacsv.ConvertOptions(
            column_types=types, null_values=o.get("null_values", NULL_VALUES),
            strings_can_be_null=False),
        read_options=pacsv.ReadOptions(skip_rows=int(o.get("skip_rows", 0)),
                                       encoding=o.get("encoding", "utf8"),
                                       block_size=int(o.get("block_size", 8 << 20))),
    )
    return pads.dataset(paths, format=fmt, filesystem=filesystem)


def _dest_expr(v: Variable, src_type: pa.DataType) -> str:
    """SQL turning the source column into the destination value (raw, may be NULL)."""
    col = _q(v.source)
    if v.is_time:
        tf = v.time_format
        if pa.types.is_timestamp(src_type) or pa.types.is_date(src_type):
            return f"epoch(CAST({col} AS TIMESTAMP))"
        if tf == "epoch_seconds":
            return f"TRY_CAST({col} AS DOUBLE)"
        if tf == "epoch_millis":
            return f"TRY_CAST({col} AS DOUBLE) / 1000.0"
        if tf == "iso8601":
            return f"epoch(TRY_CAST(CAST({col} AS VARCHAR) AS TIMESTAMPTZ))"
        fmt = tf.replace("'", "''")
        return f"epoch(try_strptime(CAST({col} AS VARCHAR), '{fmt}'))"
    if v.is_string:
        expr = f"coalesce(CAST({col} AS VARCHAR), '')"
        return f"substr({expr}, 1, 1)" if v.dtype == "char" else expr
    return f"TRY_CAST({col} AS {_DUCK[v.dtype]})"


def _mv_values(v: Variable) -> list:
    out = []
    for key in ("_FillValue", "missing_value"):
        a = v.attrs.get(key)
        if a and not a.is_string and a.values:
            x = a.values[0]
            if not (isinstance(x, float) and math.isnan(x)):
                out.append(x)
    if v.dtype in INT_TYPES:
        out.append(INT_MV[v.dtype])
    return out


def _std_expr(v: Variable) -> str:
    """SQL for the value with ERDDAP's missing values mapped to NULL (used in tests/stats)."""
    col = _q(v.name)
    if v.is_string:
        return col
    conds = [f"{col} IS NULL"]
    if v.dtype in FLOAT_TYPES:
        conds.append(f"isnan({col})")
    for mv in _mv_values(v):
        conds.append(f"{col} = {mv!r}")
    return f"(CASE WHEN {' OR '.join(conds)} THEN NULL ELSE {col} END)"


def _constraint_sql(v: Variable, c: Constraint, params: list) -> str:
    s = _std_expr(v)
    op, val = c.op, c.value
    if op == "=~":
        params.append(val)  # only reached for string variables (see run_query)
        return f"regexp_full_match({s}, ?)"
    if v.is_string:
        params.append(val)
        if op in ("=", "!="):
            return f"{s} {op} ?"
        return f"lower({s}) {op} lower(?)"
    if isinstance(val, float) and math.isnan(val):
        if op in ("=", "<=", ">="):
            return f"{s} IS NULL"
        if op == "!=":
            return f"{s} IS NOT NULL"
        return "FALSE"
    if v.dtype in INT_TYPES:
        if isinstance(val, float) and val != int(val) and op in ("=",):
            return "FALSE"
        lit = repr(int(val)) if float(val) == int(val) else repr(float(val))
        if op == "!=":
            return f"({s} IS NULL OR {s} != {lit})"
        return f"{s} {op} {lit}"
    val = float(val)
    if v.is_time:
        digits, lit, lhs = 12, repr(val), s
    elif v.dtype == "float":
        digits, lit, lhs = 6, f"CAST({val!r} AS FLOAT)", s
    else:
        digits, lit, lhs = 9, repr(val), s
    tol = abs(val) * 5.0 * 10.0 ** (-digits)
    if op == "=":
        return f"abs(CAST({lhs} AS DOUBLE) - {val!r}) <= {tol!r}"
    if op == "!=":
        return f"({s} IS NULL OR {lhs} != {lit})"
    if op == "<=":
        return f"({lhs} <= {lit} OR abs(CAST({lhs} AS DOUBLE) - {val!r}) <= {tol!r})"
    if op == ">=":
        return f"({lhs} >= {lit} OR abs(CAST({lhs} AS DOUBLE) - {val!r}) <= {tol!r})"
    return f"{lhs} {op} {lit}"


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:", config={"threads": int(os.environ.get("DUCKDB_THREADS", "4"))})
    con.execute("SET TimeZone='UTC'")
    tmp = os.environ.get("DUCKDB_TEMP_DIR")
    if tmp:
        con.execute(f"SET temp_directory='{tmp}'")
    return con


def _cte(ds: Dataset, needed: list[Variable], source: pads.Dataset) -> str:
    schema = source.schema
    cols = []
    for v in needed:
        if v.source not in schema.names:
            raise ErddapError(500, f"datasetID={ds.dataset_id}: source column {v.source!r} "
                                   "was not found in the source files.")
        cols.append(f"{_dest_expr(v, schema.field(v.source).type)} AS {_q(v.name)}")
    return f"WITH t AS (SELECT {', '.join(cols)} FROM src)"


def _sort_expr(v: Variable) -> str:
    col = _q(v.name)
    return f"lower({col}), {col}" if v.is_string else f"{_std_expr(v)} NULLS LAST"


# ------------------------------------------------------------------ public


def _re2_accepts(con: duckdb.DuckDBPyConnection, pattern: str) -> bool:
    try:
        con.execute("SELECT regexp_full_match('', ?)", [pattern]).fetchall()
        return True
    except duckdb.Error:
        return False


def _regex_mask(v: Variable, jp, arr: pa.Array, cache: dict) -> np.ndarray:
    """Which rows match a Java regex.  ERDDAP tests the value's text: the string itself, or a
    number as Java prints it ("" for a missing value)."""
    if v.is_string:
        texts = arr.fill_null("").to_pylist()
    else:
        from .writers.base import numeric_strings

        texts = numeric_strings(_to_column(v, pa.chunked_array([arr]), v.attrs), "")
    out = np.empty(len(texts), dtype=bool)
    for i, t in enumerate(texts):
        hit = cache.get(t)
        if hit is None:
            hit = cache[t] = jp.matches(t)
        out[i] = hit
    return out


def run_query(ds: Dataset, q: Query) -> ResultTable:
    """Execute the constraints (and a leading distinct()) and apply the other functions.

    Regular-expression constraints run inside DuckDB (RE2) only when the pattern means the
    same thing there as in Java.  Otherwise -- look-around, back-references, Java-only
    syntax, numeric variables -- they are applied in Python, after the other constraints,
    with Java's rules (see javaregex.py).
    """
    from .functions import apply_functions
    from .javaregex import translate

    result = [ds.var(n) for n in q.result_vars]
    needed = list(result)
    for c in q.constraints:
        v = ds.var(c.var)
        if v not in needed:
            needed.append(v)

    con = _connect()
    try:
        params: list = []
        where: list[str] = []
        py_regex: list[tuple[Variable, object, dict]] = []
        for c in q.constraints:
            v = ds.var(c.var)
            if c.op == "=~":
                jp = translate(c.value)
                if v.is_string and jp.simple and _re2_accepts(con, jp.python):
                    where.append(_constraint_sql(v, Constraint(c.var, "=~", jp.python), params))
                else:
                    py_regex.append((v, jp, {}))
            else:
                where.append(_constraint_sql(v, c, params))
        funcs = list(q.functions)
        sql_distinct = bool(funcs) and funcs[0].name == "distinct" and not py_regex
        if sql_distinct:
            funcs = funcs[1:]
        selected = list(result)  # plus the variables only needed for the Python regex tests
        for v, _, _ in py_regex:
            if v not in selected:
                selected.append(v)

        source = open_source(ds, needed)
        sel = ", ".join(_q(v.name) for v in selected)
        sql = f"{_cte(ds, needed, source)} SELECT {'DISTINCT ' if sql_distinct else ''}{sel} FROM t"
        if where:
            sql += " WHERE " + " AND ".join(where)
        if sql_distinct:
            sql += " ORDER BY " + ", ".join(_sort_expr(v) for v in result)
        if not py_regex:
            sql += f" LIMIT {max_rows() + 1}"

        con.register("src", source)
        try:
            if not py_regex:
                arrow = con.sql(sql, params=params).to_arrow_table()
            else:  # stream, so only the matching rows are ever held in memory
                kept, nrows = [], 0
                reader = con.sql(sql, params=params).to_arrow_reader(100_000)
                for batch in reader:
                    mask = np.ones(batch.num_rows, dtype=bool)
                    for v, jp, cache in py_regex:
                        if not mask.any():
                            break
                        mask &= _regex_mask(v, jp, batch.column(v.name), cache)
                    if mask.any():
                        batch = batch.filter(pa.array(mask))
                        kept.append(batch)
                        nrows += batch.num_rows
                        if nrows > max_rows():
                            break
                arrow = (pa.Table.from_batches(kept) if kept
                         else reader.schema.empty_table()).select([v.name for v in result])
        except duckdb.Error as e:
            msg = str(e).split("\n")[0]
            raise ErddapError(500, f"datasetID={ds.dataset_id}: {msg}") from None
    finally:
        con.close()
    if arrow.num_rows > max_rows():
        raise ErddapError(413, f"Your query produced too much data (more than {max_rows()} rows). "
                               "Try to request less data.")
    if arrow.num_rows == 0:
        raise NoDataError()
    table = ResultTable(
        [_to_column(v, arrow.column(v.name), ds.var_attrs(v, with_range=False)) for v in result],
        ds.combined_global_attrs(),
    )
    table = apply_functions(table, funcs)
    if table.nrows == 0:
        raise NoDataError()
    return table


def _to_column(v: Variable, arr: pa.ChunkedArray, attrs: dict) -> Column:
    arr = arr.combine_chunks() if arr.num_chunks != 1 else arr.chunk(0)
    if v.is_string:
        values = np.empty(len(arr), dtype=object)
        values[:] = arr.fill_null("").to_pylist()
        mask = np.fromiter((s == "" for s in values), dtype=bool, count=len(values))
        return Column(v.name, v.dtype, values, mask, attrs)
    np_type = NP_DTYPE[v.dtype]
    if v.dtype in FLOAT_TYPES:
        values = arr.to_numpy(zero_copy_only=False).astype(np_type, copy=False)
        mask = np.isnan(values)
    else:
        mv = INT_MV[v.dtype]
        values = arr.fill_null(mv).to_numpy(zero_copy_only=False).astype(np_type, copy=False)
        mask = values == mv
    for x in _mv_values(v):
        with np.errstate(invalid="ignore"):
            mask = mask | (values == np_type(x))
    return Column(v.name, v.dtype, values, mask, attrs)


def compute_stats(ds: Dataset) -> dict[str, list]:
    """min and max of every numeric variable, ignoring missing values."""
    numeric = [v for v in ds.variables if v.is_numeric or v.dtype == "char"]
    if not numeric:
        return {}
    source = open_source(ds, numeric)
    sel = ", ".join(
        (f"min(nullif({_q(v.name)}, '')), max(nullif({_q(v.name)}, ''))" if v.is_string
         else f"min({_std_expr(v)}), max({_std_expr(v)})") for v in numeric)
    con = _connect()
    try:
        con.register("src", source)
        row = con.execute(f"{_cte(ds, numeric, source)} SELECT {sel} FROM t").fetchone()
    finally:
        con.close()
    out = {}
    for i, v in enumerate(numeric):
        lo, hi = row[2 * i], row[2 * i + 1]
        if lo is not None:
            out[v.name] = [lo, hi]
    return out


def distinct_values(ds: Dataset, names: list[str]) -> ResultTable:
    """All distinct combinations of the given variables (used by the .subset page)."""
    from .query import Function

    return run_query(ds, Query(names, [], [Function("distinct")], {}))
