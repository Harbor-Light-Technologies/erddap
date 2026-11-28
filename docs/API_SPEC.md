# ERDDAP HTTP API: what it exposes and what this project implements

Extracted from the ERDDAP source at commit `af01c84` (2026-11-19, version `2.32.0-alpha`).
Source references are to `WEB-INF/classes/gov/noaa/pfel/erddap/` unless noted.

ERDDAP is a single servlet. Every request is `GET {base}/erddap/[{lang}/]{protocol}/...`,
and the router is one `if/else` chain in `Erddap.java` (`doGet`, lines 687-958) keyed on the
first path segment. `PUT`, `DELETE` and `TRACE` are blocked in `web.xml`.

Status column: **yes** = implemented here, **partial** = implemented with documented
differences, **no** = not implemented (returns an ERDDAP-style 404 or 500).

## 1. Endpoint inventory

| Path (after `/erddap`) | Purpose | Handler in `Erddap.java` | Status |
|---|---|---|---|
| `/tabledap/{datasetID}.{fileType}?{query}` | Subset and download tabular data | `doDap` -> `EDDTable` | **yes** |
| `/tabledap/index.{html\|plain}` | List tabledap datasets | `doDap` | **yes** |
| `/tabledap/allDatasets.{fileType}` | One row per dataset, queryable like any dataset | `EDDTableFromAllDatasets` | **yes** |
| `/tabledap/documentation.html`, `/tabledap/help`, `/tabledap/version` | Docs, DAP version | `doDap` | **partial** (short docs page) |
| `/info/index.{html\|plain}` | List all datasets | `doInfo` | **yes** |
| `/info/{datasetID}/index.{html\|plain}` | A dataset's variables and attributes | `doInfo` | **yes** |
| `/search/index.{html\|plain}?searchFor=` | Full-text search | `doSearch` | **partial** (simpler ranking) |
| `/search/advanced.{html\|plain}` | Search by category, bounding box, time | `doAdvancedSearch` | **partial** (no HTML form) |
| `/categorize/[{attribute}/[{value}/]]index.{html\|plain}` | Browse by attribute | `doCategorize` | **yes** |
| `/files/{datasetID}/[path]` | Browse and download source files | `doFiles` | **yes** (S3 files via presigned URL) |
| `/index.{html\|plain}` | Home page / list of services | `doIndex` | **yes** |
| `/version`, `/version_string` | Server version (clients probe this) | `doVersion`, `doVersionString` | **yes** |
| `/sitemap.xml` | Sitemap | `doSitemap` | **yes** |
| `/griddap/...` | Gridded data (OPeNDAP hyperslabs) | `doDap` -> `EDDGrid` | no (grids only) |
| `/wms/...` | OGC Web Map Service | `doWms` | no (grids only) |
| `/sos/...`, `/wcs/...` | OGC SOS / WCS (off by default in ERDDAP) | `doSos` | no |
| `/rest/services/...` | ESRI GeoServices REST (grids) | `doGeoServicesRest` | no |
| `/metadata/fgdc/xml/{datasetID}_fgdc.xml`, `/metadata/iso19115/xml/{datasetID}_iso19115.xml` | Metadata records (and folder listings) | `doMetadata` | **yes** |
| `/files/{datasetID}.manifest` | CSV list of a dataset's files (used by `.croissant`) | `doFiles` | **yes** |
| `/opensearch1.1/...` | OpenSearch description and results | `doOpenSearch` | no |
| `/convert/{time,units,keywords,fipscounty,urls,interpolate,color,...}` | Conversion utilities | `doConvert` | no |
| `/rss/{datasetID}.rss`, `/subscriptions/...` | Change feeds, email subscriptions | `doRss`, `doSubscriptions` | no |
| `/outOfDateDatasets.{type}`, `/status.html`, `/setDatasetFlag.txt` | Admin and monitoring | various | no |
| `/login.html`, `/logout.html`, `/loginGoogle.html`, `/loginOrcid.html` | Authentication | `doLogin...` | no (replaced by per-dataset HTTP Basic login, section 6) |
| `/dataProviderForm*.html`, `/slidesorter.html`, `/information.html`, `/legal.html`, `/rest.html` | Human-only pages | various | no |
| `/metrics` | Prometheus metrics (separate servlet) | `web.xml` | no (use CloudWatch) |
| `/download/*`, `/images/*`, `/public/*` | Static files | `doTransfer` | `/images/erddap2.css` only |

"plain" file types (for info, search, categorize, index):
`.csv .htmlTable .itx .json .jsonlCSV1 .jsonlCSV .jsonlKVP .mat .nc .nccsv .tsv .xhtml`
(`Erddap.plainFileTypes`). These tables never carry a units row, and `.json` has no
`columnUnits`.

## 2. tabledap requests

```
GET /erddap/tabledap/{datasetID}.{fileType}?{resultVariables}{&constraint}*{&function}*{&.displayCommand}*
```

Parsed by `EDDTable.parseUserDapQuery` and `Table.getDapQueryParts`.

### 2.1 Query grammar

* The query is percent-encoded. It is split on `&` outside double quotes, then each part
  is decoded with Java's `URLDecoder` (so `+` means space). If the query contains no
  literal `&` at all, the whole query is decoded first; this is what lets clients such as
  erddapy send `%26` for the connecting ampersands.
* **Part 0** is a comma-separated list of result variables. Empty means all variables.
  Unknown names and duplicates are errors.
* **Constraints**: `variable OP value`, operators tried in this order:
  `!=  =~  <=  >=  =  <  >`.
  * String values must be in double quotes and use JSON-style backslash escapes.
  * `=~` is a Java regular expression (`java.util.regex`) that must match the whole value;
    its value is always quoted. Numeric variables are matched against the number as Java
    prints it (`""` for a missing value).
  * Numeric values are numbers or `NaN`. `var=NaN` selects missing values, `var!=NaN`
    selects present values.
  * Time values are ISO 8601 (`YYYY-MM` at minimum, optional `Z` or `+hh:mm`), seconds since
    1970-01-01T00:00:00Z, or `now[(+|-)N[units]]` with units
    `millis seconds minutes hours days months years` (default seconds).
  * `min(var)` and `max(var)`, optionally followed by `(+|-)N[units]`, can be used as the
    value: `time>=max(time)-7days`.
  * Constraints may name variables that are not in the result list.
* **Comparison rules** (`PrimitiveArray.testValueOpValue`):
  * float variables: `=`, `<=`, `>=` allow a relative difference of about 6 significant
    digits; double variables about 9; time about 12.
  * integer variables compare exactly.
  * string `=`/`!=` are case-sensitive; `<`, `<=`, `>`, `>=` are case-insensitive.
  * a missing value never satisfies `<`, `<=`, `>`, `>=`; it does satisfy `!=value`.
* **Server-side functions** (applied in order, after the constraints):

  | Function | Result |
  |---|---|
  | `distinct()` | unique rows, sorted by all result variables |
  | `orderBy("a,b")` / `orderByDescending("a,b")` | sort |
  | `orderByMax("a,b,c")` / `orderByMin` | per group of `a,b`, the row with the max/min `c` |
  | `orderByMinMax("a,b,c")` | both rows per group (a 1-row group yields 2 rows) |
  | `orderByClosest("a,time/2hours")` | per group, the row closest to each multiple of the interval |
  | `orderByLimit("a,b,N")` | first N rows of each group |
  | `orderByCount("a,b")` | per group, count of non-missing values of every other variable |
  | `orderByMean("a,b")` / `orderBySum("a,b")` | per group, mean/sum of every other numeric variable |
  | `units("UDUNITS"\|"UCUM")` | units-standard conversion |
  | `addVariablesWhere("attName","attValue")` | add every variable with that attribute value |

  Group variables accept a rounding suffix: `time/1day`, `depth/10`, `time/1month:3`
  (interval `:` offset). orderBy variables must be in the result list.
* **Display commands** start with `.` and never filter data: `.jsonp=functionName`
  (`.json`, `.jsonl*`, `.geoJson`, `.ncoJson` only) and the graph commands
  `.draw .vars .marker .color .colorBar .bgColor .xRange .yRange .size .legend .land .font .trim .zoom .click`.

### 2.2 File types

All 49 tabledap file types (`filetypes/*.java`, `@FileTypeClass(availableTable=true)`), the
content type and download extension ERDDAP uses, and the status here.

| fileType | Extension | Content | Status |
|---|---|---|---|
| `.csv` `.csvp` `.csv0` | .csv | ISO-8859-1 CSV; names + units rows / `name (units)` row / no header | **yes**, byte-identical |
| `.tsv` `.tsvp` `.tsv0` | .tsv | same, tab-separated | **yes**, byte-identical |
| `.json` | .json | `{"table":{"columnNames","columnTypes","columnUnits","rows"}}` | **yes**, byte-identical |
| `.jsonlCSV1` `.jsonlCSV` `.jsonlKVP` | .jsonl | JSON Lines | **yes**, byte-identical |
| `.htmlTable` | .html | HTML page with the data table | **yes**, table markup identical, page chrome differs |
| `.xhtml` | .xhtml | XHTML table | **yes**, byte-identical |
| `.nccsv` `.nccsvMetadata` | .csv | NCCSV 1.2 | **yes**, byte-identical |
| `.asc` | .asc | OPeNDAP ASCII | **yes**, byte-identical |
| `.das` `.dds` `.dods` | .das .dds .dods | OPeNDAP DAP2 attributes, structure, binary data | **yes**, byte-identical |
| `.geoJson` | .json | GeoJSON (needs longitude, latitude) | **yes**, byte-identical |
| `.dataTable` | .json | Google Charts DataTable | **yes** (strings are JSON-escaped; ERDDAP doesn't) |
| `.esriCsv` | .csv | ArcGIS CSV | **yes**, byte-identical |
| `.itx` | .itx | Igor text | **yes**, byte-identical |
| `.odvTxt` | .txt | ODV spreadsheet (needs longitude, latitude, time) | **yes**, byte-identical |
| `.ncoJson` | .json | NCO lvl=2 JSON | **yes**, byte-identical |
| `.nc` `.ncHeader` | .nc .txt | NetCDF-3 table, and its header dump | **yes**, header text identical |
| `.ncCF` `.ncCFHeader` | .nc .txt | CF DSG contiguous ragged array | **partial**: Point, TimeSeries, Trajectory, Profile |
| `.ncCFMA` `.ncCFMAHeader` | .nc .txt | CF DSG multidimensional array | no |
| `.nc4` `.nc4Header` | .nc .txt | NetCDF-4 table, and its header dump | no |
| `.ncoJsonHeader` | .json | Header-only NCO JSON | no |
| `.mat` | .mat | MATLAB v5 structure | **yes** (not byte-identical) |
| `.parquet` `.parquetWMeta` | .parquet | Apache Parquet, optionally with attributes | **yes** (not byte-identical) |
| `.png` `.smallPng` `.largePng` `.transparentPng` | .png | Graph (360x440, 240x320, 720x800) | **partial**: same data and commands, different rendering |
| `.pdf` `.smallPdf` `.largePdf` | .pdf | Graph | **partial**, as above |
| `.kml` | .kml | Google Earth placemarks | **partial** (simpler document) |
| `.html` | .html | Data Access Form | **partial** (own HTML, same function) |
| `.graph` | .html | Make A Graph form | **partial** (simplified) |
| `.subset` | .html | Faceted subset form | **partial** (simplified) |
| `.help` | .html | tabledap documentation | **partial** |
| `.fgdc` | .xml | FGDC-STD-012-2002 record (needs longitude, latitude) | **yes**, ERDDAP's generator translated from Java |
| `.iso19115` `.iso19115_2` | .xml | ISO 19115-2/19139 record (needs longitude, latitude) | **yes**, ERDDAP's generator translated from Java |
| `.iso19115_3_2016` `.iso19139_2007` | .xml | Records ERDDAP builds with the Apache SIS library | no |
| `.croissant` | .jsonld | Croissant 1.0 / schema.org JSON-LD | **yes**, byte-identical |
| `.wav` | .wav | Audio | no |

"Byte-identical" means the output equals the text ERDDAP's own JUnit tests expect for the
`testNccsvScalar11` dataset (`EDDTableFromNccsvFilesTests.java`); see `tests/test_erddap_parity.py`.

### 2.3 Output conventions (all formats)

* Numbers are printed as Java prints them: `10.0`, `1.4902299E9`, `1.0E-4`; floats use the
  shortest digits that round-trip as 32-bit.
* Time variables are `double` seconds since 1970 internally. Text formats print ISO 8601
  (`2017-03-23T00:45:00Z`, or per the `time_precision` attribute) with units `UTC`;
  `.nc`, `.dods`, `.asc`, `.mat` carry the number.
* Missing values: `NaN` in csv/tsv, `null` in JSON, blank in HTML and NCCSV; binary formats
  keep the stored fill value. A value equal to the variable's `_FillValue` or
  `missing_value` counts as missing.
* Text formats escape strings JSON-style with `\uhhhh` for non-ASCII; in csv a quote inside
  a quoted value is doubled.
* Download name: `{datasetID}_{first 12 hex of md5(decodedQuery + fileType)}{extension}`,
  sent as `Content-Disposition: attachment` for csv, tsv, json, jsonl, nc, mat, itx, kml,
  pdf, xml.
* The `history` global attribute gains `"{now} (local files)\n{now} {requestUrl}"`.
* Attributes are listed sorted case-insensitively.

## 3. Discovery responses

### 3.1 Dataset lists (`/info/index`, `/search/...`, `/categorize/a/v/index`, `/tabledap/index`)

Columns, in order (`Erddap.makePlainDatasetTable`, default configuration):

`griddap, Subset, tabledap, Make A Graph, wms, files, Title, Summary, FGDC, ISO 19115, Info,
Background Info, RSS, Email, Institution, Dataset ID`

ERDDAP drops `FGDC`, `Email`, `files` and adds `sos`, `wcs`, `Accessible` according to the
server's configuration. This implementation sends the configuration with email
subscriptions switched off: the same list without `Email`; `griddap`, `wms` and `RSS` are
empty. `FGDC` and `ISO 19115` hold the `/metadata/...xml` links for datasets that have
longitude and latitude. Rows are sorted by title. `Summary` is the summary plus
`cdm_data_type = ...` and a `VARIABLES:` list. Query parameters: `page` (default 1),
`itemsPerPage` (default 1000), `searchFor`.

`/search/advanced` parameters: `searchFor, protocol, cdm_data_type, institution,
ioos_category, keywords, long_name, standard_name, variableName, minLon, maxLon, minLat,
maxLat, minTime, maxTime`; `(ANY)` or empty means no restriction.

### 3.2 Dataset info (`/info/{datasetID}/index`)

Columns: `Row Type, Variable Name, Attribute Name, Data Type, Value`. Global attributes
come first as `attribute` rows with variable name `NC_GLOBAL`; each variable has one
`variable` row followed by its `attribute` rows.

### 3.3 `allDatasets`

Variables: `datasetID, accessible, institution, dataStructure, cdm_data_type, class, title,
minLongitude, maxLongitude, longitudeSpacing, minLatitude, maxLatitude, latitudeSpacing,
minAltitude, maxAltitude, minTime, maxTime, timeSpacing, griddap, subset, tabledap,
MakeAGraph, sos, wcs, wms, files, fgdc, iso19115, metadata, sourceUrl, infoUrl, rss, email,
testOutOfDate, outOfDate, summary`.

### 3.4 Version

* `/version` -> `ERDDAP_version=2.32\n`; with `Accept: application/json` or `?format=json`
  -> `{"version","version_full","deployment_info"}`.
* `/version_string` -> `ERDDAP_version_string=2.32.0-alpha\n`.

## 4. Errors

Every error is plain text in OPeNDAP form, with the matching HTTP status
(`EDStatic.sendError`):

```
Error {
    code=404;
    message="Not Found: Your query produced no matching results. (nRows = 0)";
}
```

| Status | When | Message starts with |
|---|---|---|
| 400 | The query can never work (syntax, unknown variable, bad value) | `Bad Request: Query error: ` |
| 404 | Unknown dataset or path; valid query with no matching rows | `Not Found: ` |
| 413 | The response would be too large | `Payload Too Large: ` |
| 500 | Anything else | `Internal Server Error: ` |

ERDDAP can be configured to send 422 instead of 404 for "no matching results"
(`use422ForNoDataStatusCode`); the default, used here, is 404.

## 5. Response headers

* CORS (`http/CorsResponseFilter.java`): `Access-Control-Allow-Origin`, `-Methods`, `-Headers`.
* `Content-Encoding: gzip` when the client sends `Accept-Encoding: gzip`.
* DAP responses add `XDODS-Server: dods/3.7` and `Content-Description`.

## 6. Login (differs from ERDDAP)

ERDDAP signs users in through `/login.html` (Google, ORCID or custom accounts), keeps a
session cookie and checks each dataset's `<accessibleTo>` roles. This implementation
replaces that with one username and password per dataset, set in the dataset's config
file and sent with HTTP Basic authentication.

* A dataset without a login is public.
* Every request for a private dataset (`/tabledap/{id}.*`, `/info/{id}/...`, `/files/{id}...`,
  `/metadata/.../{id}_*.xml`) needs `Authorization: Basic ...`. Without valid credentials
  the answer is `401` with `WWW-Authenticate: Basic realm="ERDDAP"` and ERDDAP's wording:
  `loggedInAs=null isn't authorized to access datasetID=...`.
* Lists (`/info/index`, `/search/...`, `/categorize/...`, `/tabledap/index`, `allDatasets`,
  `sitemap.xml`) show public datasets plus those the supplied credentials open, as ERDDAP
  does with its default `listPrivateDatasets=false`. `allDatasets.accessible` is `public`
  or `yes`.
* FGDC/ISO records of a private dataset say `Authorized users only`, as ERDDAP's do.
