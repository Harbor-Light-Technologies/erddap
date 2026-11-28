"""NCCSV, GeoJSON, Google DataTable and ODV text formats."""
from __future__ import annotations

import re
from datetime import datetime, timezone

import numpy as np

from .. import ERDDAP_VERSION
from ..errors import QueryError
from ..javafmt import java_double, java_float, to_json_string, to_nccsv_string
from ..model import FLOAT_TYPES, Attr, ResultTable, sorted_attrs
from ..timeutil import epoch_array_to_iso, now_iso
from .base import (Output, WriteContext, json_cells, numeric_strings, time_strings, units_of,
                   with_history)

# ------------------------------------------------------------------ NCCSV

_NCCSV_SUFFIX = {"byte": "b", "ubyte": "ub", "short": "s", "ushort": "us", "int": "i",
                 "uint": "ui", "long": "L", "ulong": "uL", "float": "f", "double": "d"}
_LOOKS_NUMERIC = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?(b|ub|s|us|i|ui|L|uL|f|d)?$")
_LOOKS_CHAR = re.compile(r"^'.+'$")


def _nccsv_att_string(s: str) -> str:
    body = to_nccsv_string(s)
    if body.startswith('"') or not s:
        return body
    if _LOOKS_NUMERIC.match(s) or _LOOKS_CHAR.match(s):
        return f'"{body}"'
    return body


def _nccsv_attr(a: Attr) -> str:
    if a.dtype == "char":
        return ",".join('"' + to_nccsv_string("'" + str(v) + "'").strip('"') + '"' for v in a.values)
    if a.is_string:
        return _nccsv_att_string(a.as_str())
    suf = _NCCSV_SUFFIX[a.dtype]
    if a.dtype == "float":
        return ",".join(java_float(v) + suf for v in a.values)
    if a.dtype == "double":
        return ",".join(java_double(v) + suf for v in a.values)
    return ",".join(f"{int(v)}{suf}" for v in a.values)


def nccsv_metadata(columns, global_attrs: dict[str, Attr]) -> list[str]:
    """columns: iterable of (name, dtype, is_time, attrs, time_precision)."""
    g = dict(global_attrs)
    conv = g.pop("Conventions", None)
    conv_s = conv.as_str() if conv else ""
    if "NCCSV" not in conv_s:
        conv_s = (conv_s + ", " if conv_s else "") + "NCCSV-1.2"
    lines = ["*GLOBAL*,Conventions," + _nccsv_att_string(conv_s)]
    for k, a in sorted_attrs(g):
        lines.append(f"*GLOBAL*,{k},{_nccsv_attr(a)}")
    for name, dtype, is_time, attrs in columns:
        attrs = dict(attrs)
        lines.append(f"{name},*DATA_TYPE*,{'String' if is_time else dtype}")
        if is_time:
            prec = attrs.get("time_precision")
            rng = attrs.get("actual_range")
            if rng:
                iso = epoch_array_to_iso(np.array(rng.values, dtype=float),
                                         prec.as_str() if prec else None)
                attrs["actual_range"] = Attr("String", ["\n".join(iso)])
            attrs["units"] = Attr("String", ["yyyy-MM-dd'T'HH:mm:ssZ"])
        for k, a in sorted_attrs(attrs):
            lines.append(f"{name},{k},{_nccsv_attr(a)}")
    lines += ["", "*END_METADATA*"]
    return lines


def write_nccsv_metadata(ctx: WriteContext) -> Output:
    ds = ctx.dataset
    cols = [(v.name, v.dtype, v.is_time, ds.var_attrs(v)) for v in ds.variables]
    text = "\n".join(nccsv_metadata(cols, ds.combined_global_attrs())) + "\n"
    return Output(text.encode("utf-8"), "text/csv;charset=UTF-8", ".csv")


def write_nccsv(table: ResultTable, ctx: WriteContext) -> Output:
    cols = [(c.name, c.dtype, c.is_time, c.attrs) for c in table.columns]
    lines = nccsv_metadata(cols, with_history(table.global_attrs, ctx, now_iso()))
    lines.append(",".join(c.name for c in table.columns))
    cells = []
    for c in table.columns:
        if c.is_time:
            cells.append(time_strings(c))
        elif c.is_string:
            cells.append([to_nccsv_string(s) for s in c.values.tolist()])
        else:
            vals = numeric_strings(c, None)
            suffix = {"long": "L", "ulong": "uL"}.get(c.dtype, "")
            if suffix:
                vals = [v + suffix for v in vals]
            # nulls / NaN / the type's max are blank; declared fill values stay as written
            blank = np.isnan(c.values) if c.dtype in FLOAT_TYPES else (
                c.values == np.iinfo(c.values.dtype).max)
            for i in np.flatnonzero(blank).tolist():
                vals[i] = ""
            cells.append(vals)
    lines.extend(",".join(r) for r in zip(*cells))
    lines.append("*END_DATA*")
    return Output(("\n".join(lines) + "\n").encode("utf-8"), "text/csv;charset=UTF-8", ".csv")


# ------------------------------------------------------------------ GeoJSON


def write_geojson(table: ResultTable, ctx: WriteContext) -> Output:
    lon, lat, alt = table.col("longitude"), table.col("latitude"), table.col("altitude")
    if lon is None or lat is None:
        raise QueryError("Requests for GeoJSON data must include the longitude and latitude "
                         "variables.")
    n = len(table.columns)
    lon_s, lat_s = numeric_strings(lon, "NaN"), numeric_strings(lat, "NaN")
    alt_s = numeric_strings(alt, "NaN") if alt is not None else None
    lonf, latf = lon.as_float(), lat.as_float()
    ok = np.isfinite(lonf) & np.isfinite(latf)
    if not ok.any():
        from ..errors import NoDataError

        raise NoDataError("(nRows = 0)")

    def coords(i: int) -> str:
        z = f", {alt_s[i]}" if alt_s is not None and alt_s[i] != "NaN" else ""
        return f"[{lon_s[i]}, {lat_s[i]}{z}]"

    out = []
    if n == 2 or (n == 3 and alt is not None):
        out.append('{\n  "type": "MultiPoint",\n  "coordinates": [\n')
        out.append(",\n".join(coords(i) for i in np.flatnonzero(ok).tolist()))
        out.append("\n  ],\n")
    else:
        props = [c for c in table.columns if c.name not in ("longitude", "latitude", "altitude")]
        out.append('{\n  "type": "FeatureCollection",\n  "propertyNames": [')
        out.append(", ".join(to_json_string(c.name) for c in props))
        out.append('],\n  "propertyUnits": [')
        out.append(", ".join(to_json_string(units_of(c)) for c in props))
        out.append('],\n  "features": [\n')
        cells = []
        for c in props:
            if c.is_time or c.is_string:
                cells.append(json_cells(c))
            else:
                cells.append(numeric_strings(c, "null"))
        feats = []
        for i in np.flatnonzero(ok).tolist():
            p = ",\n".join(f"    {to_json_string(c.name)}: {cells[k][i]}" for k, c in enumerate(props))
            feats.append('{"type": "Feature",\n  "geometry": {\n    "type": "Point",\n'
                         f'    "coordinates": {coords(i)} }},\n  "properties": {{\n{p} }}\n}}')
        out.append(",\n".join(feats))
        out.append("\n  ],\n")
    bbox = [java_double(np.nanmin(lonf[ok])), java_double(np.nanmin(latf[ok]))]
    hi = [java_double(np.nanmax(lonf[ok])), java_double(np.nanmax(latf[ok]))]
    if alt is not None and np.isfinite(alt.as_float()[ok]).any():
        a = alt.as_float()[ok]
        bbox.append(java_double(np.nanmin(a)))
        hi.append(java_double(np.nanmax(a)))
    out.append(f'  "bbox": [{", ".join(bbox + hi)}]\n}}\n')
    text = "".join(out)
    if ctx.jsonp:
        text = f"{ctx.jsonp}({text})"
    return Output(text.encode("utf-8"), "application/json;charset=UTF-8", ".json")


# ------------------------------------------------------------------ Google DataTable


def write_datatable(table: ResultTable, ctx: WriteContext) -> Output:
    cols = []
    for c in table.columns:
        kind = "datetime" if c.is_time else ("string" if c.is_string else "number")
        label = c.name + (f" ({c.units}) " if c.units and not c.is_time else "")
        cols.append('{"id":%s,"label":%s,"pattern":"","type":"%s"}'
                    % (to_json_string(c.name), to_json_string(label), kind))
    cells = []
    for c in table.columns:
        if c.is_time:
            vals = []
            for t in c.as_float().tolist():
                if t != t:
                    vals.append('{"v":null,"f":null}')
                    continue
                ms = round(t * 1000)
                d = datetime.fromtimestamp(ms // 1000, timezone.utc)
                vals.append('{"v":"Date(%d, %d, %d, %d, %d, %d, %d)","f":null}'
                            % (d.year, d.month - 1, d.day, d.hour, d.minute, d.second, ms % 1000))
            cells.append(vals)
        elif c.is_string:
            cells.append(['{"v":%s,"f":null}' % to_json_string(s) for s in c.values.tolist()])
        else:
            cells.append(['{"v":%s,"f":null}' % s for s in numeric_strings(c, "null")])
    rows = ",\n".join('{"c":[' + ",".join(r) + "]}" for r in zip(*cells))
    text = '{"cols":[' + ",".join(cols) + '],\n"rows": [\n' + rows + "\n    ]\n  }\n"
    return Output(text.encode("utf-8"), "application/json;charset=UTF-8", ".json")


# ------------------------------------------------------------------ ODV

_ODV_TYPE = {"byte": "SIGNED_BYTE", "ubyte": "BYTE", "short": "SHORT", "ushort": "UNSIGNED_SHORT",
             "int": "INTEGER", "uint": "UNSIGNED_INTEGER", "long": "DOUBLE", "ulong": "DOUBLE",
             "float": "FLOAT", "double": "DOUBLE"}
_ODV_DATA_TYPE = {"Profile": "Profiles", "TimeSeries": "TimeSeries", "Trajectory": "Trajectories",
                  "TimeSeriesProfile": "Profiles", "TrajectoryProfile": "Profiles"}


def write_odv(table: ResultTable, ctx: WriteContext) -> Output:
    """ODV generic spreadsheet.  Needs longitude, latitude and time, as ERDDAP does."""
    lon, lat, tm = table.col("longitude"), table.col("latitude"), table.col("time")
    if lon is None or lat is None or tm is None:
        raise QueryError("Requests for ODV .txt files must include the longitude, latitude and "
                         "time variables.")
    g = table.global_attrs
    gs = lambda k, d="": g[k].as_str() if k in g else d  # noqa: E731
    cdm = gs("cdm_data_type", "Other")

    def role_var(role: str):
        for c in table.columns:
            a = c.attrs.get("cf_role")
            if a and a.as_str() == role:
                return c
        return None

    cruise = role_var("trajectory_id")
    station = role_var("timeseries_id") or role_var("profile_id")
    used = {id(x) for x in (lon, lat, cruise, station) if x is not None}

    def esc(s: str) -> str:
        return to_json_string(s, first_u=65536)[1:-1]

    def comment(c) -> str:
        a = c.attrs.get("long_name") if c is not None else None
        text = a.as_str() if a else ""
        if c is not None and c.attrs.get("comment") and not (c is tm or c is lon or c is lat
                                                              or c is cruise or c is station):
            text = c.attrs["comment"].as_str()
        return f'comment="{esc(text)}" ' if text else ""

    head = [
        f"//<Creator>{gs('infoUrl')}</Creator>",
        f"//<CreateTime>{now_iso()[:-1]}</CreateTime>",
        "//<Encoding>UTF-8</Encoding>",
        f"//<Software>ERDDAP - Version {ERDDAP_VERSION}</Software>",
        f"//<Source>{ctx.erddap_url}/tabledap/{ctx.dataset_id}.html</Source>",
        "//<Version>ODV Spreadsheet V4.6</Version>",
        "//<DataField>GeneralField</DataField>",
        f"//<DataType>{_ODV_DATA_TYPE.get(cdm, 'GeneralType')}</DataType>",
        f'//<MetaVariable>label="Cruise" value_type="INDEXED_TEXT" is_primary_variable="F" '
        f"{comment(cruise)}</MetaVariable>",
        f'//<MetaVariable>label="Station" value_type="INDEXED_TEXT" is_primary_variable="F" '
        f"{comment(station)}</MetaVariable>",
        '//<MetaVariable>label="Type" value_type="TEXT:2" is_primary_variable="F" </MetaVariable>',
        '//<MetaVariable>label="yyyy-mm-ddThh:mm:ss.sss" value_type="DOUBLE" '
        f'is_primary_variable="F" {comment(tm)}</MetaVariable>',
        '//<MetaVariable>label="Longitude [degrees_east]" value_type="DOUBLE" '
        f'is_primary_variable="F" {comment(lon)}</MetaVariable>',
        '//<MetaVariable>label="Latitude [degrees_north]" value_type="DOUBLE" '
        f'is_primary_variable="F" {comment(lat)}</MetaVariable>',
    ]
    names = ["Cruise", "Station", "Type", "yyyy-mm-ddThh:mm:ss.sss", "Longitude [degrees_east]",
             "Latitude [degrees_north]"]
    n = table.nrows
    blank = [""] * n
    cells = [
        [esc(s) for s in cruise.values.tolist()] if cruise is not None else blank,
        [esc(s) for s in station.values.tolist()] if station is not None else blank,
        ["*"] * n, blank, numeric_strings(lon, ""), numeric_strings(lat, ""),
    ]
    primary_done = False
    for c in table.columns:
        if id(c) in used:
            continue
        if c.is_time:
            label, vtype = c.name + "_ISO8601", "DOUBLE"
            vals = epoch_array_to_iso(c.as_float(), "1970-01-01T00:00:00.000Z", "")
        elif c.is_string:
            label = c.name
            width = max(2, max((len(s) for s in c.values.tolist()), default=0) + 1)
            vtype = "TEXT:2" if c.dtype == "char" else f"TEXT:{width}"
            vals = [esc(s) for s in c.values.tolist()]
        else:
            label = c.name + (f" [{c.units}]" if c.units else "")
            vtype = _ODV_TYPE[c.dtype]
            vals = numeric_strings(c, "")
        primary = "F"
        if c is tm and not primary_done:
            primary, primary_done = "T", True
        head.append(f'//<DataVariable>label="{esc(label)}" value_type="{vtype}" '
                    f'is_primary_variable="{primary}" {comment(c)}</DataVariable>')
        names.append(label)
        cells.append(vals)
    lines = head + ["\t".join(names)] + ["\t".join(r) for r in zip(*cells)]
    return Output(("\n".join(lines) + "\n").encode("utf-8"), "text/plain;charset=UTF-8", ".txt")


# ------------------------------------------------------------------ NCO JSON

_NCO_TYPE = {"String": "char", "char": "char", "long": "int64", "ulong": "uint64"}


def _nco_attr(name: str, a: Attr) -> str:
    t = _NCO_TYPE.get(a.dtype, a.dtype)
    if a.is_string:
        data = to_json_string(a.as_str())
    else:
        if a.dtype == "float":
            vals = [java_float(v) for v in a.values]
        elif a.dtype == "double":
            vals = [java_double(v) for v in a.values]
        else:
            vals = [str(int(v)) for v in a.values]
        data = vals[0] if len(vals) == 1 else "[" + ", ".join(vals) + "]"
    return f'{to_json_string(name)}: {{"type": "{t}", "data": {data}}}'


def write_nco_json(table: ResultTable, ctx: WriteContext) -> Output:
    """NCO 'lvl=2' JSON: a JSON rendering of the .nc file's contents."""
    g = with_history(table.global_attrs, ctx, now_iso())
    out = ["{", '  "attributes": {']
    out.append(",\n".join("    " + _nco_attr(k, a) for k, a in sorted_attrs(g)))
    out += ["  },", '  "dimensions": {']
    dims = [f'    "row": {table.nrows}']
    for c in table.columns:
        if c.dtype == "String" and not c.is_time:
            width = max(1, max((len(s) for s in c.values.tolist()), default=1))
            dims.append(f'    "{c.name}_strlen": {width}')
    out.append(",\n".join(dims))
    out += ["  },", '  "variables": {']
    blocks = []
    for c in table.columns:
        attrs = {k: a for k, a in c.attrs.items() if k != "actual_range"}
        if c.dtype == "char":
            present = [s for s in c.values.tolist() if s]
            if present:
                attrs["actual_range"] = Attr("String", [min(present) + "\n" + max(present)])
            shape, data = '["row"]', "[" + to_json_string("".join(c.values.tolist())) + "]"
        elif c.is_string:
            shape = f'["row", "{c.name}_strlen"]'
            data = "[" + ", ".join("[" + to_json_string(s) + "]" for s in c.values.tolist()) + "]"
        else:
            if not c.mask.all():
                if c.dtype in FLOAT_TYPES:
                    f = c.as_float()
                    attrs["actual_range"] = Attr(c.dtype, [np.nanmin(f), np.nanmax(f)])
                else:
                    good = c.values[~c.mask]
                    attrs["actual_range"] = Attr(c.dtype, [int(good.min()), int(good.max())])
            vals = numeric_strings(c, None)
            if c.dtype in FLOAT_TYPES:
                vals = ["null" if v == "NaN" else v for v in vals]
            shape, data = '["row"]', "[" + ", ".join(vals) + "]"
        a = ",\n".join("        " + _nco_attr(k, v) for k, v in sorted_attrs(attrs))
        blocks.append(
            f'    {to_json_string(c.name)}: {{\n      "shape": {shape},\n'
            f'      "type": "{_NCO_TYPE.get(c.dtype, c.dtype)}",\n'
            f'      "attributes": {{\n{a}\n      }},\n      "data": {data}\n    }}')
    out.append(",\n".join(blocks))
    out += ["  }", "}"]
    text = "\n".join(out) + "\n"
    if ctx.jsonp:
        text = f"{ctx.jsonp}({text})"
    return Output(text.encode("utf-8"), "application/json;charset=UTF-8", ".json")
