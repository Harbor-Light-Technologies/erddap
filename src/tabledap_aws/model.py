"""In-memory table model shared by the engine and every writer."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .timeutil import TIME_UNITS

# ERDDAP data type -> numpy dtype
NP_DTYPE = {
    "byte": np.int8, "ubyte": np.uint8, "short": np.int16, "ushort": np.uint16,
    "int": np.int32, "uint": np.uint32, "long": np.int64, "ulong": np.uint64,
    "float": np.float32, "double": np.float64, "String": object, "char": object,
}
INT_TYPES = ("byte", "ubyte", "short", "ushort", "int", "uint", "long", "ulong")
FLOAT_TYPES = ("float", "double")
STRING_TYPES = ("String", "char")
# ERDDAP's "cohort" missing value for integer types is the type's maximum.
INT_MV = {t: int(np.iinfo(NP_DTYPE[t]).max) for t in INT_TYPES}

# OPeNDAP (DAP2) type names.  DAP2 has no 64-bit integers or signed/unsigned byte pair.
DAP_TYPE = {
    "byte": "Byte", "ubyte": "Byte", "short": "Int16", "ushort": "UInt16", "int": "Int32",
    "uint": "UInt32", "long": "Float64", "ulong": "Float64", "float": "Float32",
    "double": "Float64", "String": "String", "char": "String",
}


@dataclass
class Attr:
    """A typed attribute value (ERDDAP attributes are typed arrays)."""

    dtype: str  # one of NP_DTYPE's keys
    values: list  # str for String (single element), numbers otherwise

    @property
    def is_string(self) -> bool:
        return self.dtype in STRING_TYPES

    def as_str(self) -> str:
        if self.is_string:
            return "\n".join(str(v) for v in self.values)
        return ", ".join(str(v) for v in self.values)


def sorted_attrs(attrs: dict[str, Attr]) -> list[tuple[str, Attr]]:
    """ERDDAP lists attributes sorted case-insensitively."""
    return sorted(attrs.items(), key=lambda kv: (kv[0].lower(), kv[0]))


@dataclass
class Column:
    name: str
    dtype: str
    values: np.ndarray  # raw destination values; missing ints hold INT_MV, floats NaN, strings ""
    mask: np.ndarray  # True where the value is missing (null, NaN, _FillValue or missing_value)
    attrs: dict[str, Attr] = field(default_factory=dict)

    @property
    def is_time(self) -> bool:
        u = self.attrs.get("units")
        return bool(u and u.is_string and u.values and u.values[0] == TIME_UNITS)

    @property
    def is_string(self) -> bool:
        return self.dtype in STRING_TYPES

    @property
    def units(self) -> str | None:
        u = self.attrs.get("units")
        return u.as_str() if u else None

    @property
    def time_precision(self) -> str | None:
        p = self.attrs.get("time_precision")
        return p.as_str() if p else None

    def take(self, idx: np.ndarray) -> "Column":
        return Column(self.name, self.dtype, self.values[idx], self.mask[idx], self.attrs)

    def as_float(self) -> np.ndarray:
        """Values as float64 with NaN where missing (strings -> NaN)."""
        if self.is_string:
            return np.full(len(self.values), np.nan)
        out = self.values.astype(np.float64)
        out[self.mask] = np.nan
        return out


@dataclass
class ResultTable:
    columns: list[Column]
    global_attrs: dict[str, Attr] = field(default_factory=dict)

    @property
    def nrows(self) -> int:
        return len(self.columns[0].values) if self.columns else 0

    def col(self, name: str) -> Column | None:
        for c in self.columns:
            if c.name == name:
                return c
        return None

    def take(self, idx: np.ndarray) -> "ResultTable":
        return ResultTable([c.take(idx) for c in self.columns], self.global_attrs)


def make_column(name: str, dtype: str, values, attrs: dict[str, Attr] | None = None,
                mask=None) -> Column:
    """Build a Column from a python list/array where None/NaN mean missing."""
    attrs = attrs or {}
    n = len(values)
    if dtype in STRING_TYPES:
        arr = np.empty(n, dtype=object)
        arr[:] = ["" if v is None else str(v) for v in values]
        m = np.zeros(n, dtype=bool) if mask is None else np.asarray(mask, dtype=bool)
        if mask is None:
            m = np.array([v == "" for v in arr], dtype=bool)
        return Column(name, dtype, arr, m, attrs)
    if dtype in FLOAT_TYPES:
        arr = np.array([np.nan if v is None else v for v in values], dtype=NP_DTYPE[dtype])
        m = np.isnan(arr)
    else:
        mv = INT_MV[dtype]
        arr = np.array([mv if v is None else v for v in values], dtype=NP_DTYPE[dtype])
        m = arr == mv
    for key in ("_FillValue", "missing_value"):
        a = attrs.get(key)
        if a and not a.is_string and a.values:
            with np.errstate(invalid="ignore"):
                m = m | (arr == np.array(a.values[0]).astype(arr.dtype))
    if mask is not None:
        m = m | np.asarray(mask, dtype=bool)
    return Column(name, dtype, arr, m, attrs)
