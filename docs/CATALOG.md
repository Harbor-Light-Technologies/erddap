# The dataset catalog

Each dataset has its own JSON config file. The catalog is the folder (or S3 prefix) that
holds them; it plays the role of ERDDAP's `datasets.xml`.

```
s3://my-bucket/catalog/        <- CATALOG_URI
    buoys.json                 one file per dataset; the file name is the datasetID
    ctd.json
    server.json                optional server-wide settings
```

The server checks the folder every 60 seconds (`CATALOG_TTL_SECONDS`):

* add a file: the dataset appears;
* change a file: only that dataset is reloaded, the others are untouched;
* delete a file: the dataset is removed;
* a file with a mistake in it is reported in the log and skipped. If the dataset was
  already being served, the last good version stays in service until the file is fixed.

`python -m tabledap_aws.cli check <catalog>` reports every file that fails to load.

## A dataset file

`buoys.json`:

```json
{
  "source": { "uri": "s3://my-bucket/buoys/*.csv" },
  "global_attributes": {
    "title": "Buoy observations",
    "summary": "Hourly observations from our buoys.",
    "institution": "Example Org",
    "infoUrl": "https://example.org/buoys",
    "license": "CC-BY-4.0",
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

## Where the data is: S3 path or URL

`source.uri` takes either form, or a list.

| Form | Example | Notes |
|---|---|---|
| S3 path | `"s3://my-bucket/buoys/*.csv"` | Wildcards `*` `?` `[]` and folders are allowed. Read with the Lambda role, so the role needs `s3:GetObject` and `s3:ListBucket` on that bucket (Terraform grants this for the data bucket only). |
| URL | `"https://example.org/data/buoys.csv"` | Any `http(s)` address the function can reach without logging in, including presigned and public S3 URLs. No wildcards: a web server can't be listed. |
| List | `["https://.../2024.csv", "https://.../2025.csv"]` | All files become one dataset. A list can't mix `s3://` paths with URLs. |

`"source": "https://example.org/data/buoys.csv"` is shorthand for `{"uri": ...}`.

How URLs are read: the file is downloaded to the function's `/tmp` and reused. After
`URL_CACHE_TTL_SECONDS` (default 300) the server asks the web server whether the file
changed (`ETag` / `Last-Modified`) and downloads again only if it did. If the web server
is down, the cached copy keeps being served. Consequences:

* the first request after a cold start waits for the download;
* `/tmp` must hold every URL-sourced file (`ephemeral_storage_mb` in Terraform, up to 10 GB);
* the whole file is downloaded even for a Parquet file, so S3 paths are the better choice
  for large data: they are read in place, in the same region, with no transfer charge.

For data in your own buckets use the `s3://` form. An `https://bucket.s3.amazonaws.com/...`
address is treated as a plain URL: it is fetched without credentials, so it only works for
public or presigned objects.

## Login for a dataset

Add `login` to a dataset's file to make it private. There is one username and password
per dataset; several datasets may share the same pair.

```json
{
  "login": { "username": "lab", "password_hash": "pbkdf2_sha256$600000$...$..." },
  "source": { "uri": "s3://my-bucket/private/*.csv" },
  ...
}
```

* Make the hash with `python -m tabledap_aws.cli hash-password` (it prompts for the
  password). `"password": "plain text"` also works, but then anyone who can read the
  config file can read the password.
* Clients send the pair with HTTP Basic authentication:
  `curl -u lab:secret https://.../erddap/tabledap/myData.csv`, in erddapy
  `e.auth = ("lab", "secret")`; a browser shows its own username/password prompt.
* Without the right pair the server answers 401, and the dataset is left out of lists and
  search results. A dataset without `login` stays public.
* A `login` block with a mistake in it makes the whole file fail to load; the dataset is
  never served as public by accident.

Things to know: Basic authentication sends the password with every request, so it relies
on HTTPS (the Lambda URL is HTTPS-only). Large responses and `/files/` downloads from S3
are handed over as time-limited links (15 minutes) that work without the password.

## Dataset fields

| Field | Meaning |
|---|---|
| `datasetID` | Optional. Defaults to the file name without `.json`. A letter followed by letters, digits or `_`. `allDatasets` is reserved. |
| `source.uri` | S3 path, URL, local path, or a list (see above). `url`, `uris`, `urls` are accepted as synonyms. |
| `source.format` | `csv` (default) or `parquet` (default when the path ends in `.parquet`). |
| `source.delimiter`, `quote_char`, `skip_rows`, `encoding`, `null_values` | CSV options. Blank, `NaN`, `NA`, `N/A` and `null` are read as missing by default. |
| `global_attributes` | Any ERDDAP/ACDD global attributes. `title`, `summary`, `institution`, `infoUrl` and `cdm_data_type` are worth setting. |
| `login` | Optional `{"username", "password_hash"}` (or `"password"`): makes the dataset private. |
| `stats` | Optional precomputed `{variable: [min, max]}`; written by `cli stats`. |

## Variable fields

| Field | Meaning |
|---|---|
| `source` | Column name in the files. |
| `name` | Name in the API (ERDDAP's destinationName). Defaults to `source`. |
| `type` | `String`, `char`, `byte`, `ubyte`, `short`, `ushort`, `int`, `uint`, `long`, `ulong`, `float`, `double`. |
| `time_format` | Makes the variable a timestamp: `iso8601`, `epoch_seconds`, `epoch_millis`, or a `strptime` pattern such as `%d/%m/%Y %H:%M`. Times without a zone are read as UTC. A variable named `time` defaults to `iso8601`. |
| `attributes` | Variable attributes. Strings and numbers are written as-is (numbers become `double`); `_FillValue`, `missing_value`, `valid_min`, `valid_max` take the variable's type. Use `{"type": "float", "value": [1, 2]}` to force a type. |

## Names with special meaning (as in ERDDAP)

Variables named `longitude`, `latitude`, `altitude`, `depth` and `time` get ERDDAP's
standard attributes (`units`, `axis`, `standard_name`, `_CoordinateAxisType`) and feed the
global `geospatial_*` and `time_coverage_*` attributes. `actual_range` is computed from
the data.

## `server.json`

Optional server-wide settings. The admin fields are ERDDAP's `setup.xml` contact details;
they appear in the FGDC and ISO 19115 records (as `???` when unset).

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

## Helpers

```
CAT=s3://my-bucket/catalog

# draft a config file from the data (review it, then it is live within a minute)
python -m tabledap_aws.cli init-dataset --id buoys --source "s3://my-bucket/buoys/*.csv" --out $CAT
python -m tabledap_aws.cli init-dataset --id ctd   --source "https://example.org/ctd.csv" --out $CAT

python -m tabledap_aws.cli check $CAT                       # load every file, read one row from each
python -m tabledap_aws.cli stats $CAT --only buoys --write  # precompute min/max for one dataset
python -m tabledap_aws.cli hash-password                    # make a password_hash for "login"
```

## A single combined file

`CATALOG_URI` may instead point at one file, `{"server": {...}, "datasets": [{"datasetID": ..., ...}]}`.
Datasets whose entry didn't change are still left alone on reload.
`python -m tabledap_aws.cli split catalog.json <folder>` converts it to one file per dataset.
