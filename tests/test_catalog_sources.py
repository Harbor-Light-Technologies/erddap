"""Per-dataset config files, and sources given as URLs."""
import functools
import http.server
import json
import os
import threading

import pytest

from tabledap_aws import storage
from tabledap_aws.app import App, Request, Settings
from tabledap_aws.catalog import Catalog, CatalogStore
from tabledap_aws.cli import main

CSV_A = "station,time,temp\nA,2024-01-01T00:00:00Z,7.5\nA,2024-01-02T00:00:00Z,8.5\n"
CSV_B = "station,time,temp\nB,2024-02-01T00:00:00Z,1.5\n"
VARIABLES = [{"source": "station", "name": "station", "type": "String"},
             {"source": "time", "name": "time"},
             {"source": "temp", "name": "temp", "type": "float"}]


class _Handler(http.server.SimpleHTTPRequestHandler):
    """Static files with ETag / If-None-Match, counting the full downloads."""

    hits: dict = {}

    def do_GET(self):  # noqa: N802
        path = self.translate_path(self.path.split("?")[0])
        if not os.path.isfile(path):
            self.send_error(404)
            return
        st = os.stat(path)
        etag = f'"{st.st_size}-{st.st_mtime_ns}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.end_headers()
            return
        name = os.path.basename(path)
        self.hits[name] = self.hits.get(name, 0) + 1
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("ETag", etag)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture()
def web(tmp_path, monkeypatch):
    root = tmp_path / "web"
    root.mkdir()
    (root / "a.csv").write_text(CSV_A)
    (root / "b.csv").write_text(CSV_B)
    _Handler.hits = {}
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_Handler, directory=str(root)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("URL_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("URL_CACHE_TTL_SECONDS", "0")  # revalidate on every use
    yield f"http://127.0.0.1:{httpd.server_address[1]}", root
    httpd.shutdown()


def write(folder, name, source, **extra):
    doc = {"source": source, "variables": VARIABLES, "global_attributes": {"title": name}, **extra}
    (folder / f"{name}.json").write_text(json.dumps(doc))


def get(app, url):
    path, _, query = url.partition("?")
    return app.handle(Request("GET", "/erddap/" + path, query, {}, "https://h"))


# ------------------------------------------------------------------ URL sources


def test_url_source_is_cached_and_revalidated(web, tmp_path):
    base, root = web
    cat = tmp_path / "catalog"
    cat.mkdir()
    write(cat, "one", {"uri": f"{base}/a.csv"})
    write(cat, "both", {"uri": [f"{base}/a.csv", f"{base}/b.csv?sig=secret"]})
    write(cat, "short", f"{base}/b.csv")  # "source" may be just the URL
    app = App(Settings(catalog_uri=str(cat)))
    assert get(app, "tabledap/one.csv0").body == b"A,2024-01-01T00:00:00Z,7.5\nA,2024-01-02T00:00:00Z,8.5\n"
    assert get(app, "tabledap/both.csv0?station,temp&temp<8").body == b"A,7.5\nB,1.5\n"
    assert get(app, "tabledap/short.csv0?station").body == b"B\n"
    for _ in range(3):
        assert get(app, "tabledap/one.csv0?temp&temp>8").body == b"8.5\n"
    assert _Handler.hits == {"a.csv": 1, "b.csv": 2}  # b.csv has two distinct URLs; no re-downloads
    # the file changes on the web server -> the next request sees the new data
    (root / "a.csv").write_text(CSV_A + "A,2024-01-03T00:00:00Z,9.5\n")
    assert get(app, "tabledap/one.csv0?temp&temp>8").body == b"8.5\n9.5\n"
    assert _Handler.hits["a.csv"] == 2
    # /files lists URL sources by name and sends the client to the URL itself
    assert get(app, "files/both/index.csv").body.decode().split("\n")[1].startswith("a.csv,")
    r = get(app, "files/both/b.csv")
    assert r.status == 302 and r.headers["Location"] == f"{base}/b.csv?sig=secret"


def test_url_problems(web, tmp_path):
    base, root = web
    cat = tmp_path / "catalog"
    cat.mkdir()
    write(cat, "missing", {"uri": f"{base}/nope.csv?token=abc"})
    write(cat, "wild", {"uri": f"{base}/*.csv"})
    write(cat, "one", {"uri": f"{base}/a.csv"})
    app = App(Settings(catalog_uri=str(cat)))
    r = get(app, "tabledap/missing.csv")
    assert r.status == 500 and b"HTTP 404" in r.body and b"token" not in r.body
    assert b"Wildcards can't be used in a URL" in get(app, "tabledap/wild.csv").body
    assert get(app, "tabledap/one.csv0?station&distinct()").body == b"A\n"
    os.remove(root / "a.csv")  # the web server loses the file: keep serving the cached copy
    assert get(app, "tabledap/one.csv0?station&distinct()").body == b"A\n"
    with pytest.raises(Exception, match="mix"):
        storage.resolve(["s3://bucket/a.csv", f"{base}/b.csv"])


# ------------------------------------------------------------------ per-dataset files


def test_one_config_file_per_dataset(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.csv").write_text(CSV_A)
    (data / "b.csv").write_text(CSV_B)
    cat = tmp_path / "catalog"
    cat.mkdir()
    write(cat, "alpha", {"uri": str(data / "a.csv")})
    write(cat, "beta", {"uri": str(data / "b.csv")}, datasetID="betaData")  # explicit ID wins
    (cat / "server.json").write_text(json.dumps({"institution": "Test Org"}))
    (cat / "notes.txt").write_text("ignored")
    store = CatalogStore(str(cat), ttl=0)
    c = store.get()
    assert sorted(c.datasets) == ["alpha", "betaData"] and c.server == {"institution": "Test Org"}
    alpha, beta = c.get("alpha"), c.get("betaData")
    assert alpha.ensure_stats()["temp"] == [7.5, 8.5]

    # change one file: only that dataset is rebuilt
    write(cat, "beta", {"uri": str(data / "b.csv")}, datasetID="betaData",
          global_attributes={"title": "A new and longer title"})
    c = store.get()
    assert c.get("alpha") is alpha and c.get("betaData") is not beta
    assert c.get("betaData").title == "A new and longer title"

    # a broken edit doesn't take the dataset (or the others) down
    (cat / "alpha.json").write_text("{ this is not json")
    c = store.get()
    assert c.get("alpha") is alpha and "alpha.json" in c.errors and "betaData" in c.datasets

    # a broken new file is skipped; a valid new file appears; a deleted file disappears
    (cat / "bad.json").write_text(json.dumps({"variables": VARIABLES}))
    write(cat, "gamma", {"uri": str(data / "a.csv")})
    write(cat, "dupe", {"uri": str(data / "a.csv")}, datasetID="gamma")
    os.remove(cat / "beta.json")
    c = store.get()
    assert sorted(c.datasets) == ["alpha", "gamma"]
    assert set(c.errors) == {"alpha.json", "bad.json", "gamma.json"} or \
        set(c.errors) == {"alpha.json", "bad.json", "dupe.json"}

    # fixing the broken file brings in the new definition
    write(cat, "alpha", {"uri": str(data / "a.csv")}, global_attributes={"title": "Fixed"})
    assert store.get().get("alpha").title == "Fixed"


def test_app_serves_from_folder_and_combined_file(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.csv").write_text(CSV_A)
    cat = tmp_path / "catalog"
    cat.mkdir()
    write(cat, "alpha", {"uri": str(data / "a.csv")})
    app = App(Settings(catalog_uri=str(cat) + "/", catalog_ttl=0))
    assert get(app, "tabledap/alpha.csv0?station&distinct()").body == b"A\n"
    assert get(app, "tabledap/later.csv").status == 404
    write(cat, "later", {"uri": str(data / "a.csv")})
    assert get(app, "tabledap/later.csv0?temp&temp>8").body == b"8.5\n"
    assert get(app, "info/index.csv").body.count(b"\n") == 3
    # the single combined file still works, and Catalog.load accepts both
    combined = tmp_path / "catalog.json"
    combined.write_text(json.dumps({"datasets": [
        {"datasetID": "x", "source": {"uri": str(data / "a.csv")}, "variables": VARIABLES}]}))
    assert sorted(Catalog.load(str(combined)).datasets) == ["x"]
    assert sorted(Catalog.load(str(cat)).datasets) == ["alpha", "later"]


def test_cli_with_folder(tmp_path, capsys):
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.csv").write_text(CSV_A)
    (data / "b.csv").write_text(CSV_B)
    combined = tmp_path / "catalog.json"
    combined.write_text(json.dumps({"server": {"institution": "X"}, "datasets": [
        {"datasetID": "x", "source": {"uri": str(data / "a.csv")}, "variables": VARIABLES},
        {"datasetID": "y", "source": {"uri": str(data / "b.csv")}, "variables": VARIABLES}]}))
    cat = tmp_path / "catalog"
    main(["split", str(combined), str(cat)])
    assert sorted(os.listdir(cat)) == ["server.json", "x.json", "y.json"]
    main(["init-dataset", "--id", "z", "--source", str(data / "*.csv"), "--out", str(cat)])
    main(["stats", str(cat), "--only", "y", "--write"])
    assert json.loads((cat / "y.json").read_text())["stats"]["temp"] == [1.5, 1.5]
    assert "stats" not in json.loads((cat / "x.json").read_text())
    (cat / "broken.json").write_text("{}")
    with pytest.raises(SystemExit) as e:
        main(["check", str(cat)])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "FAIL  broken.json" in out and "ok    z" in out and "ok    x" in out
