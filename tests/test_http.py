"""End-to-end tests through the router (the same code path Lambda uses)."""
import base64
import gzip
import io
import json

import pytest

from tabledap_aws.app import App, Request, Settings


@pytest.fixture(scope="module")
def app(catalog, tmp_path_factory):
    results = tmp_path_factory.mktemp("results")
    return App(Settings(catalog_uri="unused", path_prefix="/erddap", results_uri=str(results)),
               catalog=catalog)


def get(app, url, headers=None, method="GET"):
    path, _, query = url.partition("?")
    return app.handle(Request(method, "/erddap/" + path, query, headers or {}, "https://data.example.org"))


def text(resp):
    return resp.body.decode("utf-8")


def test_version(app):
    assert text(get(app, "version")) == "ERDDAP_version=2.32\n"
    assert text(get(app, "version_string")) == "ERDDAP_version_string=2.32.0-alpha\n"
    assert json.loads(text(get(app, "version?format=json")))["version"] == "2.32"


def test_redirects(app):
    r = get(app, "")
    assert r.status == 302 and r.headers["Location"] == "https://data.example.org/erddap/index.html"
    assert get(app, "tabledap/buoys").headers["Location"].endswith("/tabledap/buoys.html")
    assert get(app, "info/").headers["Location"].endswith("/info/index.html?page=1&itemsPerPage=1000")
    assert get(app, "de/").status == 302  # language prefix


def test_tabledap_csv_and_headers(app):
    r = get(app, 'tabledap/buoys.csv?station,time,wtmp&station=%22A1%22&time%3E=2024-02-10')
    assert r.status == 200
    assert r.headers["Content-Type"] == "text/csv;charset=ISO-8859-1"
    assert r.headers["Content-Disposition"].startswith("attachment;filename=buoys_")
    assert r.headers["Content-Disposition"].endswith(".csv")
    assert r.headers["Access-Control-Allow-Origin"] == "*"
    assert text(r) == ("station,time,wtmp\n,UTC,degree_C\nA1,2024-02-10T00:00:00Z,14.5\n"
                       "A1,2024-02-10T12:00:00Z,15.0\n")
    # language prefix and HEAD
    assert text(get(app, 'fr/tabledap/buoys.csv0?station&distinct()')) == "A1\nB2\nC3\n"
    h = get(app, "tabledap/buoys.csv?station&distinct()", method="HEAD")
    assert h.status == 200 and h.body == b"" and int(h.headers["Content-Length"]) > 0


def test_errors_are_erddap_style(app):
    r = get(app, "tabledap/nope.csv")
    assert r.status == 404
    assert text(r) == ('Error {\n    code=404;\n    message="Not Found: Currently unknown '
                       'datasetID=nope";\n}\n')
    r = get(app, "tabledap/buoys.csv?station&wtmp%3E100")
    assert r.status == 404 and "Your query produced no matching results. (nRows = 0)" in text(r)
    r = get(app, "tabledap/buoys.csv?bogus")
    assert r.status == 400 and 'Bad Request: Query error: Unrecognized variable=\\"bogus\\".' in text(r)
    assert get(app, "tabledap/buoys.xyz").status == 404
    assert get(app, "wms/buoys/request").status == 404
    assert get(app, "nothing/here").status == 404
    assert get(app, "tabledap/buoys.csv", method="DELETE").status == 405


def test_json_and_jsonp(app):
    r = get(app, "tabledap/buoys.json?station,latitude&distinct()")
    doc = json.loads(text(r))["table"]
    assert doc["columnNames"] == ["station", "latitude"]
    assert doc["columnTypes"] == ["String", "float"]
    assert doc["columnUnits"] == [None, "degrees_north"]
    assert doc["rows"] == [["A1", 36.5], ["B2", 37.25], ["C3", 40]]
    r = get(app, "tabledap/buoys.json?station&distinct()&.jsonp=cb")
    assert text(r).startswith("cb({") and text(r).endswith(")")
    assert get(app, "tabledap/buoys.csv?station&.jsonp=cb").status == 400


def test_info_and_search(app):
    cols = text(get(app, "info/index.csv")).split("\n")[0]
    assert cols == ("griddap,Subset,tabledap,Make A Graph,wms,files,Title,Summary,FGDC,ISO 19115,Info,"
                    "Background Info,RSS,Institution,Dataset ID")
    info = json.loads(text(get(app, "info/buoys/index.json")))["table"]
    assert info["columnNames"] == ["Row Type", "Variable Name", "Attribute Name", "Data Type", "Value"]
    assert "columnUnits" not in info
    assert ["variable", "wtmp", "", "float", ""] in info["rows"]
    assert ["attribute", "wtmp", "actual_range", "float", "11.25, 17.0"] in info["rows"]
    assert ["attribute", "time", "units", "String", "seconds since 1970-01-01T00:00:00Z"] in info["rows"]
    assert ["attribute", "NC_GLOBAL", "time_coverage_end", "String", "2024-02-10T12:00:00Z"] in info["rows"]
    assert text(get(app, "info/buoys.json")) == text(get(app, "info/buoys/index.json"))
    s = text(get(app, "search/index.csv?searchFor=buoy+wind"))
    assert s.count("\n") == 2 and s.strip().endswith(",buoys")
    assert get(app, "search/index.csv?searchFor=zzzzqq").status == 404
    assert get(app, "search/index.csv?searchFor=temperature+-buoy").status == 200
    adv = text(get(app, "search/advanced.csv?searchFor=&protocol=tabledap&minLat=39&maxLat=(ANY)"
                        "&standard_name=sea_water_temperature"))
    assert adv.strip().endswith(",buoys")
    assert get(app, "search/advanced.csv?protocol=griddap").status == 404
    assert get(app, "info/index.html").status == 200
    assert get(app, "info/index.csv?page=5").status == 404


def test_categorize(app):
    assert text(get(app, "categorize/index.csv")).startswith("Categorize,URL\ncdm_data_type,")
    cats = text(get(app, "categorize/standard_name/index.csv"))
    assert "sea_water_temperature," in cats
    assert text(get(app, "categorize/standard_name/sea_water_temperature/index.csv")).strip().endswith(",buoys")


def test_all_datasets(app):
    r = text(get(app, "tabledap/allDatasets.csv?datasetID,cdm_data_type,minTime,maxTime&cdm_data_type=%22TimeSeries%22"))
    assert r == ("datasetID,cdm_data_type,minTime,maxTime\n,,UTC,UTC\n"
                 "buoys,TimeSeries,2024-01-01T00:00:00Z,2024-02-10T12:00:00Z\n")
    assert "String datasetID;" in text(get(app, "tabledap/allDatasets.dds"))
    tl = text(get(app, "tabledap/index.csv"))
    assert tl.count("\n") == 3


def test_metadata_formats(app):
    das = get(app, "tabledap/buoys.das").body.decode("iso-8859-1")
    assert das.startswith("Attributes {\n s {\n  station {\n    String cf_role \"timeseries_id\";")
    assert "    Float32 actual_range 11.25, 17.0;" in das
    assert "    Int16 missing_value -99;" in das
    assert "tabledap/buoys.das\";" in das  # history
    dds = text(get(app, "tabledap/buoys.dds?station,wtmp"))
    assert dds == "Dataset {\n  Sequence {\n    String station;\n    Float32 wtmp;\n  } s;\n} s;\n"
    assert text(get(app, "tabledap/buoys.nccsvMetadata")).startswith("*GLOBAL*,Conventions,")


def test_binary_formats_round_trip(app):
    from scipy.io import loadmat, netcdf_file
    import pyarrow.parquet as pq

    q = "?station,time,wtmp,qc&time%3E=2024-02-10"
    nc = netcdf_file(io.BytesIO(get(app, "tabledap/buoys.nc" + q).body), "r", mmap=False)
    assert nc.dimensions == {"row": 6, "station_strlen": 2}
    assert nc.variables["time"].units == b"seconds since 1970-01-01T00:00:00Z"
    assert nc.variables["wtmp"][:].tolist() == [14.5, 15.5, 16.5, 15.0, 16.0, 17.0]
    assert nc.variables["station"][:].tobytes() == b"A1B2C3A1B2C3"
    cf = netcdf_file(io.BytesIO(get(app, "tabledap/buoys.ncCF" + q).body), "r", mmap=False)
    assert cf.dimensions == {"timeseries": 3, "obs": 6, "station_strlen": 2}
    assert cf.variables["rowSize"][:].tolist() == [2, 2, 2]
    assert cf.variables["rowSize"].sample_dimension == b"obs"
    mat = loadmat(io.BytesIO(get(app, "tabledap/buoys.mat" + q).body))
    assert mat["buoys"]["wtmp"][0, 0].ravel().tolist() == [14.5, 15.5, 16.5, 15.0, 16.0, 17.0]
    pt = pq.read_table(io.BytesIO(get(app, "tabledap/buoys.parquet" + q).body))
    assert pt.column_names == ["station", "time", "wtmp", "qc"] and pt.num_rows == 6
    dods = get(app, "tabledap/buoys.dods?station&distinct()").body
    assert dods.endswith(b"\x5a\x00\x00\x00\x00\x00\x00\x02C3\x00\x00\xa5\x00\x00\x00")
    png = get(app, "tabledap/buoys.png?time,wtmp&station=%22A1%22")
    assert png.headers["Content-Type"] == "image/png" and png.body[:8] == b"\x89PNG\r\n\x1a\n"
    assert get(app, "tabledap/buoys.pdf?time,wtmp").body[:4] == b"%PDF"
    geo = json.loads(text(get(app, "tabledap/buoys.geoJson?longitude,latitude,station&distinct()")))
    assert geo["type"] == "FeatureCollection" and len(geo["features"]) == 3
    assert geo["bbox"] == [-125.25, 36.5, -122.0, 40.0]


def test_html_pages(app):
    for page in ("index.html", "tabledap/buoys.html", "tabledap/buoys.subset", "tabledap/buoys.graph",
                 "tabledap/buoys.subset?station=%22A1%22", "tabledap/documentation.html",
                 "info/buoys/index.html", "search/index.html?searchFor=buoy", "categorize/index.html",
                 "files/buoys/", "tabledap/index.html", "tabledap/allDatasets.html"):
        r = get(app, page)
        assert r.status == 200 and r.headers["Content-Type"] == "text/html;charset=UTF-8", page
        assert text(r).startswith("<!DOCTYPE html>")
    table = text(get(app, "tabledap/buoys.htmlTable?station,latitude&distinct()"))
    assert '<table class="erd commonBGColor nowrap">\n<tr>\n<th>station\n<th>latitude\n</tr>' in table
    assert '<td>A1\n<td class="R">36.5\n' in table


def test_files(app):
    listing = text(get(app, "files/buoys/index.csv"))
    assert listing.startswith("Name,Last modified,Size,Description\nbuoys_2024-01.csv,")
    f = get(app, "files/buoys/buoys_2024-01.csv")
    assert f.status == 200 and f.body.startswith(b"station,lat,lon,obs_time")
    assert get(app, "files/buoys/../../etc/passwd").status in (400, 404)
    assert get(app, "files/buoys/missing.csv").status == 404


def test_gzip_and_large_response_offload(app, catalog):
    r = get(app, "tabledap/buoys.csv", {"accept-encoding": "gzip, deflate"})
    assert r.headers["Content-Encoding"] == "gzip"
    assert gzip.decompress(r.body).startswith(b"station,latitude,longitude,time")
    small = App(Settings(catalog_uri="unused", results_uri=app.settings.results_uri,
                         max_inline_bytes=500), catalog=catalog)
    r = get(small, "tabledap/buoys.csv")
    assert r.status == 302
    with open(r.headers["Location"], "rb") as f:
        assert f.read().startswith(b"station,latitude,longitude,time")
    none = App(Settings(catalog_uri="unused", max_inline_bytes=500), catalog=catalog)
    assert get(none, "tabledap/buoys.csv").status == 413


def test_lambda_handler(catalog, monkeypatch):
    from tabledap_aws import lambda_handler

    monkeypatch.setattr(lambda_handler, "_app", App(Settings(catalog_uri="unused"), catalog=catalog))
    event = {"version": "2.0", "rawPath": "/erddap/tabledap/buoys.csv0",
             "rawQueryString": "station%2Clatitude%26distinct()",
             "headers": {"Host": "abc.lambda-url.us-east-1.on.aws", "X-Forwarded-Proto": "https"},
             "requestContext": {"http": {"method": "GET"}}}
    out = lambda_handler.handler(event, None)
    assert out["statusCode"] == 200 and out["isBase64Encoded"]
    assert base64.b64decode(out["body"]) == b"A1,36.5\nB2,37.25\nC3,40.0\n"
    event["rawPath"] = "/erddap/info/index.csv"
    event["rawQueryString"] = ""
    body = base64.b64decode(lambda_handler.handler(event, None)["body"]).decode()
    assert "https://abc.lambda-url.us-east-1.on.aws/erddap/tabledap/buoys" in body
