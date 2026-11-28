"""Graphs (.png, .pdf and size variants) and .kml.

ERDDAP draws graphs with its own Java plotting code.  These are drawn with matplotlib,
honouring the same display commands (.draw .vars .marker .color .xRange .yRange .size
.bgColor .legend), so the image content matches but not pixel for pixel.
"""
from __future__ import annotations

import io

import numpy as np

from ..errors import QueryError
from ..javafmt import encode_xml
from ..model import ResultTable
from .base import Output, WriteContext, numeric_strings, time_strings

# name -> (width, height)   [ERDDAP messages.xml imageWidths/imageHeights, pdfWidths/pdfHeights]
SIZES = {".smallPng": (240, 320), ".png": (360, 440), ".largePng": (720, 800),
         ".transparentPng": (360, 440), ".smallPdf": (300, 380), ".pdf": (600, 680),
         ".largePdf": (900, 980)}
_MARKERS = {1: "None", 2: "+", 3: "s", 4: "s", 5: "o", 6: "o", 7: "^", 8: "^", 9: "s", 10: "o"}
_FILLED = {4, 6, 8, 9, 10}


def _range(spec: str | None):
    """.xRange=min|max|ascending|scale -> (min, max, ascending, log)."""
    parts = (spec or "").split("|")
    get = lambda i: parts[i] if len(parts) > i else ""  # noqa: E731

    def num(s):
        try:
            return float(s)
        except ValueError:
            return None

    return num(get(0)), num(get(1)), get(2).lower() != "false", get(3).lower() == "log"


def write_image(table: ResultTable, ctx: WriteContext) -> Output:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    d = ctx.display
    names = [s for s in d.get(".vars", "").split("|") if s]
    if not names:
        # ERDDAP's defaults: a lon/lat map if both are present, else a time series, else the
        # first two numeric variables.  String variables can't be plotted.
        numeric = [c.name for c in table.columns if not c.is_string or c.is_time]
        if "longitude" in numeric and "latitude" in numeric:
            rest = [n for n in numeric if n not in ("longitude", "latitude", "time")]
            names = ["longitude", "latitude"] + rest[:1]
            d = {".draw": "markers", **d}
        elif "time" in numeric:
            names = ["time"] + [n for n in numeric if n != "time"][:1]
        else:
            names = numeric[:2]
    cols = [table.col(n) for n in names[:3]]
    if any(c is None for c in cols):
        raise QueryError(".vars names a variable that isn't in the results variables.")
    if len(cols) < 2:
        raise QueryError("To make a graph, the request must include at least 2 numeric or time "
                         "variables (the X and Y axes).")
    x, y = cols[0], cols[1]
    color_col = cols[2] if len(cols) > 2 else None
    if y.is_string or (x.is_string and not x.is_time):
        raise QueryError("The X and Y axis variables for a graph must be numeric or time variables.")
    w, h = SIZES[ctx.file_type]
    size = d.get(".size", "").split("|")
    if len(size) == 2 and all(s.isdigit() for s in size):
        w, h = min(int(size[0]), 4000), min(int(size[1]), 4000)
    transparent = ctx.file_type == ".transparentPng"
    dpi = 100
    fig, ax = plt.subplots(figsize=(w / dpi, h / dpi), dpi=dpi)
    try:
        bg = d.get(".bgColor", "")
        if bg.lower().startswith("0x") and len(bg) >= 8:
            ax.set_facecolor("#" + bg[-6:])
        xv, yv = x.as_float(), y.as_float()
        if x.is_time:
            xv = xv.astype("datetime64[s]") if np.isfinite(xv).all() else np.where(
                np.isfinite(xv), xv, 0).astype("datetime64[s]")
        if y.is_time:
            yv = yv.astype("datetime64[s]")
        draw = d.get(".draw", "markers" if color_col is not None else "linesAndMarkers")
        color = d.get(".color", "0x000000")
        color = "#" + color[-6:] if color.lower().startswith("0x") else "#000000"
        mk = d.get(".marker", "5|5").split("|")
        mtype = int(mk[0]) if mk[0].isdigit() else 5
        msize = float(mk[1]) if len(mk) > 1 and mk[1].replace(".", "").isdigit() else 5
        marker = _MARKERS.get(mtype, "o")
        fill = color if mtype in _FILLED else "none"
        if color_col is not None and draw == "markers" and not color_col.is_string:
            cv = color_col.as_float()
            sc = ax.scatter(xv, yv, c=cv, s=msize ** 2, marker=marker if marker != "None" else "o",
                            cmap="rainbow")
            cb = fig.colorbar(sc, ax=ax, orientation="horizontal", pad=0.18)
            cb.set_label(_label(color_col), fontsize=7)
            cb.ax.tick_params(labelsize=6)
        elif draw == "lines":
            ax.plot(xv, yv, "-", color=color, linewidth=1)
        elif draw == "sticks":
            ax.vlines(xv, 0, yv, color=color, linewidth=1)
        elif draw == "markers":
            ax.plot(xv, yv, linestyle="None", marker=marker, markersize=msize, color=color,
                    markerfacecolor=fill)
        else:
            ax.plot(xv, yv, "-", marker=marker, markersize=msize, color=color, linewidth=1,
                    markerfacecolor=fill)
        for spec, setter, inv, scale in ((d.get(".xRange"), ax.set_xlim, ax.invert_xaxis, ax.set_xscale),
                                         (d.get(".yRange"), ax.set_ylim, ax.invert_yaxis, ax.set_yscale)):
            lo, hi, ascending, log = _range(spec)
            if log:
                scale("log")
            if lo is not None or hi is not None:
                setter(lo, hi)
            if not ascending:
                inv()
        if x.is_time:
            loc = mdates.AutoDateLocator(maxticks=5)
            ax.xaxis.set_major_locator(loc)
            ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
        ax.set_xlabel(_label(x), fontsize=8)
        ax.set_ylabel(_label(y), fontsize=8)
        ax.tick_params(labelsize=7)
        ax.xaxis.get_offset_text().set_fontsize(7)
        ax.grid(True, color="#d0d0d0", linewidth=0.5)
        if d.get(".legend", "Bottom").lower() != "off" and not transparent:
            g = table.global_attrs
            title = g["title"].as_str() if "title" in g else ctx.dataset_id
            inst = g["institution"].as_str() if "institution" in g else ""
            fig.suptitle(title[:80], fontsize=8, x=0.02, ha="left")
            fig.text(0.02, 0.005, f"Data courtesy of {inst}"[:90], fontsize=6, ha="left", va="bottom")
        if transparent:
            ax.set_axis_off()
            fig.subplots_adjust(0, 0, 1, 1)
        else:
            fig.tight_layout(rect=(0, 0.02, 1, 0.96))
        buf = io.BytesIO()
        is_pdf = ctx.file_type.endswith("Pdf") or ctx.file_type == ".pdf"
        fig.savefig(buf, format="pdf" if is_pdf else "png", dpi=dpi, transparent=transparent)
    finally:
        plt.close(fig)
    if is_pdf:
        return Output(buf.getvalue(), "application/pdf", ".pdf")
    return Output(buf.getvalue(), "image/png", ".png")


def _label(col) -> str:
    a = col.attrs.get("long_name")
    name = a.as_str() if a else col.name
    if col.is_time:
        return f"{name} (UTC)"
    return f"{name} ({col.units})" if col.units else name


def write_kml(table: ResultTable, ctx: WriteContext) -> Output:
    lon, lat = table.col("longitude"), table.col("latitude")
    if lon is None or lat is None:
        raise QueryError("Requests for .kml files must include the longitude and latitude "
                         "variables.")
    g = table.global_attrs
    title = g["title"].as_str() if "title" in g else ctx.dataset_id
    lon_s, lat_s = numeric_strings(lon, ""), numeric_strings(lat, "")
    alt = table.col("altitude")
    alt_s = numeric_strings(alt, "0") if alt is not None else None
    others = [c for c in table.columns if c.name not in ("longitude", "latitude")]
    cells = [time_strings(c) if c.is_time else
             (c.values.tolist() if c.is_string else numeric_strings(c, "")) for c in others]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<kml xmlns="http://www.opengis.net/kml/2.2">', "<Document>",
           f"  <name>{encode_xml(title)}</name>",
           f"  <description><![CDATA[Data from {ctx.erddap_url}/tabledap/{ctx.dataset_id}.html]]>"
           "</description>",
           '  <Style id="BUOY"><IconStyle><scale>0.6</scale></IconStyle></Style>']
    for i in range(table.nrows):
        if not lon_s[i] or not lat_s[i]:
            continue
        rows = "".join(f"<br />{encode_xml(c.name)} = {encode_xml(str(cells[k][i]))}"
                       for k, c in enumerate(others))
        z = alt_s[i] if alt_s else "0"
        out += ["  <Placemark>",
                f"    <name>Lat={lat_s[i]}, Lon={lon_s[i]}</name>",
                f"    <description><![CDATA[{rows[6:]}]]></description>",
                "    <styleUrl>#BUOY</styleUrl>",
                f"    <Point><coordinates>{lon_s[i]},{lat_s[i]},{z}</coordinates></Point>",
                "  </Placemark>"]
    out += ["</Document>", "</kml>"]
    return Output(("\n".join(out) + "\n").encode("utf-8"),
                  "application/vnd.google-earth.kml+xml;charset=UTF-8", ".kml")
