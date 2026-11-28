"""Text formats: csv/tsv families, json, json lines, html tables, .asc, .itx, .esriCsv."""
from __future__ import annotations

from ..javafmt import encode_html, to_json_string
from ..model import FLOAT_TYPES, INT_TYPES, ResultTable
from ..timeutil import epoch_array_to_iso
from .base import (Output, WriteContext, json_cells, numeric_strings, sv_cells, time_strings,
                   units_of)
from .dap import dds_text

# ------------------------------------------------------------- csv / tsv

# name -> (separator, twoQuotes, writeColumnNames, writeUnits)   [ERDDAP SeparatedValuesConfig]
_SV = {
    ".csv": (",", True, True, "2"), ".csvp": (",", True, True, "("), ".csv0": (",", True, False, "0"),
    ".tsv": ("\t", False, True, "2"), ".tsvp": ("\t", False, True, "("),
    ".tsv0": ("\t", False, False, "0"),
}


def write_separated(table: ResultTable, ctx: WriteContext) -> Output:
    sep, two_quotes, names, units_mode = _SV[ctx.file_type]
    if ctx.plain:
        units_mode = "0"

    def head(s: str) -> str:
        from ..javafmt import to_sv_string

        s = to_sv_string(s)
        return s.replace('\\"', '""') if two_quotes else s

    lines = []
    if names:
        cells = []
        for c in table.columns:
            u = units_of(c) or ""
            cells.append(head(c.name + (f" ({u})" if units_mode == "(" and u else "")))
        lines.append(sep.join(cells))
        if units_mode == "2":
            lines.append(sep.join(head(units_of(c) or "") for c in table.columns))
    cols = [sv_cells(c, two_quotes) for c in table.columns]
    lines.extend(sep.join(row) for row in zip(*cols))
    body = ("\n".join(lines) + "\n").encode("iso-8859-1", "replace")
    csv = sep == ","
    return Output(body, "text/csv;charset=ISO-8859-1" if csv
                  else "text/tab-separated-values;charset=ISO-8859-1", ".csv" if csv else ".tsv")


# ------------------------------------------------------------- json


def write_json(table: ResultTable, ctx: WriteContext) -> Output:
    names = ", ".join(to_json_string(c.name) for c in table.columns)
    types = ", ".join(to_json_string("String" if c.is_time else c.dtype) for c in table.columns)
    units = ", ".join(to_json_string(units_of(c)) for c in table.columns)
    cols = [json_cells(c) for c in table.columns]
    rows = ",\n".join("      [" + ", ".join(r) + "]" for r in zip(*cols))
    text = (
        "{\n  \"table\": {\n"
        f"    \"columnNames\": [{names}],\n"
        f"    \"columnTypes\": [{types}],\n"
        + ("" if ctx.plain else f"    \"columnUnits\": [{units}],\n") +
        f"    \"rows\": [\n{rows}\n    ]\n  }}\n}}\n"
    )
    if ctx.jsonp:
        text = f"{ctx.jsonp}({text})"
    return Output(text.encode("utf-8"), _json_type(ctx), ".json")


def _json_type(ctx: WriteContext) -> str:
    return "application/javascript;charset=UTF-8" if ctx.jsonp else "application/json;charset=UTF-8"


def write_jsonl(table: ResultTable, ctx: WriteContext) -> Output:
    kvp = ctx.file_type == ".jsonlKVP"
    cols = [json_cells(c) for c in table.columns]
    lines = []
    if ctx.file_type == ".jsonlCSV1":
        lines.append("[" + ", ".join(to_json_string(c.name) for c in table.columns) + "]")
    if kvp:
        keys = [to_json_string(c.name) + ":" for c in table.columns]
        lines.extend("{" + ", ".join(k + v for k, v in zip(keys, r)) + "}" for r in zip(*cols))
    else:
        lines.extend("[" + ", ".join(r) + "]" for r in zip(*cols))
    text = "\n".join(lines) + "\n"
    if ctx.jsonp:
        text = f"{ctx.jsonp}(\n{text})"
    return Output(text.encode("utf-8"), "application/x-jsonlines;charset=UTF-8", ".jsonl")


# ------------------------------------------------------------- html tables


def html_table(table: ResultTable, xhtml: bool, units_row: bool = True) -> str:
    """The <table> element exactly as ERDDAP's TableWriterHtmlTable writes it."""
    end_th, end_td = ("</th>", "</td>") if xhtml else ("", "")
    out = ['<table class="erd commonBGColor nowrap">', "<tr>"]
    out += [f"<th>{_h(c.name, xhtml)}{end_th}" for c in table.columns]
    if units_row:
        out += ["</tr>", "<tr>"]
        out += [f"<th>{_h(units_of(c) or '', xhtml)}{end_th}" for c in table.columns]
    out.append("</tr>")
    cells = []
    for c in table.columns:
        if c.is_time:
            cells.append([f"<td>{s}{end_td}" for s in time_strings(c)])
        elif c.is_string:
            cells.append([f"<td>{_h(s, xhtml, data=True)}{end_td}" for s in c.values.tolist()])
        else:
            cells.append([f'<td class="R">{s}{end_td}' if s else f"<td>{end_td}"
                          for s in numeric_strings(c, "")])
    for row in zip(*cells):
        out.append("<tr>")
        out.extend(row)
        out.append("</tr>")
    out.append("</table>")
    return "\n".join(out)


_XML = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "\t": "&#9;"}


def _h(s: str, xhtml: bool, data: bool = False) -> str:
    if xhtml:
        body = "".join(_XML.get(ch, ch) for ch in s)
        # ERDDAP keeps leading/trailing/double spaces visible with non-breaking spaces
        if body.startswith(" "):
            body = " " + body[1:]
        if body.endswith(" "):
            body = body[:-1] + " "
        return body.replace("  ", "  ")
    if data:  # backslash-escape control chars and quotes (JSON style), then HTML-encode
        s = to_json_string(s, first_u=65536)[1:-1]
    body = encode_html(s)
    if body.startswith(" "):
        body = "\u00a0" + body[1:]
    if body.endswith(" "):
        body = body[:-1] + "\u00a0"
    return body.replace("  ", " \u00a0")


def _page(title: str, body: str, ctx: WriteContext, xhtml: bool) -> str:
    css = f"{ctx.erddap_url}/images/erddap2.css"
    if xhtml:
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"\n'
            '  "https://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">\n'
            '<html xmlns="https://www.w3.org/1999/xhtml">\n<head>\n'
            '  <meta http-equiv="content-type" content="text/html; charset=UTF-8" />\n'
            f"  <title>{_h(title, True)}</title>\n"
            f'  <link rel="stylesheet" type="text/css" href="{css}" />\n'
            f"</head>\n<body>\n\n&nbsp;\n{body}\n</body>\n</html>\n"
        )
    return (
        '<!DOCTYPE html>\n<html lang="en-US">\n<head>\n'
        '<meta charset="UTF-8">\n'
        f"<title>{encode_html(title)}</title>\n"
        f'<link rel="stylesheet" type="text/css" href="{css}">\n'
        "</head>\n<body>\n\n&nbsp;\n"
        f"{body}\n</body>\n</html>\n"
    )


def write_html_table(table: ResultTable, ctx: WriteContext) -> Output:
    xhtml = ctx.file_type == ".xhtml"
    text = _page(ctx.file_name, html_table(table, xhtml, not ctx.plain), ctx, xhtml)
    if xhtml:
        return Output(text.encode("utf-8"), "application/xhtml+xml;charset=UTF-8", ".xhtml")
    return Output(text.encode("utf-8"), "text/html;charset=UTF-8", ".html")


# ------------------------------------------------------------- OPeNDAP ascii


def write_asc(table: ResultTable, ctx: WriteContext) -> Output:
    lines = [dds_text(table).rstrip("\n"), "---------------------------------------------",
             ", ".join("s." + c.name for c in table.columns)]
    cols = []
    for c in table.columns:
        if c.is_string:
            cols.append([to_json_string(s) for s in c.values.tolist()])
        else:
            cols.append(numeric_strings(c, None))
    lines.extend(", ".join(r) for r in zip(*cols))
    return Output(("\n".join(lines) + "\n").encode("iso-8859-1", "replace"),
                  "text/plain;charset=ISO-8859-1", ".asc")


# ------------------------------------------------------------- Igor text

_ITX = {"byte": "/B", "ubyte": "/B/U", "short": "/W", "ushort": "/W/U", "int": "/I", "uint": "/I/U",
        "float": "/S", "double": "/D"}
_IGOR_EPOCH_OFFSET = 2082844800  # seconds from 1904-01-01 to 1970-01-01


def write_itx(table: ResultTable, ctx: WriteContext) -> Output:
    out = ["IGOR"]
    for c in table.columns:
        name = c.name + ("2" if c.name.lower() in ("time", "date") else "")  # Igor reserved words
        textual = c.is_string or c.dtype in ("long", "ulong")
        if c.is_time:
            vals = c.as_float() + _IGOR_EPOCH_OFFSET
            from ..javafmt import format_float_array

            data = format_float_array(vals, False)
            flag, units = "/D", "dat"
        elif textual:
            raw = c.values.tolist() if c.is_string else numeric_strings(c, "")
            data = [to_json_string(s) for s in raw]
            flag, units = "/T", None
        else:
            data = numeric_strings(c, "NaN")
            flag, units = _ITX[c.dtype], c.units or ""
        out += [f"WAVES{flag} {name}", "BEGIN", *data, "END"]
        if not textual:
            good = c.as_float() + (_IGOR_EPOCH_OFFSET if c.is_time else 0)
            import numpy as np

            lo, hi = (np.nanmin(good), np.nanmax(good)) if np.isfinite(good).any() else (None, None)
            if lo is not None:
                from ..javafmt import java_double, java_float

                if c.dtype in INT_TYPES:
                    rng = f"{int(lo)},{int(hi)}"
                elif c.dtype == "float":
                    rng = f"{java_float(lo)},{java_float(hi)}"
                else:
                    rng = f"{java_double(lo)},{java_double(hi)}"
                out.append(f'X SetScale d {rng}, "{units}", {name}')
        out.append("")
    return Output(("\r".join(out) + "\r").replace("\r", "\n").encode("iso-8859-1", "replace"),
                  "application/x-download", ".itx")


# ------------------------------------------------------------- ESRI csv


def write_esri_csv(table: ResultTable, ctx: WriteContext) -> Output:
    """ArcGIS-friendly csv: lon/lat renamed X/Y, time split into date,time, missing -> -9999."""
    from ..javafmt import to_nccsv_string

    names, cols = [], []
    for c in table.columns:
        if c.is_time:
            iso = epoch_array_to_iso(c.as_float(), None, "")
            dates, times = [], []
            for s in iso:
                if not s:
                    dates.append("")
                    times.append("")
                    continue
                h, m, sec = int(s[11:13]), s[14:16], s[17:19]
                dates.append(s[:10])
                times.append(f"{h % 12 or 12}:{m}:{sec} {'am' if h < 12 else 'pm'}")
            if c.name == "time":
                names += ["date", "time"]
            else:
                names += [c.name[:6] + "_date", c.name[:6] + "_time"]
            cols += [dates, times]
            continue
        name = {"longitude": "X", "latitude": "Y"}.get(c.name, c.name)
        names.append(name[:9] if len(name) > 9 else name)
        if c.is_string:
            cols.append([to_nccsv_string(s, ascii_only=True) for s in c.values.tolist()])
        else:
            cols.append(numeric_strings(c, "-9999.0" if c.dtype in FLOAT_TYPES else "-9999"))
    lines = [",".join(names)] + [",".join(r) for r in zip(*cols)]
    return Output(("\n".join(lines) + "\n").encode("iso-8859-1", "replace"),
                  "text/csv;charset=ISO-8859-1", ".csv")
