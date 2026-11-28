"""Binary formats: NetCDF-3 (.nc, .ncCF), .ncHeader text dumps, MATLAB .mat, Parquet."""
from __future__ import annotations

import io

import numpy as np

from ..errors import QueryError
from ..javafmt import java_double, java_float
from ..model import FLOAT_TYPES, INT_TYPES, Attr, Column, ResultTable, sorted_attrs
from ..timeutil import now_iso
from .base import Output, WriteContext, with_history

# NetCDF-3 has no unsigned or 64-bit integer types.
_NC3 = {"byte": "i1", "ubyte": "i1", "short": "i2", "ushort": "i2", "int": "i4", "uint": "i4",
        "long": "f8", "ulong": "f8", "float": "f4", "double": "f8"}
_NC3_NAME = {"i1": "byte", "i2": "short", "i4": "int", "f4": "float", "f8": "double", "S1": "char"}
_FEATURE_DIM = {"TimeSeries": "timeseries", "Trajectory": "trajectory", "Profile": "profile"}


def _nc_array(dtype: str, values) -> np.ndarray:
    """Convert values of an ERDDAP type to what a NetCDF-3 file can hold."""
    code = _NC3[dtype]
    a = np.asarray(values)
    if dtype in ("ubyte", "ushort", "uint"):
        return a.astype({"ubyte": np.uint8, "ushort": np.uint16, "uint": np.uint32}[dtype]).astype(
            ">" + code if code != "i1" else code)  # two's-complement reinterpretation
    return a.astype(">" + code if code != "i1" else code)


def _latin1(s: str) -> bytes:
    return s.encode("iso-8859-1", "replace")


class _Var:
    def __init__(self, name, dims, data, attrs, type_name):
        self.name, self.dims, self.data, self.attrs, self.type_name = name, dims, data, attrs, type_name


def _nc_attrs(col_dtype: str | None, attrs: dict[str, Attr]) -> list[tuple[str, object, str]]:
    """-> [(name, value, cdl)] in ERDDAP's order."""
    out = []
    for k, a in sorted_attrs(attrs):
        if a.is_string:
            text = "".join(map(str, a.values)) if a.dtype == "char" else a.as_str()
            out.append((k, _latin1(text) if text else b" ", _cdl_string(text)))
            continue
        arr = _nc_array(a.dtype, a.values)
        out.append((k, arr, _cdl_numbers(arr)))
    return out


def _cdl_string(s: str) -> str:
    body = s.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
    return f'"{body}";'


def _cdl_numbers(arr: np.ndarray) -> str:
    kind = arr.dtype.str[1:]
    if kind == "f8":
        vals, suffix = [java_double(v) for v in arr.tolist()], ""
    elif kind == "f4":
        vals, suffix = [java_float(v) + "f" for v in arr], ""
    else:
        suffix = {"i1": "B", "i2": "S", "i4": ""}[kind]
        vals = [f"{int(v)}{suffix}" for v in arr.tolist()]
    return f"{', '.join(vals)}; // {_NC3_NAME[kind]}"


def _column_var(col: Column, dim: str, n: int, dims: dict, recompute_range: bool) -> _Var:
    attrs = {k: a for k, a in col.attrs.items() if k != "actual_range"}
    lead: list[tuple[str, object, str]] = []
    if col.is_string:
        if col.dtype == "char":
            data = np.array([_latin1(s[:1]) or b"\x00" for s in col.values.tolist()], dtype="S1")
            present = [s[:1] for s in col.values.tolist() if s]
            if recompute_range and present:
                attrs["actual_range"] = Attr("String", [min(present) + max(present)])
            return _Var(col.name, (dim,), data, _nc_attrs(None, attrs), "char")
        enc = [_latin1(s) for s in col.values.tolist()]
        width = max(1, max((len(b) for b in enc), default=1))
        dims[f"{col.name}_strlen"] = width
        data = np.array(enc, dtype=f"S{width}").reshape(n, 1).view("S1").reshape(n, width) \
            if n else np.empty((0, width), dtype="S1")
        lead.append(("_Encoding", b"ISO-8859-1", '"ISO-8859-1";'))
        return _Var(col.name, (dim, f"{col.name}_strlen"), data, lead + _nc_attrs(None, attrs), "char")
    if col.dtype in ("long", "ulong"):
        data = col.as_float()
    else:
        data = col.values
    data = _nc_array(col.dtype, data)
    if col.dtype in ("ubyte", "ushort", "uint", "ulong"):
        lead.append(("_Unsigned", b"true", '"true";'))
    if recompute_range and not col.mask.all():
        if col.dtype in FLOAT_TYPES or col.dtype in ("long", "ulong") or col.is_time:
            good = col.as_float()
            lo, hi = np.nanmin(good), np.nanmax(good)
        else:
            good = col.values[~col.mask]
            lo, hi = good.min(), good.max()
        attrs["actual_range"] = Attr(col.dtype, [lo, hi])
    return _Var(col.name, (dim,), data, lead + _nc_attrs(col.dtype, attrs),
                _NC3_NAME[_NC3[col.dtype]])


def _layout(table: ResultTable, ctx: WriteContext, cf: bool):
    """-> (dims, vars, global attrs list)."""
    n = table.nrows
    dims: dict[str, int] = {}
    g = with_history(table.global_attrs, ctx, now_iso())
    g["id"] = Attr("String", [ctx.dataset_id])
    variables: list[_Var] = []
    cdm = g["cdm_data_type"].as_str() if "cdm_data_type" in g else "Other"
    if not cf or cdm == "Point":
        dim = "obs" if cf else "row"
        dims[dim] = n
        variables = [_column_var(c, dim, n, dims, True) for c in table.columns]
        return dims, variables, _nc_attrs(None, g)
    if cdm not in _FEATURE_DIM:
        raise QueryError(f".ncCF files are available for cdm_data_type Point, TimeSeries, "
                         f"Trajectory and Profile; this dataset is {cdm}. Use .nc instead.")
    key = f"cdm_{cdm.lower()}_variables"
    wanted = [s.strip() for s in (g[key].as_str() if key in g else "").split(",") if s.strip()]
    feature_cols = [c for c in table.columns if c.name in wanted]
    id_col = next((c for c in feature_cols
                   if c.attrs.get("cf_role") and c.attrs["cf_role"].as_str().endswith("_id")), None)
    if id_col is None:
        raise QueryError(f"For .ncCF files of {cdm} data, the request must include the variable "
                         f'with cf_role={cdm.lower()}_id.')
    # group rows by feature (order of first appearance), keeping row order inside each feature
    keys = list(zip(*[c.values.tolist() for c in feature_cols]))
    index: dict = {}
    gid = np.fromiter((index.setdefault(k, len(index)) for k in keys), dtype=np.int64, count=n)
    order = np.argsort(gid, kind="stable")
    first = np.array([np.flatnonzero(gid == i)[0] for i in range(len(index))], dtype=np.int64)
    counts = np.bincount(gid, minlength=len(index)).astype(">i4")
    fdim = _FEATURE_DIM[cdm]
    dims[fdim] = len(index)
    dims["obs"] = n
    feature_names = {c.name for c in feature_cols}
    axes = ("time", "latitude", "longitude", "altitude", "depth")
    coords = " ".join(a for a in axes if table.col(a) is not None and a not in feature_names)
    row_size = _Var("rowSize", (fdim,), counts, [
        ("ioos_category", b"Identifier", '"Identifier";'),
        ("long_name", _latin1(f"Number of Observations for this {cdm}"),
         f'"Number of Observations for this {cdm}";'),
        ("sample_dimension", b"obs", '"obs";')], "int")
    inserted = False
    for c in table.columns:
        if c.name in feature_names:
            variables.append(_column_var(c.take(first), fdim, len(index), dims, True))
        else:
            if not inserted:
                variables.append(row_size)
                inserted = True
            taken = c.take(order)
            if coords and c.name not in axes:
                taken.attrs = {**taken.attrs, "coordinates": Attr("String", [coords])}
            variables.append(_column_var(taken, "obs", n, dims, True))
    if not inserted:
        variables.append(row_size)
    # strlen dims are listed after the feature/obs dims
    return dims, variables, _nc_attrs(None, g)


def _write_nc(dims, variables, gattrs) -> bytes:
    from scipy.io import netcdf_file

    buf = io.BytesIO()
    nc = netcdf_file(buf, "w", version=1)  # classic NetCDF-3, as ERDDAP writes
    for name, size in dims.items():
        nc.createDimension(name, int(size))
    for v in variables:
        dt = v.data.dtype
        var = nc.createVariable(v.name, "c" if dt.kind == "S" else dt.str[1:], v.dims)
        for k, val, _ in v.attrs:
            setattr(var, k, val)
        if v.data.size:
            var[:] = v.data
    for k, val, _ in gattrs:
        setattr(nc, k, val)
    nc.flush()
    data = buf.getvalue()
    return data


def _header_text(name: str, dims, variables, gattrs) -> str:
    lines = [f"netcdf {name} {{", "  dimensions:"]
    lines += [f"    {k} = {v};" for k, v in dims.items()]
    lines.append("  variables:")
    for v in variables:
        shape = ", ".join(f"{d}={dims[d]}" for d in v.dims)
        lines.append(f"    {v.type_name} {v.name}({shape});")
        lines += [f"      :{k} = {cdl}" for k, _, cdl in v.attrs]
        lines.append("")
    lines.append("  // global attributes:")
    lines += [f"  :{k} = {cdl}" for k, _, cdl in gattrs]
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_nc(table: ResultTable, ctx: WriteContext) -> Output:
    cf = ctx.file_type.startswith(".ncCF")
    dims, variables, gattrs = _layout(table, ctx, cf)
    if ctx.file_type.endswith("Header"):
        text = _header_text(ctx.file_name + ".nc", dims, variables, gattrs)
        return Output(text.encode("utf-8"), "text/plain;charset=UTF-8", ".txt")
    return Output(_write_nc(dims, variables, gattrs), "application/x-netcdf", ".nc")


# ------------------------------------------------------------------ MATLAB


def write_mat(table: ResultTable, ctx: WriteContext) -> Output:
    """A MATLAB v5 file holding one structure (named after the dataset), one field per column."""
    from scipy.io import savemat

    fields = {}
    for c in table.columns:
        if c.is_string:
            vals = c.values.tolist()
            width = max(1, max((len(s) for s in vals), default=1))
            fields[c.name] = np.array([s.ljust(width) for s in vals], dtype=f"U{width}")
        elif c.dtype in ("long", "ulong") or c.is_time:
            fields[c.name] = c.as_float().reshape(-1, 1)
        elif c.dtype in FLOAT_TYPES:
            fields[c.name] = c.values.reshape(-1, 1)
        else:
            fields[c.name] = c.values.reshape(-1, 1)
    buf = io.BytesIO()
    name = ctx.dataset_id if ctx.dataset_id[:1].isalpha() else "ds_" + ctx.dataset_id
    savemat(buf, {name: fields}, format="5", oned_as="column", long_field_names=True)
    return Output(buf.getvalue(), "application/x-download", ".mat")


# ------------------------------------------------------------------ Parquet


def write_parquet(table: ResultTable, ctx: WriteContext) -> Output:
    import pyarrow as pa
    import pyarrow.parquet as pq

    arrays, fields = [], []
    with_meta = ctx.file_type == ".parquetWMeta"
    for c in table.columns:
        if c.is_time:
            ms = np.where(c.mask, 0, np.rint(np.where(c.mask, 0, c.values) * 1000)).astype("int64")
            arr = pa.array(ms, type=pa.timestamp("ms", tz="UTC"), mask=c.mask)
        elif c.is_string:
            arr = pa.array(c.values.tolist(), type=pa.string())
        else:
            arr = pa.array(c.values, mask=c.mask)
        meta = None
        if with_meta:
            meta = {k: a.as_str() for k, a in sorted_attrs(c.attrs)}
        fields.append(pa.field(c.name, arr.type, metadata=meta))
        arrays.append(arr)
    schema = pa.schema(fields)
    if with_meta:
        g = with_history(table.global_attrs, ctx, now_iso())
        schema = schema.with_metadata({k: a.as_str() for k, a in sorted_attrs(g)})
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_arrays(arrays, schema=schema), buf, compression="snappy")
    return Output(buf.getvalue(), "application/parquet", ".parquet")


__all__ = ["write_nc", "write_mat", "write_parquet", "INT_TYPES"]
