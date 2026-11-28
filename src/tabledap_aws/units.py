"""UDUNITS -> UCUM unit strings: a port of ERDDAP's Units2.udunitsToUcum.

ISO 19115 documents give each variable's units in UCUM (e.g. degree_C -> Cel, m s-1 -> m.s-1).
The lookup table (data/UdunitsToUcum.properties) is ERDDAP's own, Apache License 2.0.
"""
from __future__ import annotations

import functools
import os
import re
from decimal import Decimal

_METRIC_NAME = ["yotta", "zetta", "exa", "peta", "tera", "giga", "mega", "kilo", "hecto", "deka",
                "deci", "centi", "milli", "micro", "nano", "pico", "femto", "atto", "zepto",
                "yocto", "µ"]
_METRIC_ACRONYM = ["Y", "Z", "E", "P", "T", "G", "M", "k", "h", "da", "d", "c", "m", "u", "n", "p",
                   "f", "a", "z", "y", "u"]
# <udunitsToUcum> in ERDDAP's messages.xml
_WHOLE = {"degrees +E": "deg{east}", "degrees (+E)": "deg{east}", "degrees-east": "deg{east}",
          "degrees east": "deg{east}", "degrees +N": "deg{north}", "degrees (+N)": "deg{north}",
          "degrees-north": "deg{north}", "degrees north": "deg{north}"}
_BRACED = {"8 bits, encoded", "biomass density unit per abundance unit", "level", "link",
           "local time", "mean", "mm water per 1.38m soil (0 to 7 layers)", "sigma", "sigma_level",
           "site", "Standardized Units of Relative Dry and Wet", "Total Scale",
           "varies by taxon/group (see description)"}
_SINCE_UNITS = {"ms": "ms", "msec": "ms", "msecs": "ms", "millis": "ms", "millisecond": "ms",
                "milliseconds": "ms", "s": "s", "sec": "s", "secs": "s", "second": "s",
                "seconds": "s", "m": "min", "min": "min", "mins": "min", "minute": "min",
                "minutes": "min", "h": "h", "hr": "h", "hrs": "h", "hour": "h", "hours": "h",
                "d": "d", "day": "d", "days": "d", "month": "mo", "months": "mo", "mon": "mo",
                "mons": "mo", "yr": "a", "yrs": "a", "year": "a", "years": "a"}


@functools.lru_cache(maxsize=1)
def _table() -> dict[str, str]:
    path = os.path.join(os.path.dirname(__file__), "data", "UdunitsToUcum.properties")
    out: dict[str, str] = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip():
                out[k.strip()] = v.strip()
    return out


def _something2(s: str | None) -> bool:
    if not s or not s.strip():
        return False
    return s.strip().lower() not in (".", "-", "?", "n/a", "na", "nd", "none", "none.",
                                     "not applicable", "null", "unknown", "unspecified", "...",
                                     "???")


def _one(ud: str) -> str:
    """Units2.oneUdunitsToUcum: one term, perhaps with a metric prefix."""
    old = ud
    if not _something2(ud):
        return ""
    ud = ud.strip()
    table = _table()
    if ud in table:
        return table[ud]
    for names in (_METRIC_NAME, _METRIC_ACRONYM):
        for name, acronym in zip(names, _METRIC_ACRONYM):
            if ud.startswith(name):
                rest = ud[len(name):]
                if not rest:
                    return acronym + "{count}"
                new = table.get(rest)
                if new and new.strip():
                    return acronym + new
    return "{" + old + "}"


def _is_letter(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or (ord(ch) >= 0xC0 and ch.isalpha()) \
        or ch in "µ°"


def _rational(d: float) -> tuple[int, int]:
    """String2.toRational: d = mantissa * 10^exponent with an integer mantissa."""
    if d == 0:
        return 0, 0
    sign, digits, exp = Decimal(repr(d)).as_tuple()
    while len(digits) > 1 and digits[-1] == 0:
        digits = digits[:-1]
        exp += 1
    mant = int("".join(map(str, digits))) * (-1 if sign else 1)
    if abs(mant) > 2147483647:
        return mant, 2147483647
    return mant, exp


@functools.lru_cache(maxsize=2048)
def udunits_to_ucum(udunits: str | None) -> str | None:
    if udunits is None:
        return None
    ud = udunits.strip()
    if not _something2(ud):
        return ""
    if ud in _WHOLE:
        return _WHOLE[ud]
    ud = ud.replace(" since analysis", "")
    since = ud.lower().find(" since ")
    if since > 0:
        base = _SINCE_UNITS.get(ud[:since].strip().lower())
        u = base if base else udunits_to_ucum(ud[:since])
        date = ud[since + 7:]
        from .writers.metadata_shims import Calendar2

        iso = Calendar2.tryToIsoString(date)
        return u + "{since " + (iso if iso else date) + "}"
    if "yy" in ud:
        return "{" + ud + "}"
    for a, b in (("**", "^"), ("<sup>", ""), ("</sup>", ""), ("_per_", " per ")):
        ud = ud.replace(a, b)
    if ud in _BRACED:
        return "{" + ud + "}"
    if ud == "1-12":
        return "mo"
    if ud == "1-31":
        return "d"
    ud = ud.replace("atomosphere", "atmosphere").replace("Centimeter", "centimeter")
    if ud == "count per 85 centimeter^2 per day":
        return "{count}.(85.cm2)-1.d-1"
    for a, b in (("cubic kilometers", "km3"), ("cubic kilometer", "km3"), ("cubic meters", "m3"),
                 ("cubic meter", "m3")):
        ud = ud.replace(a, b)
    if ud.find(" C") > 0:
        for a in ("deg C", "degree C", "degrees C"):
            ud = ud.replace(a, "degree_C")
    if ud in ("dd", "dd (01 to 31)", "day_of_year"):
        return "d"
    if ud.startswith("decimal"):
        ud = ud[7:].strip()
    special = {
        "degrees (+E)": "deg{east}", "degrees-east": "deg{east}", "degrees (+N)": "deg{north}",
        "degrees-north": "deg{north}",
        "Degrees, Oceanographic Convention, 0=toward N, 90=toward E": "deg{true}",
        "degrees (clockwise from true north)": "deg{true}",
        "degrees (clockwise towards true north)": "deg{true}",
        "degree(azimuth)": "deg{azimuth}", "Degrees(azimuth)": "deg{azimuth}",
        "degrees(azimuth)": "deg{azimuth}",
        "degree(clockwise from bow)": "deg{clockwise from bow}",
        "degree (clockwise from bow)": "deg{clockwise from bow}",
        "degrees (clockwise from bow)": "deg{clockwise from bow}",
    }
    if ud in special:
        return special[ud]
    if ud.startswith("four digit "):
        ud = ud[11:]
    if ud.startswith("dyn-"):
        ud = "dynamic " + ud[4:]
    if ud in ("(0 - 1)", "frac.", "fraction (between 0 and 1)", "none (fraction)"):
        return "1"
    if ud == "gram per one tenth meter^2":
        return "g.m-2.10-2"
    ud = ud.replace("MM:SS", "mm:ss")
    if ud.startswith("HH"):
        return "{" + ud + "}"
    ud = ud.replace("Kilo", "kilo").replace("Kg", "kg").replace("Km", "km")
    if ud == "mb":
        return "mbar"
    ud = ud.replace("micro-", "micro")
    special = {"MM/HR": "mm.h-1", "mm/mn": "mm.mo-1", "mm (01 to 12)": "mo"}
    if ud in special:
        return special[ud]
    if ud.startswith("molm-2"):
        ud = "mol m-2 " + ud[6:]
    special = {"nominal day": "d", "number of cells": "{count}", "number of observations": "{count}",
               "Obs count": "{count}", "observations": "{count}", "numeric": "1", "pa": "Pa"}
    if ud in special:
        return special[ud]
    for a, b in (("parts per 1000000", "ppm"), ("parts per million", "ppm"), ("percentage", "%"),
                 ("percent", "%"), ("photon flux", "photon_flux")):
        ud = ud.replace(a, b)
    ud = re.sub("practical salinity units", "PSU", ud, flags=re.I)
    if ud in ("PSS-78", "PSS_78"):
        return "{PSS_78}"
    ud = ud.replace("psu-m", "PSU m")
    if ud in ("per mil relative to NIST SRM 3104a", "ppm relative to NIST SRM 3104a"):
        return "[ppm].{relative to NIST SRM 3104a}"
    for a, b in (("square centimeters", "cm2"), ("square centimeter", "cm2"),
                 ("square kilometers", "km2"), ("square kilometer", "km2"),
                 ("square meters", "m2"), ("square meter", "m2")):
        ud = ud.replace(a, b)
    if ud.startswith("two digit "):
        ud = ud[10:]
    if ud.lower() == "unitless":
        return "1"
    if ud == "volts (0-5 FSO)":
        return "V"
    if ud.startswith("W/M"):
        ud = "W/m" + ud[3:]

    out: list[str] = []
    ucum = lambda: "".join(out)  # noqa: E731
    n = len(ud)
    divide = False
    po = 0
    while po < n:
        ch = ud[po]
        if ch == "{":
            po2 = po + 1
            while po2 < n and ud[po2] != "}":
                po2 += 1
            out.append(ud[po:po2 + 1])
            po = po2 + 1
            continue
        if po <= n - 3 and ud[po:po + 3].lower() == "per" and (
                po + 3 == n or not _is_letter(ud[po + 3])):
            divide = not divide
            po += 3
            continue
        if _is_letter(ch):
            po2 = po + 1
            while po2 < n and (
                    _is_letter(ud[po2]) or ud[po2] == "_" or ud[po2].isdigit()
                    or (ud[po2] == "-" and po2 + 1 < n and ud[po2 + 1].isdigit())
                    or (ud[po2] == "^" and po2 + 1 < n and (ud[po2 + 1] == "-" or ud[po2 + 1].isdigit()))):
                po2 += 1
            t = ud[po:po2].replace("^", "")
            po = po2
            first = len(t)
            while first >= 1 and t[first - 1].isdigit():
                first -= 1
            if first < len(t) and first >= 1 and t[first - 1] == "-":
                first -= 1
            exponent, t = t[first:], t[:first]
            tu = _one(t)
            if tu and ucum() == "1.":
                out.clear()
            out.append(tu)
            if exponent:
                if divide:
                    exponent = exponent[1:] if exponent[0] == "-" else "-" + exponent
                    divide = False
                out.append(exponent)
            elif divide:
                out.append("-1")
                divide = False
            continue
        if ch == "-" or ch.isdigit():
            po2 = po + 1
            while po2 < n and ud[po2].isdigit():
                po2 += 1
            has_dot = has_e = False
            if po2 < n - 1 and ud[po2] == "." and ud[po2 + 1].isdigit():
                has_dot = True
                po2 += 2
                while po2 < n and ud[po2].isdigit():
                    po2 += 1
            if po2 < n - 1 and ud[po2].lower() == "e" and (ud[po2 + 1] == "-" or ud[po2 + 1].isdigit()):
                has_e = True
                po2 += 2
                while po2 < n and ud[po2].isdigit():
                    po2 += 1
            num = ud[po:po2]
            po = po2
            if has_dot or has_e or divide:
                try:
                    d = float(num)
                except ValueError:
                    out.append(num)
                    continue
                if divide:
                    d = 1 / d if d else float("nan")
                    divide = False
                if d != d:
                    out.append(num)
                    continue
                mant, exp = _rational(d)
                if exp == 2147483647:
                    out.append(num)
                elif exp == 0:
                    out.append(str(mant))
                elif mant == 1:
                    out.append(f"10^{exp}")
                else:
                    out.append(f"{mant}.10^{exp}")
            else:
                out.append(num)
            continue
        if ch in " *.·":
            po += 1
            if out and not ucum().endswith("."):
                out.append(".")
            continue
        if ch == "/":
            po += 1
            divide = not divide
            if out and not ucum().endswith("."):
                out.append(".")
            continue
        if ch == '"':
            po += 1
            out.append("''")
            continue
        if ch == "#":
            po += 1
            out.append("{count}")
            continue
        out.append(ch)
        po += 1
    s = ucum()
    if s.startswith("m.m."):
        return "m2." + s[4:]
    for opener, closer in ((".(", ")"), (".[", "]")):
        ppo = s.find(opener)
        if ppo > 0 and s.find(opener[1], ppo + 2) < 0 and s.endswith(closer) \
                and s[:ppo] == s[ppo + 2:-1]:
            return s[:ppo]
    return s
