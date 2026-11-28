# Compatibility with ERDDAP

How closely this server matches ERDDAP 2.32, and where it knowingly differs.

## How parity is checked

ERDDAP's JUnit test `EDDTableFromNccsvFilesTests` holds the exact text ERDDAP produces for
a small dataset (all data types, non-ASCII strings, missing values) in most formats.
`scripts/extract_erddap_expected.py` extracts those strings, `tests/make_fixtures.py`
rebuilds the dataset as a CSV file, and `tests/test_erddap_parity.py` compares.

Matching ERDDAP's expected text: `.asc .csv .csvp .csv0 .tsv .tsvp .das .dds .dods
.esriCsv .geoJson .htmlTable (table) .itx .json .jsonlCSV1 .jsonlCSV .jsonlKVP .nccsv .nccsvMetadata
.ncoJson .odvTxt .xhtml`, and the header text of `.nc` and `.ncCF`.

Checked with real clients: erddapy (`to_pandas`, `to_xarray`, search, info), pandas
`read_csv`/`read_html`, netCDF4, xarray, SciPy (`.mat`), PyArrow (`.parquet`).

## Regular expressions

`=~` constraints are evaluated with Java's rules (`src/tabledap_aws/javaregex.py`):

* A pattern that means the same in DuckDB's RE2 engine (literals, `\d \w \s`, simple
  classes, groups, quantifiers, `\Q..\E`) is run inside the database.
* Anything else is applied in Python after the other constraints, on a stream of the
  remaining rows: look-ahead and look-behind, back-references, possessive quantifiers and
  atomic groups, `[a-z&&[^aeiou]]` set operations, `\p{Lower}`-style POSIX classes,
  `\p{IsLatin}` / `\p{InGreek}` / `\p{javaLowerCase}`, `\h \v \R \z \Z`, `\uhhhh`,
  named groups, inline flags, and every regex on a numeric variable.
* Java's defaults are kept: `\d \w \s \b` are ASCII-only, `.` stops at any line terminator.
* An invalid pattern is a 400 `Query error`.

Known gaps: `(?i)` without `(?u)` is ASCII-only in Java but folds all letters here; `^`
and `$` follow Java's rule only for the whole-value match ERDDAP performs.

## Metadata documents

`.fgdc`, `.iso19115` and `.croissant` come from ERDDAP's own Java methods, converted to
Python statement by statement (`scripts/java_to_python.py` ->
`writers/_erddap_metadata.py`). The Croissant output equals, character for character, the
document ERDDAP's test suite expects for its `testJsonlCSV` dataset. ERDDAP's tests hold no
FGDC or ISO 19115-2 expectation for a tabular dataset, so those two are checked for
well-formed XML and for the right values in the right elements, not against ERDDAP output.

## Known differences

| Area | ERDDAP | This server |
|---|---|---|
| `=~` regular expressions | Java regex | Java syntax and rules, see below; `(?i)` also folds non-ASCII letters |
| `=~` on numeric variables | matches Java's number text | matches DuckDB's number text (may differ in trailing `.0`) |
| `units("UCUM")` / `units("UDUNITS")` | converts unit strings | accepted, units returned unchanged |
| `orderByMax/Min/Closest` | ERDDAP-specific tie and missing-value handling | rows whose last key is missing are dropped; ties keep the first/last sorted row |
| `orderByMean` | adds `cell_methods`; some type rules | mean/sum as float or double; strings kept only if constant within the group |
| Full-text search ranking | weighted by field, with stemming rules | weighted by field (ID, title, variable names, keywords, everything else) |
| `.png` / `.pdf` | ERDDAP's own renderer, land mask, colour bars | matplotlib; same sizes, variables and `.draw .vars .marker .color .xRange .yRange .size .bgColor .legend`; no land mask, `.colorBar` ignored |
| `.kml` | time-series placemarks with links | one placemark per row |
| `.html`, `.subset`, `.graph` | ERDDAP's forms | own, simpler pages with the same purpose and URLs |
| `.htmlTable` | ERDDAP banner, CSS and footer around the table | minimal page around the identical table |
| `.mat`, `.parquet` | Java writers | SciPy / PyArrow writers: same content, different bytes |
| `.ncCF` | all CF feature types | Point, TimeSeries, Trajectory, Profile (not TimeSeriesProfile / TrajectoryProfile) |
| `.dods` with 64-bit integers | declared `Float64` but the integer's own 8 bytes are sent | same, on purpose, to stay byte-identical |
| Dataset list columns | depend on server config | the config with email subscriptions off |
| Login | `/login.html`, session cookie, roles | one username/password per dataset, HTTP Basic |
| `.fgdc`, `.iso19115` | built from `setup.xml` admin contact | admin contact comes from `server.json`; unset fields show `???`; the file type list names only formats this server produces |
| Languages | `/erddap/{lang}/...` translates pages | prefix accepted, text is English |
| Response size | streams any size | built in memory; over ~4 MB goes to S3 and the client is redirected (302) to a 15-minute URL; row cap `MAX_RESPONSE_ROWS` |
| Errors on HTML requests | Tomcat HTML error page | the same plain-text `Error { }` body as other requests |

## Not implemented

`.ncCFMA`, `.ncCFMAHeader`, `.wav`, `.iso19115_3_2016`, `.iso19139_2007` (ERDDAP builds
those two with the Apache SIS library), `.nc4`, `.nc4Header`, `.ncoJsonHeader`;
griddap, WMS, SOS, WCS, GeoServices REST, `/opensearch1.1`, `/convert`, RSS,
subscriptions, ERDDAP's `/login.html` flow, status and admin pages.
