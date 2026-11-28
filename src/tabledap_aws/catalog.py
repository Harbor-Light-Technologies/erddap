"""Dataset catalog: the equivalent of ERDDAP's datasets.xml, as JSON.

See docs/CATALOG.md for the file format.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import dataclass, field

from . import storage
from .errors import ErddapError, unknown_dataset
from .model import FLOAT_TYPES, NP_DTYPE, STRING_TYPES, Attr
from .timeutil import TIME_UNITS, epoch_to_iso

# attributes whose type follows the variable's data type
_VAR_TYPED = {"_FillValue", "missing_value", "actual_range", "valid_min", "valid_max", "valid_range",
              "data_min", "data_max"}
CDM_FEATURE_TYPES = {"Point", "Profile", "TimeSeries", "TimeSeriesProfile", "Trajectory",
                     "TrajectoryProfile"}
DEFAULT_CONVENTIONS = "COARDS, CF-1.10, ACDD-1.3"


def to_attr(value, var_dtype: str | None = None, name: str = "") -> Attr:
    """Convert a JSON attribute value into a typed Attr."""
    if isinstance(value, dict) and "type" in value:
        vals = value.get("value")
        vals = vals if isinstance(vals, list) else [vals]
        return Attr(value["type"], vals)
    if isinstance(value, str):
        return Attr("String", [value])
    if isinstance(value, bool):
        return Attr("String", ["true" if value else "false"])
    vals = value if isinstance(value, list) else [value]
    if vals and all(isinstance(v, str) for v in vals):
        return Attr("String", ["\n".join(vals)])
    if var_dtype and name in _VAR_TYPED and var_dtype not in STRING_TYPES:
        cast = float if var_dtype in FLOAT_TYPES else int
        return Attr(var_dtype, [cast(v) for v in vals])
    return Attr("double", [float(v) for v in vals])


@dataclass
class Variable:
    name: str  # destinationName
    source: str  # column name in the source files
    dtype: str  # ERDDAP data type of the destination values
    attrs: dict[str, Attr] = field(default_factory=dict)
    time_format: str | None = None  # iso8601 | epoch_seconds | epoch_millis | strptime pattern

    @property
    def is_time(self) -> bool:
        return self.time_format is not None

    @property
    def is_string(self) -> bool:
        return self.dtype in STRING_TYPES and not self.is_time

    @property
    def is_numeric(self) -> bool:
        return not self.is_string


@dataclass
class Dataset:
    dataset_id: str
    source_uri: str | list[str]  # s3:// path, http(s) URL or local path; or a list
    source_format: str  # csv | parquet
    variables: list[Variable]
    global_attrs: dict[str, Attr]
    csv_options: dict = field(default_factory=dict)
    stats: dict[str, list] = field(default_factory=dict)  # name -> [min, max] destination values
    memory: object | None = None  # a pyarrow.Table, for datasets generated in memory
    login: object | None = None  # auth.Login; None = public
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _stats_loaded: bool = False
    _stats_at: float = 0.0
    _stats_fixed: bool = False  # True when the catalog supplied the statistics

    # ------------------------------------------------------------ lookups
    def var(self, name: str) -> Variable | None:
        for v in self.variables:
            if v.name == name:
                return v
        return None

    @property
    def var_names(self) -> list[str]:
        return [v.name for v in self.variables]

    def _g(self, name: str, default: str = "") -> str:
        a = self.global_attrs.get(name)
        return a.as_str() if a else default

    @property
    def title(self) -> str:
        return self._g("title", self.dataset_id)

    @property
    def summary(self) -> str:
        return self._g("summary", self.title)

    @property
    def institution(self) -> str:
        return self._g("institution", "???")

    @property
    def info_url(self) -> str:
        return self._g("infoUrl")

    @property
    def cdm_data_type(self) -> str:
        return self._g("cdm_data_type", "Other")

    @property
    def subset_variables(self) -> list[str]:
        s = self._g("subsetVariables")
        return [x.strip() for x in s.split(",") if x.strip() and self.var(x.strip())]

    # ------------------------------------------------------------ stats
    def ensure_stats(self) -> dict[str, list]:
        """min/max of each numeric variable (ERDDAP's actual_range).  Computed once."""
        import time

        ttl = float(os.environ.get("STATS_TTL_SECONDS", "3600"))
        stale = self._stats_loaded and not self._stats_fixed and time.time() - self._stats_at > ttl
        if not self._stats_loaded or stale:
            with self._lock:
                if not self._stats_loaded and self.stats:
                    self._stats_fixed = True  # precomputed with `cli stats`
                elif not self._stats_loaded or stale:
                    from .engine import compute_stats  # local import: avoids a cycle

                    self.stats = compute_stats(self)
                self._stats_loaded = True
                self._stats_at = time.time()
        return self.stats

    def minmax(self, name: str) -> tuple[float, float] | None:
        r = self.ensure_stats().get(name)
        if not r or r[0] is None:
            return None
        v = self.var(name)
        if v is not None and v.dtype == "float" and not v.is_time:
            # a 32-bit value widened to 64 bits shows noise digits (28.000299453735352);
            # ERDDAP reports the "nice" double with the float's own digits (28.0003)
            from .javafmt import java_float

            return float(java_float(r[0])), float(java_float(r[1]))
        return r[0], r[1]

    # ------------------------------------------------------------ attributes
    def var_attrs(self, v: Variable, with_range: bool = True) -> dict[str, Attr]:
        """The variable's combined attributes, as ERDDAP would report them."""
        a = dict(v.attrs)
        fixed: dict[str, str] = {}
        if v.name == "longitude":
            fixed = {"_CoordinateAxisType": "Lon", "axis": "X", "ioos_category": "Location",
                     "long_name": "Longitude", "standard_name": "longitude", "units": "degrees_east"}
        elif v.name == "latitude":
            fixed = {"_CoordinateAxisType": "Lat", "axis": "Y", "ioos_category": "Location",
                     "long_name": "Latitude", "standard_name": "latitude", "units": "degrees_north"}
        elif v.name in ("altitude", "depth"):
            up = v.name == "altitude"
            fixed = {"_CoordinateAxisType": "Height", "_CoordinateZisPositive": "up" if up else "down",
                     "axis": "Z", "ioos_category": "Location",
                     "long_name": "Altitude" if up else "Depth", "positive": "up" if up else "down",
                     "standard_name": v.name, "units": "m"}
        elif v.name == "time":
            fixed = {"_CoordinateAxisType": "Time", "axis": "T", "ioos_category": "Time",
                     "long_name": "Time", "standard_name": "time"}
        for k, val in fixed.items():
            if k in ("long_name", "ioos_category") and k in a:
                continue  # ERDDAP keeps a user-supplied long_name / ioos_category
            a[k] = Attr("String", [val])
        if v.is_time:
            a["time_origin"] = Attr("String", ["01-JAN-1970 00:00:00"])
            a["units"] = Attr("String", [TIME_UNITS])
        if with_range and v.dtype == "char":
            mm = self.minmax(v.name)
            if mm:
                a["actual_range"] = Attr("char", [mm[0], mm[1]])
        elif with_range and v.is_numeric:
            mm = self.minmax(v.name)
            if mm:
                cast = float if (v.dtype in FLOAT_TYPES or v.is_time) else int
                a["actual_range"] = Attr("double" if v.is_time else v.dtype, [cast(mm[0]), cast(mm[1])])
            else:
                a.pop("actual_range", None)
        return a

    def combined_global_attrs(self) -> dict[str, Attr]:
        g = dict(self.global_attrs)
        s = lambda x: Attr("String", [x])  # noqa: E731
        d = lambda x: Attr("double", [float(x)])  # noqa: E731
        g.setdefault("cdm_data_type", s("Other"))
        g.setdefault("Conventions", s(DEFAULT_CONVENTIONS))
        g.setdefault("title", s(self.title))
        g.setdefault("summary", s(self.summary))
        g.setdefault("institution", s(self.institution))
        g.setdefault("sourceUrl", s("(local files)"))
        cdm = g["cdm_data_type"].as_str()
        if cdm in CDM_FEATURE_TYPES:
            g["featureType"] = s(cdm)
        lon, lat = self.minmax("longitude"), self.minmax("latitude")
        if lon and self.var("longitude"):
            g["geospatial_lon_min"], g["geospatial_lon_max"] = d(lon[0]), d(lon[1])
            g["geospatial_lon_units"] = s("degrees_east")
            g["Westernmost_Easting"], g["Easternmost_Easting"] = d(lon[0]), d(lon[1])
        if lat and self.var("latitude"):
            g["geospatial_lat_min"], g["geospatial_lat_max"] = d(lat[0]), d(lat[1])
            g["geospatial_lat_units"] = s("degrees_north")
            g["Southernmost_Northing"], g["Northernmost_Northing"] = d(lat[0]), d(lat[1])
        for zname, positive in (("altitude", "up"), ("depth", "down")):
            z = self.minmax(zname)
            if z and self.var(zname):
                g["geospatial_vertical_min"], g["geospatial_vertical_max"] = d(z[0]), d(z[1])
                g["geospatial_vertical_positive"] = s(positive)
                g["geospatial_vertical_units"] = s("m")
        t = self.minmax("time")
        if t and self.var("time"):
            prec = self.var("time").attrs.get("time_precision")
            prec = prec.as_str() if prec else None
            g["time_coverage_start"] = s(epoch_to_iso(t[0], prec))
            g["time_coverage_end"] = s(epoch_to_iso(t[1], prec))
        return g


def _parse_dataset(d: dict, default_id: str | None = None) -> Dataset:
    if not isinstance(d, dict):
        raise ValueError("a dataset definition must be a JSON object")
    d = {**d, "datasetID": d.get("datasetID") or default_id}
    if not d["datasetID"] or not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", d["datasetID"]):
        raise ValueError(f"invalid datasetID {d['datasetID']!r}: use a letter followed by letters, "
                         "digits or _")
    if "source" not in d or not d.get("variables"):
        raise ValueError(f"dataset {d['datasetID']}: \"source\" and \"variables\" are required")
    src = d["source"]
    if isinstance(src, (str, list)):
        src = {"uri": src}
    # "uri" takes an s3:// path, an http(s) URL or a local path -- or a list of them.
    # "url", "uris" and "urls" are accepted as synonyms.
    uri = next((src[k] for k in ("uri", "url", "uris", "urls") if src.get(k)), None)
    if isinstance(uri, list):
        uri = [str(u) for u in uri]
        uri = uri[0] if len(uri) == 1 else uri
    if not uri:
        raise ValueError(f"dataset {d['datasetID']}: source needs a \"uri\" (S3 path or URL)")
    opts = {k: v for k, v in src.items() if k not in ("uri", "url", "uris", "urls", "format")}
    first = uri if isinstance(uri, str) else uri[0]
    fmt = src.get("format") or (
        "parquet" if storage.url_extension(first) in (".parquet", ".pq") else "csv")
    if fmt not in ("csv", "parquet"):
        raise ValueError(f"dataset {d['datasetID']}: source format must be csv or parquet")
    variables = []
    for v in d["variables"]:
        name = v.get("name") or v["source"]
        tf = v.get("time_format")
        dtype = v.get("type", "String")
        if tf is None and name == "time":
            tf = "iso8601"
        if tf is not None:
            dtype = "double"
        if dtype not in NP_DTYPE:
            raise ValueError(f"dataset {d['datasetID']}: variable {name}: unknown type {dtype!r}")
        attrs = {k: to_attr(val, dtype, k) for k, val in (v.get("attributes") or {}).items()}
        variables.append(Variable(name, v.get("source", name), dtype, attrs, tf))
    names = [v.name for v in variables]
    if len(set(names)) != len(names):
        raise ValueError(f"dataset {d['datasetID']}: duplicate variable names")
    gattrs = {k: to_attr(val) for k, val in (d.get("global_attributes") or {}).items()}
    from .auth import parse_login

    ds = Dataset(d["datasetID"], uri, fmt, variables, gattrs, opts, d.get("stats") or {})
    ds.login = parse_login(d.get("login"), d["datasetID"])
    return ds


SERVER_FILE = "server.json"


@dataclass
class Catalog:
    datasets: dict[str, Dataset]
    server: dict
    errors: dict[str, str] = field(default_factory=dict)  # config file / datasetID -> problem

    hidden: frozenset = frozenset()  # datasetIDs that exist but this request may not use

    def get(self, dataset_id: str) -> Dataset:
        ds = self.datasets.get(dataset_id)
        if ds is None:
            if dataset_id in self.hidden:
                raise ErddapError(401, f"loggedInAs=null isn't authorized to access "
                                       f"datasetID={dataset_id}. Send this dataset's username "
                                       "and password with HTTP Basic authentication.")
            raise unknown_dataset(dataset_id)
        return ds

    def for_credentials(self, credentials) -> "Catalog":
        """The catalog as one client may see it: public datasets plus those its login opens."""
        if all(d.login is None for d in self.datasets.values()):
            return self
        ok = {i: d for i, d in self.datasets.items() if d.login is None or d.login.accepts(credentials)}
        return Catalog(ok, self.server, self.errors, frozenset(set(self.datasets) - set(ok)))

    @classmethod
    def from_dict(cls, doc: dict) -> "Catalog":
        """Strict: any invalid dataset raises."""
        datasets = {}
        for d in doc.get("datasets", []):
            ds = _parse_dataset(d)
            if ds.dataset_id in datasets or ds.dataset_id == "allDatasets":
                raise ValueError(f"duplicate or reserved datasetID {ds.dataset_id!r}")
            datasets[ds.dataset_id] = ds
        return cls(datasets, doc.get("server") or {})

    @classmethod
    def load(cls, uri: str | None = None) -> "Catalog":
        """Load from a folder of per-dataset files, or from one combined file."""
        return CatalogStore(uri or os.environ["CATALOG_URI"]).get()


class CatalogStore:
    """Loads the catalog and keeps it current.

    The catalog is either

    * a folder / S3 prefix with one JSON file per dataset (plus an optional server.json), or
    * one JSON file:  {"server": {...}, "datasets": [ {...}, ... ]}

    Every `ttl` seconds the store looks for changes and reloads only the datasets whose
    definition changed, so editing one dataset never disturbs the others (their cached
    statistics are kept).  A definition that fails to load is reported and skipped; if an
    earlier good version exists, that version stays in service.
    """

    def __init__(self, uri: str, ttl: float = 60.0):
        self.uri = uri
        self.ttl = ttl
        self._lock = threading.Lock()
        self._catalog: Catalog | None = None
        self._loaded_at = 0.0
        self._known: dict[str, tuple[object, Dataset | None]] = {}  # key -> (signature, dataset)
        self._server: tuple[object, dict] = (None, {})
        self._raw: bytes | None = None

    def get(self) -> Catalog:
        if self._catalog is None or time.time() - self._loaded_at > self.ttl:
            with self._lock:
                if self._catalog is None or time.time() - self._loaded_at > self.ttl:
                    self._refresh()
                    self._loaded_at = time.time()
        return self._catalog

    # each entry: key, signature, default datasetID, loader() -> dict
    def _entries_from_folder(self):
        entries = []
        for uri, size, mtime in storage.list_dir(self.uri, ".json"):
            name = uri.rsplit("/", 1)[-1]
            sig = (size, mtime)
            if name == SERVER_FILE:
                if sig != self._server[0]:
                    try:
                        self._server = (sig, storage.read_json(uri))
                    except Exception as e:  # noqa: BLE001
                        print(f"WARNING: catalog: {name}: {e}")
                continue
            entries.append((name, sig, name[: -len(".json")], lambda u=uri: storage.read_json(u)))
        return entries

    def _entries_from_file(self):
        raw = storage.read_bytes(self.uri)
        if raw == self._raw and self._catalog is not None:
            return None
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict) or not isinstance(doc.get("datasets"), list):
            raise ValueError('a catalog file must look like {"datasets": [ ... ]}')
        self._raw = raw
        self._server = (None, doc.get("server") or {})
        entries = []
        for i, d in enumerate(doc["datasets"]):
            key = str(d.get("datasetID") or f"#{i + 1}") if isinstance(d, dict) else f"#{i + 1}"
            entries.append((key, json.dumps(d, sort_keys=True), None, lambda d=d: d))
        return entries

    def _refresh(self) -> None:
        try:
            entries = (self._entries_from_folder() if storage.is_directory(self.uri)
                       else self._entries_from_file())
        except Exception as e:  # noqa: BLE001
            if self._catalog is None:
                raise
            print(f"WARNING: catalog {self.uri} could not be re-read ({e}); keeping the last one")
            return
        if entries is None:
            return  # single file, unchanged
        known: dict[str, tuple[object, Dataset | None]] = {}
        datasets: dict[str, Dataset] = {}
        errors: dict[str, str] = {}
        for key, sig, default_id, loader in entries:
            old_sig, old_ds = self._known.get(key, (None, None))
            ds = old_ds
            if sig != old_sig:
                try:
                    ds = _parse_dataset(loader(), default_id)
                except Exception as e:  # noqa: BLE001 - one bad file must not stop the others
                    errors[key] = f"{type(e).__name__}: {e}"
                    print(f"WARNING: catalog: {key}: {errors[key]}"
                          + ("; keeping the previous version" if old_ds else "; skipped"))
                    sig = old_sig  # try again at the next refresh
            if ds is not None:
                if ds.dataset_id == "allDatasets" or ds.dataset_id in datasets:
                    errors[key] = f"duplicate or reserved datasetID {ds.dataset_id!r}"
                    print(f"WARNING: catalog: {key}: {errors[key]}; skipped")
                    continue
                datasets[ds.dataset_id] = ds
            known[key] = (sig, ds)
        self._known = known
        self._catalog = Catalog(datasets, self._server[1] or {}, errors)
