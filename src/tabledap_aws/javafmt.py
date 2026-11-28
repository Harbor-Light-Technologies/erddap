"""Formatting that reproduces what ERDDAP (Java) writes, byte for byte.

ERDDAP writes numbers with Java's Float.toString/Double.toString and strings
with its own String2.toJson / toSVString helpers.  Clients parse these, and
some compare text, so the rules are copied here rather than approximated.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np

# ---------------------------------------------------------------- numbers


def _java_from_shortest(s: str) -> str:
    """Convert a shortest-repr decimal string to Java's toString layout."""
    sign, digits, exp = Decimal(s).as_tuple()
    digs = "".join(map(str, digits)).lstrip("0")
    if not digs:
        return "-0.0" if sign else "0.0"
    stripped = digs.rstrip("0")
    exp += len(digs) - len(stripped)
    digs = stripped
    e = len(digs) + exp - 1  # scientific exponent
    neg = "-" if sign else ""
    if -3 <= e < 7:
        if exp >= 0:
            return f"{neg}{digs}{'0' * exp}.0"
        point = len(digs) + exp
        if point > 0:
            return f"{neg}{digs[:point]}.{digs[point:]}"
        return f"{neg}0.{'0' * (-point)}{digs}"
    return f"{neg}{digs[0]}.{digs[1:] or '0'}E{e}"


def java_double(x: float) -> str:
    """Java Double.toString."""
    x = float(x)
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "Infinity" if x > 0 else "-Infinity"
    return _java_from_shortest(repr(x))


def java_float(x) -> str:
    """Java Float.toString (shortest digits that round-trip as a 32-bit float)."""
    f = np.float32(x)
    if np.isnan(f):
        return "NaN"
    if np.isinf(f):
        return "Infinity" if f > 0 else "-Infinity"
    return _java_from_shortest(np.format_float_scientific(f, unique=True))


def format_float_array(values: np.ndarray, is_float32: bool) -> list[str]:
    """Vectorised java_float/java_double.  NaN becomes 'NaN'."""
    if values.size == 0:
        return []
    arr = values.astype(np.float32 if is_float32 else np.float64, copy=False)
    out = arr.astype("U32").tolist()  # numpy prints shortest repr, mostly Java's layout
    absv = np.abs(arr.astype(np.float64))
    with np.errstate(invalid="ignore"):
        odd = ~((absv >= 1e-3) & (absv < 1e7)) & (absv != 0)
    scalar = java_float if is_float32 else java_double
    for i in np.flatnonzero(odd).tolist():
        out[i] = scalar(arr[i])
    if np.signbit(arr).any():
        for i in np.flatnonzero((arr == 0) & np.signbit(arr)).tolist():
            out[i] = "-0.0"
    return out


def json_number(java_str: str) -> str:
    """String2.toJson(double): Java's digits minus a trailing '.0'; NaN -> null."""
    if java_str in ("NaN", "Infinity", "-Infinity"):
        return "null"
    return java_str[:-2] if java_str.endswith(".0") else java_str


def das_number(java_str: str) -> str:
    """OPeNDAP .das style: 1.4902299E9 -> 1.4902299e+9."""
    if "E" not in java_str:
        return java_str
    mant, exp = java_str.split("E")
    return f"{mant}e{'' if exp.startswith('-') else '+'}{exp}"


# ---------------------------------------------------------------- strings


def to_json_string(s, first_u: int = 127, encode_newline: bool = True) -> str:
    """String2.toJson: quoted, backslash-escaped; chars >= first_u as \\uhhhh."""
    if s is None:
        return "null"
    out = ['"']
    for ch in s:
        o = ord(ch)
        if o < 32 or o >= first_u:
            if ch == "\f":
                out.append("\\f")
            elif ch == "\n":
                out.append("\\n" if encode_newline else "\n")
            elif ch == "\r":
                out.append("\\r")
            elif ch == "\t":
                out.append("\\t")
            elif ch == "\b":
                pass
            elif o > 0xFFFF:  # Java strings are UTF-16
                o -= 0x10000
                out.append("\\u%04x\\u%04x" % (0xD800 + (o >> 10), 0xDC00 + (o & 0x3FF)))
            else:
                out.append("\\u%04x" % o)
        elif ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _plain_ascii(s: str) -> bool:
    return s.isascii() and s.isprintable() and "\\" not in s and '"' not in s


def to_sv_string(s: str, first_u: int = 127) -> str:
    """String2.toSVString: bare if safe, otherwise a JSON-style quoted string."""
    if not s:
        return ""
    if _plain_ascii(s) and "," not in s and s[0] != " " and s[-1] != " " and first_u >= 127:
        return s
    for ch in s:
        o = ord(ch)
        if o < 32 or ch in ',\\"' or o >= first_u:
            return to_json_string(s, first_u)
    if s[0] == " " or s[-1] == " ":
        return to_json_string(s, first_u)
    return s


def from_json_string(s: str) -> str:
    """String2.fromJson: undo backslash escapes (surrounding quotes optional).

    As in ERDDAP, an escape it doesn't know (such as the \\d of a regular expression) is kept
    with its backslash, so  "\\d+"  and  "\\\\d+"  both give the regex  \\d+ .
    """
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    if "\\" not in s:
        return s
    simple = {"f": "\f", "n": "\n", "r": "\r", "t": "\t", "?": "?", "\\": "\\", "/": "/",
              '"': '"', "'": "'"}
    octal, hexd = "01234567", "0123456789abcdefABCDEF"
    out = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i == n - 1:  # a lone backslash at the end stands for itself
            out.append("\\")
            break
        c = s[i + 1]
        if c in simple:
            out.append(simple[c])
            i += 2
        elif c in "abv":
            i += 2
        elif c in octal and i + 3 < n and s[i + 2] in octal and s[i + 3] in octal:
            out.append(chr(int(s[i + 1:i + 4], 8)))
            i += 4
        elif c == "x" and i + 3 < n and s[i + 2] in hexd and s[i + 3] in hexd:
            out.append(chr(int(s[i + 2:i + 4], 16)))
            i += 4
        elif c == "u" and i + 5 < n and all(h in hexd for h in s[i + 2:i + 6]):
            out.append(chr(int(s[i + 2:i + 6], 16)))
            i += 6
        else:
            out.append("\\" + c)
            i += 2
    text = "".join(out)
    # join UTF-16 surrogate pairs produced by \\uD83D\\uDE00-style escapes
    try:
        return text.encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeError:
        return text


_NCCSV_CHAR = {"\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t", '"': '""'}


def to_nccsv_string(s: str, ascii_only: bool = False) -> str:
    """String2.toNccsvDataString / toNccsvAttString."""
    if not s:
        return ""
    out = []
    special = False
    for ch in s:
        o = ord(ch)
        if ch in _NCCSV_CHAR:
            out.append(_NCCSV_CHAR[ch])
        elif o < 32 or (ascii_only and o > 126) or (not ascii_only and 127 <= o < 160):
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
        if ch in ',"':
            special = True
    body = "".join(out)
    if special or s[0] == " " or s[-1] == " " or s == "null":
        return f'"{body}"'
    return body


_HTML = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", " ": "&nbsp;"}
# Java's XML.encodeAsHTML uses named entities for Latin-1 characters.
import html.entities as _ent  # noqa: E402

_LATIN1_NAMES = {cp: name for name, cp in _ent.name2codepoint.items() if 160 <= cp <= 255}


def encode_html(s: str) -> str:
    """XML.encodeAsHTMLAttribute-like encoding used by .htmlTable."""
    out = []
    for ch in s:
        o = ord(ch)
        if ch in _HTML:
            out.append(_HTML[ch])
        elif o < 32:
            out.append(ch if ch in "\n\t" else "")
        elif o < 127:
            out.append(ch)
        elif o in _LATIN1_NAMES:
            out.append(f"&{_LATIN1_NAMES[o]};")
        else:
            out.append("&#x%x;" % o)
    return "".join(out)


def encode_xml(s: str) -> str:
    """XML.encodeAsXML: only the five XML entities (plus tab as &#9;)."""
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;").replace("'", "&#39;").replace("\t", "&#9;")
    )
