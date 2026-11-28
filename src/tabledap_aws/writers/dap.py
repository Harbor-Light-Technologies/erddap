"""OPeNDAP (DAP2) responses: .dds, .das and the binary .dods."""
from __future__ import annotations

import struct

import numpy as np

from ..javafmt import das_number
from ..model import DAP_TYPE, Attr, ResultTable, sorted_attrs
from .base import Output, WriteContext, attr_java_strings, with_history
from ..timeutil import now_iso


def dds_text(table: ResultTable) -> str:
    lines = ["Dataset {", "  Sequence {"]
    lines += [f"    {DAP_TYPE[c.dtype]} {c.name};" for c in table.columns]
    lines += ["  } s;", "} s;"]
    return "\n".join(lines) + "\n"


def write_dds(table: ResultTable, ctx: WriteContext) -> Output:
    return Output(dds_text(table).encode("iso-8859-1"), "text/plain;charset=ISO-8859-1", ".dds",
                  _dap_headers("dods_dds"))


def _dap_headers(description: str) -> dict:
    return {"XDODS-Server": "dods/3.7", "Content-Description": description}


_DAS_TYPE = {"byte": "Byte", "ubyte": "Byte", "short": "Int16", "ushort": "UInt16", "int": "Int32",
             "uint": "UInt32", "long": "Float64", "ulong": "Float64", "float": "Float32",
             "double": "Float64"}


def _das_string(s: str) -> str:
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\n":
            out.append("\n")
        elif ord(ch) < 32:
            out.append("")
        else:
            out.append(ch)
    return "".join(out)


def _das_attr(name: str, a: Attr) -> str:
    if a.is_string:
        return f'    String {name} "{_das_string(a.as_str())}";'
    if a.dtype == "ubyte":  # DAP2 bytes are printed signed
        vals = [str(int(np.int8(np.uint8(v)))) for v in a.values]
    elif a.dtype in ("long", "ulong"):
        vals = [str(int(v)) for v in a.values]
    else:
        vals = [das_number(s) for s in attr_java_strings(a)]
    return f"    {_DAS_TYPE[a.dtype]} {name} {', '.join(vals)};"


def das_text(columns, global_attrs: dict[str, Attr]) -> str:
    """columns: iterable of (name, dtype, attrs)."""
    lines = ["Attributes {", " s {"]
    for name, dtype, attrs in columns:
        attrs = dict(attrs)
        if dtype in ("byte", "ubyte"):
            attrs["_Unsigned"] = Attr("String", ["true" if dtype == "ubyte" else "false"])
        lines.append(f"  {name} {{")
        lines += [_das_attr(k, a) for k, a in sorted_attrs(attrs)]
        lines.append("  }")
    lines += [" }", "  NC_GLOBAL {"]
    lines += [_das_attr(k, a) for k, a in sorted_attrs(global_attrs)]
    lines += ["  }", "}"]
    return "\n".join(lines) + "\n"


def write_das(ctx: WriteContext) -> Output:
    """The .das describes the whole dataset; the query is ignored (as in ERDDAP)."""
    ds = ctx.dataset
    cols = [(v.name, v.dtype, ds.var_attrs(v)) for v in ds.variables]
    text = das_text(cols, with_history(ds.combined_global_attrs(), ctx, now_iso()))
    return Output(text.encode("iso-8859-1", "replace"), "text/plain;charset=ISO-8859-1", ".das",
                  _dap_headers("dods_das"))


def write_dods(table: ResultTable, ctx: WriteContext) -> Output:
    """DAP2 binary: the DDS, 'Data:', then XDR-encoded rows of the sequence."""
    n = table.nrows
    encoders = []
    for c in table.columns:
        t = DAP_TYPE[c.dtype]
        if t == "String":
            encoders.append(("s", [s.encode("iso-8859-1", "replace") for s in c.values.tolist()]))
        elif c.dtype in ("long", "ulong"):
            # ERDDAP declares 64-bit integers as Float64 but sends the integer's own 8 bytes.
            # Reproduced as-is so responses are byte-identical (see docs/COMPATIBILITY.md).
            encoders.append(("b", c.values.astype(">i8" if c.dtype == "long" else ">u8").tobytes(), 8))
        elif t == "Float64":
            encoders.append(("b", c.values.astype(">f8").tobytes(), 8))
        elif t == "Float32":
            encoders.append(("b", c.values.astype(">f4").tobytes(), 4))
        elif t == "Byte":  # one byte, padded to a 4-byte XDR unit
            raw = np.zeros((n, 4), dtype=np.uint8)
            raw[:, 0] = c.values.astype(np.int64).astype(np.uint8)
            encoders.append(("b", raw.tobytes(), 4))
        elif t in ("Int16", "Int32"):
            encoders.append(("b", c.values.astype(">i4").tobytes(), 4))
        else:  # UInt16 / UInt32
            encoders.append(("b", c.values.astype(">u4").tobytes(), 4))
    out = bytearray(dds_text(table).encode("iso-8859-1"))
    out += b"\nData:\n"
    start = b"\x5a\x00\x00\x00"
    for i in range(n):
        out += start
        for enc in encoders:
            if enc[0] == "s":
                b = enc[1][i]
                out += struct.pack(">i", len(b)) + b + b"\x00" * (-len(b) % 4)
            else:
                w = enc[2]
                out += enc[1][i * w : (i + 1) * w]
    out += b"\xa5\x00\x00\x00"
    return Output(bytes(out), "application/octet-stream", ".dods", _dap_headers("dods_data"))
