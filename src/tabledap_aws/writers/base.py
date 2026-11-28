"""Shared helpers for output writers."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..javafmt import (das_number, format_float_array, java_double, java_float, json_number,
                       to_json_string, to_sv_string)
from ..model import FLOAT_TYPES, INT_TYPES, Attr, Column, ResultTable
from ..timeutil import epoch_array_to_iso


@dataclass
class WriteContext:
    dataset_id: str
    file_type: str  # e.g. ".csv"
    request_url: str  # full URL without the query, used in the history attribute
    query: str  # percent-encoded user query ("" if none)
    erddap_url: str  # e.g. https://host/erddap
    file_name: str  # download name without extension
    jsonp: str | None = None
    display: dict = field(default_factory=dict)
    dataset: object | None = None  # catalog.Dataset
    plain: bool = False  # info/search tables: never write a units row
    server: dict = field(default_factory=dict)  # server.json settings (admin contact, ...)


@dataclass
class Output:
    body: bytes
    content_type: str
    extension: str
    headers: dict = field(default_factory=dict)


def numeric_strings(col: Column, missing: str | None = "NaN") -> list[str]:
    """Java-formatted values.  missing=None keeps raw values (fill values, NaN) as stored."""
    if col.dtype in FLOAT_TYPES:
        out = format_float_array(col.values, col.dtype == "float")
    else:
        out = [str(v) for v in col.values.tolist()]
    if missing is not None and col.mask.any():
        for i in np.flatnonzero(col.mask).tolist():
            out[i] = missing
    return out


def time_strings(col: Column, nan: str = "") -> list[str]:
    return epoch_array_to_iso(col.as_float(), col.time_precision, nan)


def json_cells(col: Column) -> list[str]:
    if col.is_time:
        return [f'"{s}"' if s else "null" for s in time_strings(col)]
    if col.is_string:
        return [to_json_string(s) for s in col.values.tolist()]
    if col.dtype in FLOAT_TYPES:
        return [json_number(s) for s in numeric_strings(col, "NaN")]
    return numeric_strings(col, "null")


def sv_cells(col: Column, two_quotes: bool, nan: str = "NaN") -> list[str]:
    if col.is_time:
        return time_strings(col)
    if col.is_string:
        out = [to_sv_string(s) for s in col.values.tolist()]
        if two_quotes:
            out = [s.replace('\\"', '""') if '"' in s else s for s in out]
        return out
    return numeric_strings(col, nan)


def units_of(col: Column) -> str | None:
    return "UTC" if col.is_time else col.units


def attr_java_strings(a: Attr) -> list[str]:
    """Attribute values formatted the way Java would print them."""
    if a.is_string:
        return [str(v) for v in a.values]
    if a.dtype == "float":
        return [java_float(v) for v in a.values]
    if a.dtype == "double":
        return [java_double(v) for v in a.values]
    return [str(int(v)) for v in a.values]


def history_line(ctx: WriteContext, now: str) -> str:
    url = ctx.request_url + (("?" + ctx.query) if ctx.query else "")
    return f"{now} (local files)\n{now} {url}"


def with_history(global_attrs: dict[str, Attr], ctx: WriteContext, now: str) -> dict[str, Attr]:
    g = dict(global_attrs)
    old = g.get("history")
    text = (old.as_str() + "\n" if old else "") + history_line(ctx, now)
    g["history"] = Attr("String", [text])
    return g


__all__ = [
    "WriteContext", "Output", "numeric_strings", "time_strings", "json_cells", "sv_cells",
    "units_of", "attr_java_strings", "history_line", "with_history", "das_number", "INT_TYPES",
    "ResultTable", "Column", "Attr",
]
