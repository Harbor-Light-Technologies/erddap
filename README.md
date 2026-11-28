# tabledap-aws

A Python reimplementation of the tabular-data part of [ERDDAP](https://github.com/ERDDAP/erddap)
that runs on AWS Lambda and serves CSV or Parquet files from S3 or from URLs.

ERDDAP is a Java servlet. This project keeps its HTTP API (the same URLs, query syntax,
output formats and error messages) so that existing ERDDAP clients keep working, and
replaces everything behind it. It was converted from the ERDDAP source at commit
`af01c84` (version 2.32.0-alpha).

```
https://<host>/erddap/tabledap/buoys.csv?station,time,wtmp&time>=2024-01-01&station="A1"
https://<host>/erddap/tabledap/buoys.nc?time,wtmp&orderByMean("time/1day")
https://<host>/erddap/info/buoys/index.json
https://<host>/erddap/search/index.csv?searchFor=temperature
```

Contents: [The conversion](#the-conversion) · [Endpoints](#endpoints) ·
[Output formats](#output-formats) · [Authentication](#authentication) ·
[Differences from ERDDAP](#differences-from-erddap) · [Configuration](#configuration) ·
[Deploy from GitHub](#deploy-from-github) · [Develop and test](#develop-and-test)

## The conversion

| ERDDAP (Java) | Here (Python) |
|---|---|
| One servlet in Tomcat; routing in `Erddap.doGet` | One Lambda function; routing in `app.py` follows the same chain |
| `datasets.xml`, one large file | A folder of JSON files, one per dataset (`catalog.py`) |
| `EDDTable.parseUserDapQuery` | `query.py`: the same grammar and error messages |
| Reads files itself, row filtering in Java | DuckDB over a PyArrow scan of the files (`engine.py`) |
| `TableWriter*` classes, one per format | `writers/`: written to reproduce ERDDAP's output byte for byte |
| `java.util.regex` for `=~` | `javaregex.py`: Java regex syntax and rules on Python's `regex` module |
| `writeFGDC`, `writeISO19115`, `theSchemaDotOrgDatasetJson` | Translated from the Java statement by statement (`scripts/java_to_python.py`) |
| `/login.html`, sessions, roles | One username and password per dataset, HTTP Basic (`auth.py`) |
| Streams responses of any size | Builds the response in memory; large ones are handed over through S3 |

How faithfulness is checked: ERDDAP's own JUnit tests contain the exact text ERDDAP
produces for small datasets. `scripts/extract_erddap_expected.py` pulls those strings out,
the tests rebuild the same datasets as CSV files, and the outputs are compared
(`tests/test_erddap_parity.py`, `tests/test_metadata_formats.py`).

```
client -> Lambda function URL -> Lambda (container image)
                                   |- catalog/*.json  (S3)  one config file per dataset
                                   |- data files            CSV / Parquet: S3 paths or URLs
                                   |- DuckDB                filtering, distinct, projection
                                   '- results bucket  (S3)  responses too large to return inline
```

## Endpoints

All requests are `GET` (or `HEAD`) on `{base}/erddap/...`. A language prefix
(`/erddap/de/...`) is accepted and ignored. "Plain" file types for the list endpoints are
`.csv .htmlTable .itx .json .jsonlCSV1 .jsonlCSV .jsonlKVP .mat .nc .nccsv .tsv .xhtml`.

### Implemented

| Path | What it returns |
|---|---|
| `/tabledap/{datasetID}.{fileType}?{query}` | A subset of the dataset in the requested format |
| `/tabledap/{datasetID}.html` `.subset` `.graph` | Web forms: data access, faceted subset, make a graph |
| `/tabledap/index.{html\|plain}` | List of datasets |
| `/tabledap/allDatasets.{fileType}?{query}` | One row per dataset, queryable like any dataset |
| `/tabledap/documentation.html` | Short tabledap documentation |
| `/info/index.{html\|plain}` | List of datasets |
| `/info/{datasetID}/index.{html\|plain}` | A dataset's variables and attributes |
| `/search/index.{html\|plain}?searchFor=` | Full-text search |
| `/search/advanced.{html\|plain}?...` | Search by category, bounding box and time range |
| `/categorize/[{attribute}/[{value}/]]index.{html\|plain}` | Browse by `cdm_data_type`, `institution`, `ioos_category`, `keywords`, `long_name`, `standard_name`, `variableName` |
| `/files/{datasetID}/[file]` | List and download the source files |
| `/files/{datasetID}.manifest` | CSV list of the source files (what `.croissant` points to) |
| `/metadata/fgdc/xml/{datasetID}_fgdc.xml` | FGDC record |
| `/metadata/iso19115/xml/{datasetID}_iso19115.xml` | ISO 19115-2 record |
| `/index.{html\|plain}`, `/version`, `/version_string`, `/sitemap.xml` | Home page, version probes used by clients, sitemap |

### tabledap queries

```
?var1,var2&constraint&constraint&function("args")
```

* **Variables**: comma-separated; leave empty for all.
* **Constraints**: `variable OP value` with `= != < <= > >= =~`. Strings go in double
  quotes. Times are ISO 8601, seconds since 1970, `now-7days`, or `max(time)-1month`.
  `var=NaN` selects missing values. `=~` takes a Java regular expression that must match
  the whole value.
* **Functions**: `distinct()`, `orderBy`, `orderByDescending`, `orderByMax`, `orderByMin`,
  `orderByMinMax`, `orderByClosest`, `orderByLimit`, `orderByCount`, `orderByMean`,
  `orderBySum`, `addVariablesWhere`, `units`. Group variables accept rounding:
  `orderByMean("station,time/1day")`.
* **Errors** are ERDDAP's plain-text form with the matching HTTP status
  (400 bad query, 401 login needed, 404 unknown dataset or no matching rows, 413 too large):

  ```
  Error {
      code=404;
      message="Not Found: Your query produced no matching results. (nRows = 0)";
  }
  ```

The full grammar, comparison rules and response conventions are in
[`docs/API_SPEC.md`](docs/API_SPEC.md).

### Not implemented

| ERDDAP endpoint | Why |
|---|---|
| `/griddap/...`, `/wms/...`, `/rest/services/...` | They serve gridded data; this project is for tables |
| `/sos/...`, `/wcs/...` | Switched off by default in ERDDAP too |
| `/convert/...` (time, units, keywords, FIPS county, ...) | Utilities unrelated to serving datasets |
| `/rss/...`, `/subscriptions/...` | Need stored change history and outbound email |
| `/opensearch1.1/...` | Not done |
| `/login.html`, `/logout.html`, `/loginGoogle.html`, `/loginOrcid.html` | Replaced by per-dataset HTTP Basic login |
| `/status.html`, `/setDatasetFlag.txt`, `/outOfDateDatasets`, `/metrics`, `/dataProviderForm*` | Admin pages; use CloudWatch |

## Output formats

"Identical" means the output equals, character for character, what ERDDAP's test suite
expects for the same dataset.

### Implemented

| fileType | Content | Fidelity |
|---|---|---|
| `.csv` `.csvp` `.csv0` `.tsv` `.tsvp` `.tsv0` | Delimited text, ISO-8859-1 | Identical |
| `.json` `.jsonlCSV1` `.jsonlCSV` `.jsonlKVP` | JSON table, JSON Lines (`.jsonp=` supported) | Identical |
| `.htmlTable` `.xhtml` | HTML / XHTML table | Table identical; `.htmlTable` page frame is simpler |
| `.nccsv` `.nccsvMetadata` | NCCSV 1.2 | Identical |
| `.das` `.dds` `.dods` `.asc` | OPeNDAP DAP2 | Identical |
| `.geoJson` `.esriCsv` `.itx` `.odvTxt` `.ncoJson` | GeoJSON, ArcGIS CSV, Igor text, ODV, NCO JSON | Identical |
| `.dataTable` | Google Charts DataTable | Same layout; strings are JSON-escaped (ERDDAP's are not) |
| `.nc` `.ncHeader` | NetCDF-3 table and its header | Header text identical; file read back with netCDF4 and xarray |
| `.ncCF` `.ncCFHeader` | CF discrete sampling geometry, ragged array | Point, TimeSeries, Trajectory, Profile only |
| `.mat` | MATLAB v5 | Same content, different bytes |
| `.parquet` `.parquetWMeta` | Apache Parquet | Same content, different bytes |
| `.png` `.smallPng` `.largePng` `.transparentPng` `.pdf` `.smallPdf` `.largePdf` | Graphs | Same data, sizes and commands; drawn with matplotlib |
| `.kml` | Google Earth | Simpler document |
| `.fgdc` | FGDC-STD-012-2002 record | ERDDAP's generator, translated; checked structurally |
| `.iso19115` `.iso19115_2` | ISO 19115-2 / 19139 record | ERDDAP's generator, translated; checked structurally |
| `.croissant` | Croissant 1.0 JSON-LD | Identical |
| `.html` `.subset` `.graph` `.help` | Web pages | Own, simpler pages with the same URLs and purpose |

`.fgdc` and `.iso19115` need `longitude` and `latitude` variables, as in ERDDAP.

### Not implemented

| fileType | Why |
|---|---|
| `.ncCFMA` `.ncCFMAHeader` | The multidimensional-array CF layout; only the ragged layout was built |
| `.nc4` `.nc4Header` `.ncoJsonHeader` | Not done |
| `.iso19115_3_2016` `.iso19139_2007` | ERDDAP builds these with the Apache SIS Java library |
| `.wav` | Audio output; not relevant to CSV tables |

A request for one of these returns HTTP 500 with a message saying the format is not
implemented.

## Authentication

A dataset is public unless its config file has a `login`. There is one username and
password per dataset; several datasets may share the same pair.

```json
"login": { "username": "lab", "password_hash": "pbkdf2_sha256$600000$...$..." }
```

* **Clients send HTTP Basic authentication.**
  `curl -u lab:secret https://<host>/erddap/tabledap/myData.csv`; with erddapy,
  `e.to_pandas(requests_kwargs={"auth": ("lab", "secret")})`; a browser shows its own
  username and password prompt.
* **What is protected:** every route that names the dataset: `/tabledap/{id}.*`,
  `/info/{id}/...`, `/files/{id}...` and `/metadata/.../{id}_*.xml`. Without the right pair
  the answer is `401` with `WWW-Authenticate: Basic realm="ERDDAP"`.
* **Lists hide private datasets.** `/info/index`, `/search`, `/categorize`,
  `/tabledap/index`, `allDatasets` and the sitemap show public datasets plus those the
  supplied credentials open (ERDDAP's default `listPrivateDatasets=false` behaviour).
* **Make the hash** with `python -m tabledap_aws.cli hash-password`. A plain
  `"password": "..."` also works, but anyone who can read the file can read it; CI
  rejects it in `catalog/`.
* **A broken `login` fails closed:** the file does not load, so the dataset is never
  served as public by mistake.

Limits to be aware of:

* Basic authentication sends the password on every request and relies on HTTPS. Lambda
  function URLs are HTTPS-only.
* Large responses and `/files/` downloads from S3 are returned as links that work
  without the password for 15 minutes.
* The server itself is open: anyone can reach it, list the public datasets and run
  queries that cost Lambda time. There are no user accounts, roles or rate limits.
* If you put CloudFront in front, it must forward the `Authorization` header.

## Differences from ERDDAP

Everything known to behave differently from a stock ERDDAP 2.32.

### Requests

| Area | ERDDAP | Here |
|---|---|---|
| `=~` with `(?i)` | ASCII-only case folding unless `(?u)` | Also folds non-ASCII letters |
| `=~` evaluation | Always Java | Simple patterns run in DuckDB (RE2) where the meaning is the same; all others in Python with Java's rules |
| `units("UCUM")`, `units("UDUNITS")` | Converts the units strings | Accepted; units are returned unchanged |
| `orderByMax`, `orderByMin`, `orderByClosest` | ERDDAP's own tie and missing-value handling | Rows whose last key is missing are dropped; ties keep the first or last sorted row |
| `orderByMean`, `orderBySum` | Adds `cell_methods`; specific type rules | Result is float or double; a string column is kept only when constant within the group |
| Full-text search | Weighted ranking with its own word rules | Weighted by field (ID, title, variable names, keywords, everything else) |
| `/search/advanced.html` | Has a search form | Shows the results only; no form |
| Language prefix | Translates pages | Accepted; text stays English |

### Responses

| Area | ERDDAP | Here |
|---|---|---|
| Size | Streams any size | Built in memory. Over about 4 MB (after gzip) the response is written to S3 and the client gets a `302` to a 15-minute link. More than `MAX_RESPONSE_ROWS` rows is a `413` |
| Errors for `.html` requests | Tomcat HTML error page | The same plain-text `Error { }` body as every other request |
| `.png`, `.pdf` | Own renderer, land mask, colour bars | matplotlib; honours `.draw .vars .marker .color .xRange .yRange .size .bgColor .legend`; no land mask, `.colorBar` ignored |
| `.html`, `.subset`, `.graph`, `.htmlTable` frame | ERDDAP's pages | Simpler pages |
| `.dods` with 64-bit integers | Declares `Float64` but sends the integer's 8 bytes | Same, on purpose, to stay identical |
| Dataset list columns | Depend on server settings | The set for a server with email subscriptions off; `griddap`, `wms`, `RSS` are empty |
| `.fgdc`, `.iso19115` | Admin contact from `setup.xml` | Admin contact from `server.json` (`???` when unset); the list of download formats names only formats this server produces |
| `history` attribute, `actual_range` | From the dataset's load time and files | Same rules; ranges are recomputed hourly unless stored in the config file |

### Operation

| Area | ERDDAP | Here |
|---|---|---|
| Login | Google / ORCID / custom accounts, session cookie, roles per dataset | One username and password per dataset, HTTP Basic |
| Dataset definitions | `datasets.xml`, reloaded on a flag or schedule | JSON file per dataset, checked every 60 seconds |
| Data sources | Many `EDDTableFrom...` classes (files, databases, remote servers) | CSV and Parquet files at S3 paths or URLs |
| Missing-value markers in CSV | Per-dataset settings | Blank, `NaN`, `NA`, `N/A`, `null` by default; configurable |
| Source files given as URLs | Cached copies via `cacheFromUrl` | Downloaded to `/tmp`, revalidated every 5 minutes |
| Caching of responses | File cache on disk | None |
| Logging and status | `log.txt`, `/status.html`, daily report email | CloudWatch Logs |

What has not been verified: nothing has been run on AWS yet (S3 access, the container
image, the Terraform). The FGDC and ISO 19115 records are checked for well-formed XML and
correct values, not against real ERDDAP output, because ERDDAP's tests hold no expected
record for a tabular dataset.

## Configuration

There are three layers: deployment settings, server-wide settings, and one config file
per dataset.

### 1. Deployment settings

Set in `terraform/deploy.tfvars` (committed; nothing secret):

| Setting | Default | Meaning |
|---|---|---|
| `name` | `tabledap` | Prefix for every AWS resource name |
| `data_bucket_name` | `""` | Existing bucket with your data, or empty to create one |
| `catalog_prefix` | `catalog/` | Folder in the data bucket for the dataset config files |
| `memory_mb` | `3008` | Lambda memory. Responses are built in memory |
| `timeout_seconds` | `300` | Lambda timeout (function URLs allow up to 900) |
| `ephemeral_storage_mb` | `2048` | Lambda `/tmp`. Must hold every file fetched from a URL |
| `max_response_rows` | `5000000` | Row cap per response |
| `results_expiration_days` | `1` | How long offloaded large responses are kept |
| `path_prefix` | `/erddap` | URL prefix. ERDDAP clients expect `/erddap` |
| `base_url` | `""` | Public `https://host` when behind your own domain or CloudFront |
| `cors_allow_origin` | `*` | `Access-Control-Allow-Origin` |

Terraform turns these into Lambda environment variables. The complete list, for running
the server any other way:

| Variable | Default | Meaning |
|---|---|---|
| `CATALOG_URI` | required | Folder of dataset files (`s3://bucket/catalog/` or a local path), or one combined JSON file |
| `RESULTS_URI` | none | `s3://bucket/prefix` for large responses; without it they fail with 413 |
| `PATH_PREFIX` | `/erddap` | URL prefix |
| `BASE_URL` | request host | Public base URL |
| `MAX_INLINE_BYTES` | `4000000` | Larger responses go to `RESULTS_URI` |
| `MAX_RESPONSE_ROWS` | `5000000` | Row cap |
| `RESULT_URL_TTL_SECONDS` | `900` | Lifetime of links to offloaded responses and S3 files |
| `CATALOG_TTL_SECONDS` | `60` | How often the catalog folder is checked for changes |
| `STATS_TTL_SECONDS` | `3600` | How often min/max values are recomputed |
| `URL_CACHE_TTL_SECONDS` | `300` | How long a file fetched from a URL is used before checking for changes |
| `URL_CACHE_DIR` | `/tmp/...` | Where files fetched from URLs are kept |
| `CORS_ALLOW_ORIGIN` | `*` | CORS header |

### 2. Server-wide settings: `catalog/server.json`

Optional. These are ERDDAP's `setup.xml` contact details; they appear in the FGDC and ISO
19115 records.

```json
{
  "institution": "Example Org",
  "adminInstitution": "Example Org",
  "adminIndividualName": "Ada Admin",
  "adminPosition": "Data manager",
  "adminPhone": "+1 555 0100",
  "adminAddress": "1 Harbor Way",
  "adminCity": "Monterey",
  "adminStateOrProvince": "CA",
  "adminPostalCode": "93940",
  "adminCountry": "USA",
  "adminEmail": "data@example.org"
}
```

### 3. Configuring a dataset

Each dataset is one JSON file in `catalog/`. The file name is the dataset ID:
`catalog/buoys.json` is served at `/erddap/tabledap/buoys`.

```json
{
  "source": { "uri": "s3://my-bucket/buoys/*.csv" },

  "login": { "username": "lab", "password_hash": "pbkdf2_sha256$600000$...$..." },

  "global_attributes": {
    "title": "Buoy observations",
    "summary": "Hourly observations from our buoys.",
    "institution": "Example Org",
    "infoUrl": "https://example.org/buoys",
    "license": "CC-BY-4.0",
    "keywords": "buoy, temperature, wind",
    "cdm_data_type": "TimeSeries",
    "cdm_timeseries_variables": "station,latitude,longitude",
    "subsetVariables": "station,latitude,longitude"
  },

  "variables": [
    { "source": "station",  "name": "station",   "type": "String",
      "attributes": { "cf_role": "timeseries_id", "long_name": "Station", "ioos_category": "Identifier" } },
    { "source": "lat",      "name": "latitude",  "type": "float" },
    { "source": "lon",      "name": "longitude", "type": "float" },
    { "source": "obs_time", "name": "time" },
    { "source": "wtmp",     "name": "wtmp",      "type": "float",
      "attributes": { "long_name": "Water Temperature", "units": "degree_C",
                      "standard_name": "sea_water_temperature", "ioos_category": "Temperature",
                      "missing_value": -999 } }
  ]
}
```

**Step by step**

1. Draft the file from your data, then edit it:
   ```
   python -m tabledap_aws.cli init-dataset --id buoys --source "s3://my-bucket/buoys/*.csv" --out catalog
   ```
2. Check it: `python -m tabledap_aws.cli check catalog` loads every file and reads one row
   from each dataset.
3. Commit and push. The deployment copies `catalog/*.json` to S3, and the server picks up
   new and changed files within a minute. Other datasets are not disturbed. A file with a
   mistake is reported in the log and skipped; if the dataset was already being served,
   its last good version stays up.

**`source`: where the data is**

| Form | Example | Notes |
|---|---|---|
| S3 path | `"s3://my-bucket/buoys/*.csv"` | Wildcards `*` `?` `[]` and folders work. Read in place with the Lambda role. Cheapest and fastest |
| URL | `"https://example.org/data/buoys.csv"` | Fetched without credentials, cached in `/tmp`, re-checked every 5 minutes. No wildcards |
| List | `["https://.../2024.csv", "https://.../2025.csv"]` | All files form one dataset. Cannot mix `s3://` with URLs |

| `source` field | Default | Meaning |
|---|---|---|
| `uri` | required | One of the forms above (`"source": "s3://..."` is shorthand) |
| `format` | by extension | `csv` or `parquet` |
| `delimiter` | `,` | CSV column separator |
| `quote_char` | `"` | CSV quote character |
| `skip_rows` | `0` | Lines to skip before the header row |
| `encoding` | `utf8` | CSV text encoding |
| `null_values` | blank, `NaN`, `NA`, `N/A`, `null` | Text read as a missing value |

All files of a dataset must have the columns the config names. The Terraform grants the
Lambda role read access to the data bucket only; for an S3 path in another bucket, add
that bucket to the role.

**`variables`: the columns to serve**

| Field | Meaning |
|---|---|
| `source` | Column name in the files |
| `name` | Name in the API. Defaults to `source` |
| `type` | `String`, `char`, `byte`, `ubyte`, `short`, `ushort`, `int`, `uint`, `long`, `ulong`, `float`, `double` |
| `time_format` | Makes it a timestamp: `iso8601`, `epoch_seconds`, `epoch_millis`, or a `strptime` pattern such as `%d/%m/%Y %H:%M`. Times without a zone are read as UTC |
| `attributes` | Metadata such as `long_name`, `units`, `standard_name`, `ioos_category`, `missing_value`, `_FillValue` |

Names with special meaning, as in ERDDAP:

* `time` is a timestamp (`iso8601` unless `time_format` says otherwise) and sets the
  dataset's time coverage.
* `longitude`, `latitude`, `altitude`, `depth` get ERDDAP's standard units and attributes
  and set the dataset's bounding box. FGDC, ISO 19115, GeoJSON and KML need `longitude`
  and `latitude`.
* A value equal to `missing_value` or `_FillValue` counts as missing.
* `actual_range` is computed from the data; do not set it.

Attribute values: text stays text; numbers become `double`, except `_FillValue`,
`missing_value`, `valid_min` and `valid_max`, which take the variable's type. Force a
type with `{"type": "float", "value": [1, 2]}`.

**`global_attributes`: describing the dataset**

| Attribute | Used for |
|---|---|
| `title`, `summary`, `institution`, `infoUrl`, `license` | Lists, search, metadata records. Set all five |
| `keywords` | Search, categorize, FGDC, ISO, Croissant |
| `cdm_data_type` | `Point`, `TimeSeries`, `Trajectory`, `Profile`, `TimeSeriesProfile`, `TrajectoryProfile` or `Other`. Decides the `.ncCF` layout |
| `cdm_timeseries_variables` (or `_trajectory_`, `_profile_`) | The variables that are constant per station, trajectory or profile. Needed for `.ncCF`, together with a variable whose `cf_role` is `timeseries_id`, `trajectory_id` or `profile_id` |
| `subsetVariables` | Variables offered as drop-downs on the `.subset` page; keep to low-cardinality columns |
| `creator_name`, `creator_email`, `creator_type`, `date_created`, `project`, `acknowledgement` | Metadata records |

`geospatial_*`, `time_coverage_*`, `Easternmost_Easting` and the like are added
automatically.

**Other fields**

| Field | Meaning |
|---|---|
| `datasetID` | Optional; defaults to the file name. A letter followed by letters, digits or `_` |
| `login` | Optional; makes the dataset private. See [Authentication](#authentication) |
| `stats` | Optional precomputed min/max per variable, written by `python -m tabledap_aws.cli stats catalog --write`. Saves a full scan after each cold start |

More examples are in `examples/catalog/`; the reference is [`docs/CATALOG.md`](docs/CATALOG.md).

## Deploy from GitHub

Pushing to `main` runs the tests, builds the container image, applies the Terraform and
copies `catalog/*.json` to S3 (`.github/workflows/deploy.yml`). GitHub gets short-lived
AWS credentials through OIDC, so no AWS keys are stored in GitHub.

### One-time setup

1. **Create the AWS side** from your own computer, with administrator credentials:
   ```
   terraform -chdir=terraform/bootstrap init
   terraform -chdir=terraform/bootstrap apply -var github_repository=OWNER/REPO
   ```
   This makes a bucket for Terraform state, the trust between AWS and GitHub, and a
   deploy role that only this repository's `production` environment can use. If your AWS
   account already trusts GitHub Actions, add `-var create_oidc_provider=false`. Keep the
   `terraform.tfstate` file it leaves in `terraform/bootstrap/`.
2. **Copy the three outputs into GitHub**: Settings > Secrets and variables > Actions >
   Variables: `AWS_ROLE_ARN`, `AWS_REGION`, `TF_STATE_BUCKET`.
3. **Create the environment**: Settings > Environments > New environment, named
   `production`. Add required reviewers there if you want to approve each deployment.
4. **Edit `terraform/deploy.tfvars`** (bucket name, memory) and push to `main`.

The run's summary shows the ERDDAP URL. Give that URL to clients as the server address.

### Day to day

| To do this | Do this |
|---|---|
| Add or change a dataset | Add or edit `catalog/<id>.json`, push to `main` |
| Remove a dataset | Delete the file and remove it from S3, or set the repository variable `CATALOG_SYNC_DELETE=true` so deployments mirror deletions |
| Change server settings | Edit `terraform/deploy.tfvars`, push |
| Redeploy without a change | Actions > Deploy > Run workflow |
| Check a change first | Open a pull request; the CI workflow tests the code and validates every config file |

Changes that touch only `*.md`, `docs/` or `examples/` do not trigger a deployment.

The data files themselves are not stored in the repository: upload them to the data bucket
(the `data_bucket` Terraform output), or point `source.uri` at where they already are.

### Deploy from your own computer instead

Needs Docker, Terraform 1.6 or later and AWS credentials:

```
cp terraform/example.tfvars terraform/terraform.tfvars
scripts/deploy.sh
```

## Develop and test

```
pip install -e ".[dev]"
python tests/make_fixtures.py /tmp/demo
python -m tabledap_aws.cli split /tmp/demo/catalog.json /tmp/demo/catalog
python -m tabledap_aws.server /tmp/demo/catalog 8080      # http://127.0.0.1:8080/erddap/index.html
pytest
```

```
src/tabledap_aws/
  app.py            routing (follows Erddap.doGet)
  query.py          tabledap query parser
  engine.py         DuckDB + PyArrow execution
  functions.py      distinct() and the orderBy family
  javaregex.py      Java regular expressions for =~
  auth.py           per-dataset login
  catalog.py        dataset config files, reloading, ERDDAP attribute rules
  storage.py        S3 paths, URLs (cached download), local files
  discovery.py      info, search, categorize, allDatasets
  writers/          output formats
  html.py           web pages
  lambda_handler.py Lambda entry point
  server.py         local development server
  cli.py            init-dataset, check, stats, hash-password, split
catalog/            your dataset config files
terraform/          AWS infrastructure; terraform/bootstrap is the one-time GitHub setup
.github/workflows/  ci.yml (tests), deploy.yml (tests, build, deploy)
scripts/            deploy.sh, and the tools that extract and translate from ERDDAP's source
tests/              parity tests against ERDDAP's expected output, HTTP tests
docs/               API_SPEC.md, COMPATIBILITY.md, CATALOG.md
```

## License

Apache License 2.0 (see `LICENSE`). ERDDAP is developed by NOAA and contributors under the
same license; `NOTICE` lists the files here that derive from it.
