"""Stand-ins for the ERDDAP (Java) classes used by the translated metadata writers.

`_erddap_metadata.py` is ERDDAP's own FGDC / ISO 19115-2 / Croissant code translated
statement-for-statement.  It calls things like `XML.encodeAsXML(...)`,
`String2.isSomething(...)` and `edv.destinationMinDouble()`.  This module provides those
names with the same behaviour, backed by this project's Dataset objects.
"""
from __future__ import annotations

import re
import threading
from datetime import datetime, timezone

from .. import ERDDAP_VERSION_FULL
from ..errors import QueryError
from ..javafmt import java_double, java_float, json_number, to_json_string
from ..model import FLOAT_TYPES, STRING_TYPES, Attr, sorted_attrs
from ..timeutil import epoch_to_iso, is_iso_date, iso_to_epoch

__all__ = ["J", "XML", "String2", "Calendar2", "Math2", "EDStatic", "Float", "Double",
           "StringArray", "EDD", "FileCategory", "Message", "Math", "ISO_VERSION",
           "TranslateMessages", "EDV", "Arrays", "SSR"]


class JFloat(float):
    """A Java `float`: prints with float (32-bit) digits when joined to a string."""


def jstr(x) -> str:
    if x is None:
        return "null"
    if isinstance(x, str):
        return x
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, JFloat):
        return java_float(x)
    if isinstance(x, float):
        return java_double(x)
    return str(x)


class _StringBuilder:
    def __init__(self, initial=""):
        self.parts = [jstr(initial)] if initial != "" else []

    def append(self, x):
        self.parts.append(jstr(x))
        return self

    def toString(self):  # noqa: N802
        return "".join(self.parts)

    def length(self):
        return len(self.toString())


class StringArray(list):
    def size(self):
        return len(self)

    def get(self, i):
        return self[i]

    def add(self, x):
        self.append(x)

    def remove(self, i):
        del self[i]

    def indexOf(self, x):  # noqa: N802
        return self.index(x) if x in self else -1

    def addAll(self, other):  # noqa: N802
        self.extend(other)

    @staticmethod
    def fromCSVNoBlanks(s):  # noqa: N802
        return StringArray(p for p in (x.strip() for x in _csv_split(s or "")) if p)


def _csv_split(s: str) -> list[str]:
    """StringArray.arrayFromCSV: comma-separated, with optional double-quoted items."""
    out, cur, in_q, i = [], [], False, 0
    while i < len(s):
        ch = s[i]
        if ch == '"':
            if in_q and s[i + 1:i + 2] == '"':
                cur.append('"')
                i += 1
            else:
                in_q = not in_q
        elif ch == "," and not in_q:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur).strip())
    return out


def _java_trim(s: str) -> str:
    return s.strip("".join(chr(i) for i in range(33)))


_STRING_METHODS = {
    "equals": lambda s, o: s == o,
    "equalsIgnoreCase": lambda s, o: o is not None and s.lower() == o.lower(),
    "length": lambda s: len(s),
    "isEmpty": lambda s: len(s) == 0,
    "startsWith": lambda s, p: s.startswith(p),
    "endsWith": lambda s, p: s.endswith(p),
    "substring": lambda s, a, b=None: s[a:] if b is None else s[a:b],
    "indexOf": lambda s, x, start=0: s.find(x, start),
    "trim": _java_trim,
    "toLowerCase": lambda s: s.lower(),
    "toUpperCase": lambda s: s.upper(),
    "charAt": lambda s, i: s[i],
    "contains": lambda s, x: x in s,
    "replace": lambda s, a, b: s.replace(a, b),
    "toString": lambda s: s,
}


class J:
    """Java operators and method calls."""

    @staticmethod
    def add(a, b):
        if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
            return jstr(a) + jstr(b)
        return a + b

    @staticmethod
    def div(a, b):
        if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool):
            return int(a / b)
        return a / b

    @staticmethod
    def cast_float(x):
        import numpy as np

        return JFloat(float(np.float32(x)))

    cast_double = staticmethod(float)
    cast_int = staticmethod(int)
    cast_long = staticmethod(int)

    @staticmethod
    def call(obj, name, *args):
        if isinstance(obj, str):
            if name == "matches":
                from ..javaregex import translate

                return translate(args[0]).matches(obj)
            return _STRING_METHODS[name](obj, *args)
        if obj is None:
            raise AttributeError(f"NullPointerException: .{name}() on null")
        if isinstance(obj, list) and not hasattr(obj, name):
            return getattr(StringArray, name)(obj, *args)
        return getattr(obj, name)(*args)

    @staticmethod
    def field(obj, name):
        if name == "length":
            return len(obj)
        return getattr(obj, name)

    @staticmethod
    def instanceof(obj, cls):
        return getattr(obj, "java_class", None) == cls or cls in getattr(obj, "java_classes", ())

    @staticmethod
    def error(e):
        return e if isinstance(e, BaseException) else RuntimeError(str(e))

    @staticmethod
    def new_SimpleException(msg):  # noqa: N802
        # ERDDAP's message already starts with "Query error: "
        return QueryError(msg[len("Query error: "):] if msg.startswith("Query error: ") else msg)

    new_StringArray = staticmethod(lambda *a: StringArray(*a))  # noqa: N815
    new_ArrayList = staticmethod(lambda *a: StringArray(*a))  # noqa: N815
    new_StringBuilder = staticmethod(lambda s="": _StringBuilder(s))  # noqa: N815


# ------------------------------------------------------------------ static utility classes

_XML_ENTITIES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "\t": "&#9;"}


class XML:
    @staticmethod
    def encodeAsXML(s):  # noqa: N802
        if s is None:  # ERDDAP insists on infoUrl etc.; here a missing one becomes empty
            return ""
        out = []
        for ch in s:
            o = ord(ch)
            if ch in _XML_ENTITIES:
                out.append(_XML_ENTITIES[ch])
            elif o < 32:
                out.append(ch if ch in "\n\r" else "")
            elif o == 127:
                pass
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def encodeAsHTMLAttribute(s):  # noqa: N802
        return "".join(ch if (ch.isascii() and ch.isalnum()) else "&#x%x;" % ord(ch) for ch in s)


_NOTHING2 = {".", "-", "?", "n/a", "na", "nd", "none", "none.", "not applicable", "null", "unknown",
             "unspecified", "...", "???"}


class String2:
    ACDD_CONTACT_TYPES = ("person", "group", "institution", "position")

    @staticmethod
    def isSomething(s):  # noqa: N802
        return s is not None and any(ord(ch) > 32 for ch in s)

    @staticmethod
    def isSomething2(s):  # noqa: N802
        if not s:
            return False
        t = s.strip().lower()
        return bool(t) and t not in _NOTHING2

    @staticmethod
    def replaceAll(s, a, b):  # noqa: N802
        return s.replace(a, b)

    @staticmethod
    def split(s, sep):
        if s is None:
            return None
        return [p.strip() for p in s.split(sep)]

    @staticmethod
    def toJson(x):  # noqa: N802
        if isinstance(x, str) or x is None:
            return to_json_string(x)
        if isinstance(x, bool):
            return "true" if x else "false"
        if isinstance(x, int):
            return str(x)
        return json_number(java_double(x))

    @staticmethod
    def toJson65536(s):  # noqa: N802
        return to_json_string(s, first_u=65536)

    @staticmethod
    def log(msg):
        print(msg)

    @staticmethod
    def validateAcddContactType(value):  # noqa: N802
        if value is None:
            return None
        for t in String2.ACDD_CONTACT_TYPES:
            if t == value.lower():
                return t
        return None

    @staticmethod
    def guessAcddContactType(name):  # noqa: N802
        tests = (
            (r"(DHYRENBACH|JFPIOLLE|JLH|ZHIJIN)", "person"),
            (r".*(Center|CMEMS|GHRSST|Group|ICOADS|MEaSUREs|OBPG|Office|project|Project|SSALTO|Team).*", "group"),
            (r".*(Environment Canada|Remote Sensing Systems|University).*", "institution"),
            (r".*[A-Z]{3,}.*", "institution"),
            (r"(Dr\.? |Prof\.? |)[A-Z](\.|[a-z]*) ([A-Z]\.? |)(Ma?c|)[A-Z][a-z]+(, .+|)", "person"),
        )
        for pattern, kind in tests:
            if re.fullmatch(pattern, name, re.S):
                return kind
        return None


class Calendar2:
    @staticmethod
    def millisToIsoDateString(millis):  # noqa: N802
        return datetime.fromtimestamp(millis / 1000, timezone.utc).strftime("%Y-%m-%d")

    @staticmethod
    def tryToIsoString(s):  # noqa: N802
        """An ISO 8601 date-time for a date string in any common layout, else ""."""
        if s is None:
            return ""
        s = s.strip()
        if ";" in s:
            s = s.split(";")[0].strip()
        if s.endswith(" (original)"):
            s = s[:-11]
        if not s:
            return ""
        try:
            if is_iso_date(s):
                return epoch_to_iso(iso_to_epoch(s))
        except QueryError:
            pass
        m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", s)
        if m:
            return "%s-%s-%sT00:00:00Z" % m.groups()
        for fmt in ("%m/%d/%Y", "%d %b %Y", "%d-%b-%Y", "%b %d, %Y", "%B %d, %Y", "%Y/%m/%d",
                    "%Y"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                continue
        return ""


class Math2:
    @staticmethod
    def minMax(lo, hi, x):  # noqa: N802
        return max(lo, min(hi, x))


class Math:
    min = staticmethod(min)
    max = staticmethod(max)
    abs = staticmethod(abs)


class Float:
    @staticmethod
    def isNaN(x):  # noqa: N802
        return x != x


class Double:
    NaN = float("nan")

    @staticmethod
    def isNaN(x):  # noqa: N802
        return x != x


class FileCategory:
    DATA, IMAGE, BOTH = "DATA", "IMAGE", "BOTH"


class Message:
    QUERY_ERROR, NO_XXX_NO_LL = "QUERY_ERROR", "NO_XXX_NO_LL"


class ISO_VERSION:  # noqa: N801
    ISO19115_2, ISO19115_3_2016, ISO19139_2007 = "ISO19115_2", "ISO19115_3_2016", "ISO19139_2007"


class TranslateMessages:
    languageCodeList = ["en"]  # noqa: N815


class SSR:
    @staticmethod
    def minimalPercentEncode(s):  # noqa: N802
        if s is None:
            return ""
        out = []
        for ch in s:
            o = ord(ch)
            if ch.isalnum() or ch in "_-!.~()*":
                out.append(ch)
            elif o < 16:
                out.append("%%0%X" % o)
            elif o < 127:
                out.append("%%%X" % o)
            else:
                out.append("".join("%%%02X" % b for b in ch.encode("utf-8")))
        return "".join(out)


class Arrays:
    @staticmethod
    def asList(a):  # noqa: N802
        return list(a)


class _FileType:
    def __init__(self, name, description, info_url):
        self._n, self._d, self._u = name, description, info_url

    def getFileTypeName(self):  # noqa: N802
        return self._n

    def getTableDescription(self, language=0):  # noqa: N802
        return self._d

    def getInfoUrl(self):  # noqa: N802
        return self._u


class EDD:
    @staticmethod
    def getFileTypeOptions(is_grid, category):  # noqa: N802
        """The file types this server can produce, in ERDDAP's order (by name)."""
        from . import FILE_TYPES, NOT_IMPLEMENTED, erddap_file_type_info

        info = erddap_file_type_info()
        out = []
        for name in sorted(FILE_TYPES):
            ext, kind, desc = FILE_TYPES[name]
            if name in NOT_IMPLEMENTED or kind == "page" or name == ".kml":
                continue
            meta = info.get(name, {})
            is_image = meta.get("isImage", kind == "image")
            if (category == FileCategory.IMAGE) != is_image:
                continue
            out.append(_FileType(name, meta.get("description") or desc, meta.get("infoUrl", "")))
        return out


class _Messages:
    _TEXT = {"QUERY_ERROR": "Query error: ",
             "NO_XXX_NO_LL": "the dataset doesn't have longitude and latitude variables."}

    def get(self, key, language=0):
        return self._TEXT[key]


class _Context(threading.local):
    """Per-request values behind ERDDAP's static EDStatic fields."""

    erddap_url = ""
    server: dict = {}


_ctx = _Context()
DEFAULT_KEYWORDS = "earth science, atmosphere, ocean, biosphere, biology, environment"


class _Config:
    _ADMIN = ("adminInstitution", "adminIndividualName", "adminPosition", "adminPhone",
              "adminAddress", "adminCity", "adminStateOrProvince", "adminPostalCode",
              "adminCountry", "adminEmail")

    def __getattr__(self, name):
        server = _ctx.server or {}
        if name in self._ADMIN:
            # ERDDAP requires these in setup.xml; here they come from the catalog's server.json
            if name == "adminInstitution":
                return server.get(name) or server.get("institution") or "???"
            return server.get(name) or "???"
        if name == "baseUrl":
            m = re.match(r"^(https?://[^/]+)", _ctx.erddap_url)
            return m.group(1) if m else _ctx.erddap_url
        if name == "keywords":
            return server.get("keywords") or DEFAULT_KEYWORDS
        raise AttributeError(name)


class _EDStatic:
    config = _Config()
    messages = _Messages()
    erddapVersion = ERDDAP_VERSION_FULL  # noqa: N815
    dapVersion = "DAP/2.0"  # noqa: N815

    @property
    def preferredErddapUrl(self):  # noqa: N802
        return _ctx.erddap_url

    @staticmethod
    def erddapUrl(*args):  # noqa: N802   (request, loggedInAs, language)
        return _ctx.erddap_url

    @staticmethod
    def bilingual(language, a, b):
        return a


EDStatic = _EDStatic()


def set_context(erddap_url: str, server: dict) -> None:
    _ctx.erddap_url = erddap_url
    _ctx.server = server or {}


# ------------------------------------------------------------------ dataset stand-ins


class _PA:
    """A PrimitiveArray holding one attribute's values."""

    def __init__(self, attr: Attr):
        self.attr = attr
        self.java_class = "StringArray" if attr.dtype == "String" else (
            "CharArray" if attr.dtype == "char" else "NumericArray")

    def getString(self, i):  # noqa: N802
        a = self.attr
        if a.is_string:
            return a.as_str() if a.dtype == "String" else str(a.values[i])
        v = a.values[i]
        if a.dtype == "float":
            return java_float(v)
        if a.dtype == "double":
            return java_double(v)
        return str(int(v))

    def getNiceDouble(self, i):  # noqa: N802
        v = self.attr.values[i]
        return float(java_float(v)) if self.attr.dtype == "float" else float(v)

    def size(self):
        return len(self.attr.values)


class _Attributes:
    def __init__(self, attrs: dict[str, Attr]):
        self.attrs = attrs

    def __call__(self):  # ERDDAP has both the field and the accessor method
        return self

    def toAttributes(self, language=0):  # noqa: N802
        return self

    def getString(self, *args):  # noqa: N802   (language, name) or (name)
        a = self.attrs.get(args[-1])
        if a is None:
            return None
        return _PA(a).getString(0)

    def getNames(self):  # noqa: N802
        return [k for k, _ in sorted_attrs(self.attrs)]

    def get(self, name):
        a = self.attrs.get(name)
        return _PA(a) if a is not None else None


class _EDV:
    """An EDV (ERDDAP data variable)."""

    def __init__(self, ds, v):
        self.ds, self.v = ds, v
        self.attrs = ds.var_attrs(v)
        self._atts = _Attributes(self.attrs)
        self.java_class = "EDV"

    def combinedAttributes(self):  # noqa: N802
        return self._atts

    def destinationName(self):  # noqa: N802
        return self.v.name

    def sourceName(self):  # noqa: N802
        return self.v.source

    def destinationDataType(self):  # noqa: N802
        return self.v.dtype

    def longName(self):  # noqa: N802
        a = self.attrs.get("long_name")
        return a.as_str() if a else self.v.name

    def units(self):
        a = self.attrs.get("units")
        return a.as_str() if a else None

    def ucumUnits(self):  # noqa: N802
        from ..units import udunits_to_ucum

        return udunits_to_ucum(self.units())

    def _range(self, i):
        if self.v.dtype == "char":  # ERDDAP treats a char as its code point
            mm = self.ds.minmax(self.v.name)
            return float(ord(mm[i])) if mm and mm[i] else float("nan")
        mm = self.ds.minmax(self.v.name) if self.v.is_numeric else None
        return float(mm[i]) if mm else float("nan")

    def destinationMinDouble(self):  # noqa: N802
        return self._range(0)

    def destinationMaxDouble(self):  # noqa: N802
        return self._range(1)

    def _range_string(self, i):
        x = self._range(i)
        if x != x:
            return ""
        if self.v.is_time:
            p = self.attrs.get("time_precision")
            return epoch_to_iso(x, p.as_str() if p else None)
        if self.v.dtype == "float":
            return java_float(x)
        if self.v.dtype in FLOAT_TYPES:
            return java_double(x)
        return str(int(x))

    def destinationMinString(self):  # noqa: N802
        return self._range_string(0)

    def destinationMaxString(self):  # noqa: N802
        return self._range_string(1)


class EDV:
    TIME_NAME = "time"


class _CallableList(list):
    def __call__(self):
        return self


class _CallableStr(str):
    def __call__(self):
        return str(self)


class EDDTableShim:
    """The EDDTable the translated methods run against (`this` / `edd`)."""

    java_class = "EDDTable"
    CDM_OTHER, CDM_POINT, CDM_PROFILE = "Other", "Point", "Profile"
    CDM_RADIALSWEEP, CDM_SWATH = "RadialSweep", "Swath"
    CDM_TIMESERIES, CDM_TIMESERIESPROFILE = "TimeSeries", "TimeSeriesProfile"
    CDM_TRAJECTORY, CDM_TRAJECTORYPROFILE = "Trajectory", "TrajectoryProfile"
    WMS_SERVER, sosServer, dapProtocol = "request", "server", "tabledap"  # noqa: N815
    ONE_WORD_CF_STANDARD_NAMES = StringArray(
        ["altitude", "cakes123", "depth", "geopotential", "height", "latitude", "longitude",
         "omega", "realization", "region", "time"])
    LONGEST_ONE_WORD_CF_STANDARD_NAMES = 12

    def __init__(self, ds, created_millis: float):
        self.ds = ds
        self.datasetID = _CallableStr(ds.dataset_id)  # noqa: N815
        self.dataVariables = _CallableList(_EDV(ds, v) for v in ds.variables)  # noqa: N815
        self.combinedGlobalAttributes = _Attributes(ds.combined_global_attrs())  # noqa: N815
        names = ds.var_names
        idx = lambda n: names.index(n) if n in names else -1  # noqa: E731
        self._idx = {k: idx(k) for k in ("longitude", "latitude", "altitude", "depth", "time")}
        self._created = created_millis
        # "" means the service is available; otherwise ERDDAP gives the reason it isn't.
        # (ERDDAP reads these both as fields and through accessor methods.)
        self.accessibleViaMAG = _CallableStr("")  # noqa: N815
        self.accessibleViaSubset = _CallableStr(  # noqa: N815
            "" if ds.subset_variables else "The dataset has no subsetVariables.")
        self.accessibleViaSOS = _CallableStr("SOS isn't offered by this server.")  # noqa: N815
        self.accessibleViaWMS = _CallableStr("WMS isn't offered by this server.")  # noqa: N815

    # ERDDAP reads these both as fields (this.lonIndex) and as methods (edd.lonIndex())
    def __getattr__(self, name):
        key = {"lonIndex": "longitude", "latIndex": "latitude", "altIndex": "altitude",
               "depthIndex": "depth", "timeIndex": "time"}.get(name)
        if key is None:
            raise AttributeError(name)
        return _CallableInt(self._idx[key])

    def creationTimeMillis(self):  # noqa: N802
        return self._created

    def title(self, language=0):
        return self.ds.title

    def summary(self, language=0):
        return self.ds.summary

    def cdmDataType(self, language=0):  # noqa: N802
        return self.ds.cdm_data_type

    def keywords(self, language=0):
        kw = self.combinedGlobalAttributes.getString("keywords")
        if kw is None:
            kw = EDStatic.config.keywords
        if not kw:
            return []
        seen, out = set(), []
        for k in sorted(_csv_split(kw), key=lambda s: (s.lower(), s)):
            if k not in seen:
                seen.add(k)
                out.append(k)
        return out

    def publicSourceUrl(self, language=0):  # noqa: N802
        a = self.combinedGlobalAttributes.getString("sourceUrl")
        return a if a is not None else "(local files)"

    def getAccessibleTo(self):  # noqa: N802
        return None if self.ds.login is None else ["login"]

    def accessibleViaFiles(self):  # noqa: N802
        return True

    def lower_writeISO19115(self, *args):  # noqa: N802
        raise NotImplementedError

    @staticmethod
    def variableTypeToSchemaType(t):  # noqa: N802
        return {"double": "cr:Float64", "float": "cr:Float32", "long": "cr:Int64",
                "int": "cr:Int32", "short": "cr:Int16", "byte": "cr:Int8", "boolean": "cr:Int8",
                "char": "cr:UInt16", "String": "sc:Text", "ulong": "cr:UInt64",
                "uint": "cr:UInt32", "ushort": "cr:UInt16", "ubyte": "cr:UInt8"}.get(t, "sc:Text")


class _CallableInt(int):
    def __call__(self):
        return int(self)


_ = STRING_TYPES  # (re-exported type list; keeps the import explicit)
