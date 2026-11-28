"""Discovery tables: dataset lists (info, search, categorize), per-dataset info, allDatasets."""
from __future__ import annotations

import math
import re


from .catalog import Catalog, Dataset, Variable
from .errors import ErddapError, NoDataError, QueryError
from .javafmt import java_double, java_float
from .model import Attr, Column, ResultTable, make_column, sorted_attrs
from .timeutil import TIME_UNITS

PLAIN_FILE_TYPES = (".csv", ".htmlTable", ".itx", ".json", ".jsonlCSV1", ".jsonlCSV", ".jsonlKVP",
                    ".mat", ".nc", ".nccsv", ".tsv", ".xhtml")
CATEGORY_ATTRIBUTES = ("cdm_data_type", "institution", "ioos_category", "keywords", "long_name",
                       "standard_name", "variableName")
DEFAULT_ITEMS_PER_PAGE = 1000


def _strings(name: str, values: list[str]) -> Column:
    return make_column(name, "String", values, {}, mask=[False] * len(values))


def attr_value_string(a: Attr) -> str:
    """Attributes.valueToNcString."""
    if a.is_string:
        return a.as_str()
    if a.dtype == "float":
        return ", ".join(java_float(v) for v in a.values)
    if a.dtype == "double":
        return ", ".join(java_double(v) for v in a.values)
    return ", ".join(str(int(v)) for v in a.values)


def long_name(ds: Dataset, v) -> str:
    a = ds.var_attrs(v, with_range=False).get("long_name")
    return a.as_str() if a else v.name


def extended_summary(ds: Dataset) -> str:
    s = ds.summary
    out = [s, "" if s.endswith("\n\n") else ("\n" if s.endswith("\n") else "\n\n")]
    out.append(f"cdm_data_type = {ds.cdm_data_type}\nVARIABLES:\n")
    for v in ds.variables:
        ln = long_name(ds, v)
        ln = "" if len(ln) == len(v.name) else ln
        u = ds.var_attrs(v, with_range=False).get("units")
        units = u.as_str() if u else ""
        if ln or units:
            out.append(f"{v.name} ({ln}{', ' if ln and units else ''}{units})\n")
        else:
            out.append(f"{v.name}\n")
    return "".join(out)


def has_lon_lat(ds: Dataset) -> bool:
    """ERDDAP only makes FGDC / ISO 19115 records for datasets with longitude and latitude."""
    return ds.var("longitude") is not None and ds.var("latitude") is not None


def fgdc_url(ds: Dataset, erddap_url: str) -> str:
    return f"{erddap_url}/metadata/fgdc/xml/{ds.dataset_id}_fgdc.xml" if has_lon_lat(ds) else ""


def iso19115_url(ds: Dataset, erddap_url: str) -> str:
    return (f"{erddap_url}/metadata/iso19115/xml/{ds.dataset_id}_iso19115.xml"
            if has_lon_lat(ds) else "")


def paginate(ids: list[str], params: dict) -> list[str]:
    def num(key: str, default: int) -> int:
        try:
            n = int(params.get(key, default))
        except (TypeError, ValueError):
            return default
        return n if n > 0 else default

    page, per = num("page", 1), num("itemsPerPage", DEFAULT_ITEMS_PER_PAGE)
    start = (page - 1) * per
    if ids and start >= len(ids):
        last = (len(ids) - 1) // per + 1
        raise NoDataError(f"(page={page} is greater than lastPage={last})")
    return ids[start : start + per]


def datasets_table(catalog: Catalog, ids: list[str], erddap_url: str, file_type: str) -> ResultTable:
    """ERDDAP's makePlainDatasetTable: one row per dataset, sorted by title."""
    dss = sorted((catalog.get(i) for i in ids), key=lambda d: (d.title.lower(), d.dataset_id))
    td = [f"{erddap_url}/tabledap/{d.dataset_id}" for d in dss]
    cols = [
        _strings("griddap", [""] * len(dss)),
        _strings("Subset", [u + ".subset" if d.subset_variables else "" for u, d in zip(td, dss)]),
        _strings("tabledap", td),
        _strings("Make A Graph", [u + ".graph" for u in td]),
        _strings("wms", [""] * len(dss)),
        _strings("files", [f"{erddap_url}/files/{d.dataset_id}/" for d in dss]),
        _strings("Title", [d.title for d in dss]),
        _strings("Summary", [extended_summary(d) for d in dss]),
        _strings("FGDC", [fgdc_url(d, erddap_url) for d in dss]),
        _strings("ISO 19115", [iso19115_url(d, erddap_url) for d in dss]),
        _strings("Info", [f"{erddap_url}/info/{d.dataset_id}/index{file_type}" for d in dss]),
        _strings("Background Info", [d.info_url for d in dss]),
        _strings("RSS", [""] * len(dss)),
        _strings("Institution", [d.institution for d in dss]),
        _strings("Dataset ID", [d.dataset_id for d in dss]),
    ]
    return ResultTable(cols, {})


def info_table(ds: Dataset) -> ResultTable:
    """/info/{datasetID}/index: Row Type, Variable Name, Attribute Name, Data Type, Value."""
    rows: list[tuple[str, str, str, str, str]] = []
    for k, a in sorted_attrs(ds.combined_global_attrs()):
        rows.append(("attribute", "NC_GLOBAL", k, a.dtype, attr_value_string(a)))
    for v in ds.variables:
        rows.append(("variable", v.name, "", v.dtype, ""))
        for k, a in sorted_attrs(ds.var_attrs(v)):
            rows.append(("attribute", v.name, k, a.dtype, attr_value_string(a)))
    names = ("Row Type", "Variable Name", "Attribute Name", "Data Type", "Value")
    return ResultTable([_strings(n, [r[i] for r in rows]) for i, n in enumerate(names)], {})


# ---------------------------------------------------------------- search


def _search_text(ds: Dataset) -> list[tuple[str, int]]:
    """(lower-case text, weight) fields, loosely following ERDDAP's searchRank weights."""
    g = ds.combined_global_attrs()
    fields = [(ds.dataset_id.lower(), 20), (ds.title.lower(), 10)]
    for v in ds.variables:
        fields.append((v.name.lower(), 5))
        fields.append((long_name(ds, v).lower(), 5))
    for k in ("keywords", "institution", "summary"):
        if k in g:
            fields.append((g[k].as_str().lower(), 3))
    rest = " ".join(a.as_str() for _, a in g.items())
    rest += " " + " ".join(a.as_str() for v in ds.variables
                           for a in ds.var_attrs(v, with_range=False).values())
    fields.append((rest.lower(), 1))
    return fields


def parse_search_terms(search_for: str) -> list[tuple[str, bool]]:
    """Words or "quoted phrases"; a leading - excludes.  -> [(term, exclude)]."""
    terms = []
    for m in re.finditer(r'(-?)"([^"]*)"|(\S+)', search_for or ""):
        if m.group(3):
            w = m.group(3)
            neg = w.startswith("-") and len(w) > 1
            terms.append((w[1:] if neg else w, neg))
        elif m.group(2):
            terms.append((m.group(2), bool(m.group(1))))
    return [(t.lower(), neg) for t, neg in terms if t]


def search(catalog: Catalog, search_for: str, candidates: list[str] | None = None) -> list[str]:
    """Dataset IDs matching every term, best match first."""
    terms = parse_search_terms(search_for)
    ids = candidates if candidates is not None else list(catalog.datasets)
    if not terms:
        return sorted(ids, key=lambda i: catalog.get(i).title.lower())
    scored = []
    for i in ids:
        fields = _search_text(catalog.get(i))
        score, ok = 0, True
        for term, neg in terms:
            best = max((w for text, w in fields if term in text), default=0)
            if neg:
                if best:
                    ok = False
                    break
            elif not best:
                ok = False
                break
            else:
                score += best
        if ok:
            scored.append((-score, catalog.get(i).title.lower(), i))
    return [i for _, _, i in sorted(scored)]


def _float_param(params: dict, key: str) -> float:
    v = params.get(key, "")
    if v is None or v.strip() == "" or v.strip().upper() == "(ANY)":
        return math.nan
    try:
        return float(v)
    except ValueError:
        raise QueryError(f"{key}={v} isn't a number.") from None


def advanced_search(catalog: Catalog, params: dict) -> list[str]:
    from .timeutil import is_iso_date, iso_to_epoch, now_to_epoch

    ids = list(catalog.datasets)
    protocol = (params.get("protocol") or "(ANY)").lower()
    if protocol not in ("(any)", "tabledap", ""):
        ids = []
    for attr in CATEGORY_ATTRIBUTES:
        want = params.get(attr) or "(ANY)"
        if want.upper() == "(ANY)":
            continue
        ids = [i for i in ids if want.lower() in category_values(catalog.get(i), attr)]

    def time_param(key: str) -> float:
        v = (params.get(key) or "").strip()
        if not v or v.upper() == "(ANY)":
            return math.nan
        if v.lower().startswith("now"):
            return now_to_epoch(v)
        return iso_to_epoch(v) if is_iso_date(v) else _float_param(params, key)

    boxes = (("longitude", _float_param(params, "minLon"), _float_param(params, "maxLon")),
             ("latitude", _float_param(params, "minLat"), _float_param(params, "maxLat")),
             ("time", time_param("minTime"), time_param("maxTime")))
    for name, lo, hi in boxes:
        if math.isnan(lo) and math.isnan(hi):
            continue
        keep = []
        for i in ids:
            mm = catalog.get(i).minmax(name) if catalog.get(i).var(name) else None
            if mm is None:
                continue
            if not math.isnan(lo) and mm[1] < lo:
                continue
            if not math.isnan(hi) and mm[0] > hi:
                continue
            keep.append(i)
        ids = keep
    return search(catalog, params.get("searchFor") or "", ids)


# ---------------------------------------------------------------- categorize


def _category_form(s: str) -> str:
    """ERDDAP stores category values lower-cased with non-alphanumerics as '_'."""
    s = re.sub(r"[^a-z0-9_]", "_", s.strip().lower())
    return s or "_"


def category_values(ds: Dataset, attribute: str) -> set[str]:
    out: set[str] = set()
    if attribute == "variableName":
        return {_category_form(v.name) for v in ds.variables}
    if attribute in ("cdm_data_type", "institution", "keywords"):
        a = ds.combined_global_attrs().get(attribute)
        text = a.as_str() if a else ""
        parts = re.split(r"[,>|]", text) if attribute == "keywords" else [text]
        out = {_category_form(p) for p in parts if p.strip()}
    else:
        for v in ds.variables:
            a = ds.var_attrs(v, with_range=False).get(attribute)
            if a and a.as_str().strip():
                out.add(_category_form(a.as_str()))
    return out or {"_"} if attribute in ("cdm_data_type", "institution") else out


def categorize_attributes_table() -> ResultTable:
    return ResultTable([_strings("Categorize", list(CATEGORY_ATTRIBUTES)),
                        _strings("URL", [])], {})


def category_table(catalog: Catalog, attribute: str, erddap_url: str, ext: str) -> ResultTable:
    if attribute not in CATEGORY_ATTRIBUTES:
        raise ErddapError(404, f"categoryAttribute={attribute} isn't a valid category attribute.")
    values = sorted({v for d in catalog.datasets.values() for v in category_values(d, attribute)})
    if not values:
        raise NoDataError()
    return ResultTable([
        _strings("Category", values),
        _strings("URL", [f"{erddap_url}/categorize/{attribute}/{v}/index{ext}?page=1&itemsPerPage="
                         f"{DEFAULT_ITEMS_PER_PAGE}" for v in values])], {})


def category_datasets(catalog: Catalog, attribute: str, value: str) -> list[str]:
    if attribute not in CATEGORY_ATTRIBUTES:
        raise ErddapError(404, f"categoryAttribute={attribute} isn't a valid category attribute.")
    return [i for i, d in catalog.datasets.items() if value in category_values(d, attribute)]


# ---------------------------------------------------------------- allDatasets

_ALL_STR = lambda long, **kw: {"ioos_category": "Other", "long_name": long, **kw}  # noqa: E731


def all_datasets(catalog: Catalog, erddap_url: str) -> Dataset:
    """The special tabledap dataset `allDatasets`: one row per dataset, queryable like any other."""
    dss = sorted(catalog.datasets.values(), key=lambda d: d.dataset_id.lower())
    n = len(dss)

    def S(name, values, long, **extra):  # noqa: N802
        attrs = {k: Attr("String", [v]) for k, v in _ALL_STR(long, **extra).items()}
        return make_column(name, "String", values, attrs)

    def D(name, values, long, category, units, **extra):  # noqa: N802
        attrs = {"ioos_category": Attr("String", [category]), "long_name": Attr("String", [long]),
                 "units": Attr("String", [units])}
        attrs.update({k: Attr("String", [v]) for k, v in extra.items()})
        return make_column(name, "double", values, attrs)

    def rng(d: Dataset, name: str, i: int):
        mm = d.minmax(name) if d.var(name) else None
        return float(mm[i]) if mm else None

    td = [f"{erddap_url}/tabledap/{d.dataset_id}" for d in dss]
    cols = [
        S("datasetID", [d.dataset_id for d in dss], "Dataset ID"),
        S("accessible", ["public" if d.login is None else "yes" for d in dss], "Accessible"),
        S("institution", [d.institution for d in dss], "Institution"),
        S("dataStructure", ["table"] * n, "Data Structure"),
        S("cdm_data_type", [d.cdm_data_type for d in dss], "Common Data Model Type"),
        S("class", ["EDDTableFromAsciiFiles" if d.source_format == "csv"
                    else "EDDTableFromParquetFiles" for d in dss], "ERDDAP Class"),
        S("title", [d.title for d in dss], "Title"),
        D("minLongitude", [rng(d, "longitude", 0) for d in dss], "Minimum Longitude", "Location", "degrees_east"),
        D("maxLongitude", [rng(d, "longitude", 1) for d in dss], "Maximum Longitude", "Location", "degrees_east"),
        D("longitudeSpacing", [None] * n, "Average Grid Longitude Spacing", "Location", "degrees_east"),
        D("minLatitude", [rng(d, "latitude", 0) for d in dss], "Minimum Latitude", "Location", "degrees_north"),
        D("maxLatitude", [rng(d, "latitude", 1) for d in dss], "Maximum Latitude", "Location", "degrees_north"),
        D("latitudeSpacing", [None] * n, "Average Grid Latitude Spacing", "Location", "degrees_north"),
        D("minAltitude", [rng(d, "altitude", 0) for d in dss], "Minimum Altitude or -Depth", "Location", "m", positive="up"),
        D("maxAltitude", [rng(d, "altitude", 1) for d in dss], "Maximum Altitude or -Depth", "Location", "m", positive="up"),
        D("minTime", [rng(d, "time", 0) for d in dss], "Minimum Time", "Time", TIME_UNITS),
        D("maxTime", [rng(d, "time", 1) for d in dss], "Maximum Time", "Time", TIME_UNITS),
        D("timeSpacing", [None] * n, "Average Grid Time Spacing", "Time", "seconds"),
        S("griddap", [""] * n, "Base URL of OPeNDAP Grid Service"),
        S("subset", [u + ".subset" if d.subset_variables else "" for u, d in zip(td, dss)], "URL of Subset Web Page"),
        S("tabledap", td, "Base URL of OPeNDAP Table/Sequence Service"),
        S("MakeAGraph", [u + ".graph" for u in td], "URL of Make-A-Graph Web Page"),
        S("sos", [""] * n, "Base URL of SOS Service"),
        S("wcs", [""] * n, "Base URL of WCS Service"),
        S("wms", [""] * n, "Base URL of WMS Service"),
        S("files", [f"{erddap_url}/files/{d.dataset_id}/" for d in dss], "Base URL of the /files/ Service"),
        S("fgdc", [fgdc_url(d, erddap_url) for d in dss], "FGDC File"),
        S("iso19115", [iso19115_url(d, erddap_url) for d in dss], "ISO 19115 File"),
        S("metadata", [f"{erddap_url}/info/{d.dataset_id}/index" for d in dss], "Info Page"),
        S("sourceUrl", ["(local files)"] * n, "Source URL"),
        S("infoUrl", [d.info_url for d in dss], "Background Info URL"),
        S("rss", [""] * n, "RSS URL"),
        S("email", [""] * n, "Email Subscription URL"),
        S("testOutOfDate", [""] * n, "Time (now-n) to Test if Out-of-Date"),
        make_column("outOfDate", "float", [None] * n,
                    {"ioos_category": Attr("String", ["Other"]),
                     "long_name": Attr("String", ["Out-of-Date"])}),
        S("summary", [d.summary for d in dss], "Summary"),
    ]
    g = {k: Attr("String", [v]) for k, v in {
        "cdm_data_type": "Other", "Conventions": "COARDS, CF-1.10, ACDD-1.3",
        "infoUrl": erddap_url,
        "institution": catalog.server.get("institution", "???"),
        "sourceUrl": erddap_url,
        "summary": "This dataset is a table which has a row of information for each dataset "
                   "currently available in this ERDDAP.",
        "title": "* The List of All Active Datasets in this ERDDAP *"}.items()}
    import pyarrow as pa

    arrays, variables = [], []
    for c in cols:
        is_time = c.name in ("minTime", "maxTime")
        if c.is_string:
            arrays.append(pa.array(c.values.tolist(), type=pa.string()))
        else:
            arrays.append(pa.array(c.values, mask=c.mask))
        attrs = dict(c.attrs)
        if is_time:
            attrs.pop("units", None)
        variables.append(Variable(c.name, c.name, c.dtype, attrs,
                                  "epoch_seconds" if is_time else None))
    ds = Dataset("allDatasets", "(memory)", "memory", variables, g)
    ds.memory = pa.Table.from_arrays(arrays, names=[c.name for c in cols])
    return ds
