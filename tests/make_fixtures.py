"""Builds the test datasets.

`nccsv_scalar` recreates ERDDAP's own `testNccsvScalar11` test dataset (see
EDDTableFromNccsvFilesTests.java in the ERDDAP repo) so our output can be compared
with the output ERDDAP's test-suite expects.
"""
from __future__ import annotations

import csv
import json
import os

SHIP = " a\t~ü,\n'z\"€"

KEYWORDS = (
    "center, data, demonstration, Earth Science > Oceans > Ocean Temperature > Sea Surface "
    "Temperature, environmental, erd, fisheries, identifier, laboratory, latitude, long, "
    "longitude, marine, national, nccsv, nmfs, noaa, ocean, oceans, pacific, pmel, science, sea, "
    "sea_surface_temperature, service, ship, southwest, sst, status, surface, swfsc, temperature, "
    "test, testLong, time, trajectory"
)


def nccsv_scalar(root: str) -> dict:
    os.makedirs(root, exist_ok=True)
    rows = [
        (SHIP, "2017-03-23T00:45:00Z", 28.0002, -130.2576, "A", -128, 0, -9223372036854775808, 0, 10.9),
        (SHIP, "2017-03-23T01:45:00Z", 28.0003, -130.3472, "€", 0, 127, -9007199254740992, 9223372036854775807, 10.0),
        (SHIP, "2017-03-23T02:45:00Z", 28.0001, -130.4305, "\t", 126, 254, 9223372036854775806, 18446744073709551614, 99),
        (SHIP, "2017-03-23T12:45:00Z", 27.9998, -131.5578, '"', "", "", "", "", ""),
        (SHIP, "2017-03-23T21:45:00Z", 28.0003, -132.0014, "ü", "", "", "", "", ""),
        (SHIP, "2017-03-23T23:45:00Z", 28.0002, -132.1591, "?", "", "", "", "", ""),
    ]
    path = os.path.join(root, "testScalar.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
        w.writerow(["ship", "time", "lat", "lon", "status", "testByte", "testUByte", "testLong",
                    "testULong", "sst"])
        w.writerows(rows)
    t = lambda ty, v: {"type": ty, "value": v}  # noqa: E731
    return {
        "datasetID": "testNccsvScalar11",
        "source": {"uri": path, "format": "csv"},
        "global_attributes": {
            "cdm_data_type": "Trajectory",
            "cdm_trajectory_variables": "ship",
            "Conventions": "COARDS, CF-1.10, ACDD-1.3",
            "creator_email": "bob.simons@noaa.gov",
            "creator_name": "Bob Simons",
            "creator_type": "person",
            "creator_url": "https://www.pfeg.noaa.gov",
            "infoUrl": "https://erddap.github.io/docs/user/nccsv-1.20",
            "institution": "NOAA NMFS SWFSC ERD, NOAA PMEL",
            "keywords": KEYWORDS,
            "keywords_vocabulary": "GCMD Science Keywords",
            "license": '"NCCSV Demonstration" by Bob Simons and Steve Hankin is licensed under '
                       "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ .",
            "sourceUrl": "(local files)",
            "standard_name_vocabulary": "CF Standard Name Table v55",
            "subsetVariables": "ship, status, testLong",
            "summary": "This is a paragraph or two describing the dataset.",
            "title": "NCCSV Demonstration",
        },
        "variables": [
            {"source": "ship", "name": "ship", "type": "String",
             "attributes": {"cf_role": "trajectory_id", "ioos_category": "Identifier",
                            "long_name": "Ship"}},
            {"source": "time", "name": "time", "time_format": "iso8601"},
            {"source": "lat", "name": "latitude", "type": "double",
             "attributes": {"colorBarMaximum": 90.0, "colorBarMinimum": -90.0}},
            {"source": "lon", "name": "longitude", "type": "double",
             "attributes": {"colorBarMaximum": 180.0, "colorBarMinimum": -180.0}},
            {"source": "status", "name": "status", "type": "char",
             "attributes": {"comment": "From http://some.url.gov/someProjectDocument , Table C",
                            "ioos_category": "Unknown", "long_name": "Status"}},
            {"source": "testByte", "name": "testByte", "type": "byte",
             "attributes": {"_FillValue": 127, "ioos_category": "Unknown", "units": "1"}},
            {"source": "testUByte", "name": "testUByte", "type": "ubyte",
             "attributes": {"_FillValue": 255, "ioos_category": "Unknown", "units": "1"}},
            {"source": "testLong", "name": "testLong", "type": "long",
             "attributes": {"_FillValue": 9223372036854775807, "ioos_category": "Unknown",
                            "long_name": "Test of Longs", "units": "1"}},
            {"source": "testULong", "name": "testULong", "type": "ulong",
             "attributes": {"_FillValue": 18446744073709551615, "ioos_category": "Unknown",
                            "long_name": "Test ULong", "units": "1"}},
            {"source": "sst", "name": "sst", "type": "float",
             "attributes": {
                 "colorBarMaximum": 32.0, "colorBarMinimum": 0.0, "ioos_category": "Temperature",
                 "long_name": "Sea Surface Temperature", "missing_value": 99.0,
                 "standard_name": "sea_surface_temperature",
                 "testBytes": t("byte", [-128, 0, 127]),
                 "testChars": t("char", [",", '"', "€"]),
                 "testDoubles": t("double", [-1.7976931348623157e308, 0.0, 1.7976931348623157e308]),
                 "testFloats": t("float", [-3.4028235e38, 0.0, 3.4028235e38]),
                 "testInts": t("int", [-2147483648, 0, 2147483647]),
                 "testLongs": t("long", [-9223372036854775808, -9007199254740992, 9007199254740992,
                                         9223372036854775806, 9223372036854775807]),
                 "testShorts": t("short", [-32768, 0, 32767]),
                 "testStrings": SHIP,
                 "testUBytes": t("ubyte", [0, 127, 255]),
                 "testUInts": t("uint", [0, 2147483647, 4294967295]),
                 "testULongs": t("ulong", [0, 9223372036854775807, 18446744073709551615]),
                 "testUShorts": t("ushort", [0, 32767, 65535]),
                 "units": "degree_C"}},
        ],
    }


def buoys(root: str) -> dict:
    """A plain multi-file CSV dataset, like most real-world use."""
    os.makedirs(root, exist_ok=True)
    stations = {"A1": (36.5, -122.0), "B2": (37.25, -123.5), "C3": (40.0, -125.25)}
    for month in (1, 2):
        with open(os.path.join(root, f"buoys_2024-{month:02d}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["station", "lat", "lon", "obs_time", "wtmp", "wspd", "qc", "note"])
            for day in range(1, 11):
                for hour in (0, 12):
                    for i, (st, (lat, lon)) in enumerate(stations.items()):
                        wtmp = round(10 + i + day * 0.25 + hour / 24 + month, 2)
                        wspd = "" if (day == 3 and st == "B2") else round(3 + i * 1.5 + day % 4, 1)
                        qc = -99 if (day == 5 and st == "A1") else (day + i) % 3
                        note = "storm, gusty" if day == 7 else ""
                        w.writerow([st, lat, lon, f"2024-{month:02d}-{day:02d}T{hour:02d}:00:00Z",
                                    wtmp, wspd, qc, note])
    return {
        "datasetID": "buoys",
        "source": {"uri": os.path.join(root, "buoys_*.csv")},
        "global_attributes": {
            "title": "Test buoy observations", "summary": "Synthetic buoy data for tests.",
            "institution": "Example Org", "infoUrl": "https://example.org/buoys",
            "cdm_data_type": "TimeSeries", "cdm_timeseries_variables": "station,latitude,longitude",
            "subsetVariables": "station,latitude,longitude", "license": "CC0",
            "keywords": "buoy, temperature, wind",
        },
        "variables": [
            {"source": "station", "name": "station", "type": "String",
             "attributes": {"cf_role": "timeseries_id", "ioos_category": "Identifier",
                            "long_name": "Station"}},
            {"source": "lat", "name": "latitude", "type": "float"},
            {"source": "lon", "name": "longitude", "type": "float"},
            {"source": "obs_time", "name": "time"},
            {"source": "wtmp", "name": "wtmp", "type": "float",
             "attributes": {"long_name": "Water Temperature", "units": "degree_C",
                            "standard_name": "sea_water_temperature",
                            "ioos_category": "Temperature"}},
            {"source": "wspd", "name": "wspd", "type": "float",
             "attributes": {"long_name": "Wind Speed", "units": "m s-1", "ioos_category": "Wind"}},
            {"source": "qc", "name": "qc", "type": "short",
             "attributes": {"long_name": "Quality Flag", "missing_value": -99,
                            "ioos_category": "Quality"}},
            {"source": "note", "name": "note", "type": "String",
             "attributes": {"long_name": "Note", "ioos_category": "Unknown"}},
        ],
    }


def build(root: str) -> str:
    """Create all fixture data under root; returns the catalog path."""
    doc = {
        "server": {"base_url": "http://127.0.0.1:8080", "path_prefix": "/cwexperimental"},
        "datasets": [nccsv_scalar(os.path.join(root, "nccsv")), buoys(os.path.join(root, "buoys"))],
    }
    path = os.path.join(root, "catalog.json")
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)
    return path


if __name__ == "__main__":
    import sys

    print(build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/tabledap-fixtures"))
