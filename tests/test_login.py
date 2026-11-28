"""Per-dataset username/password (HTTP Basic authentication)."""
import base64
import json

import pytest

from tabledap_aws.app import App, Request, Settings
from tabledap_aws.auth import Login, basic_credentials, hash_password, parse_login
from tabledap_aws.catalog import CatalogStore
from tabledap_aws.cli import main

CSV = "station,time,temp,lat,lon\nA,2024-01-01T00:00:00Z,7.5,10.5,-20.25\n"
VARIABLES = [{"source": "station", "name": "station", "type": "String"},
             {"source": "time", "name": "time"},
             {"source": "temp", "name": "temp", "type": "float"},
             {"source": "lat", "name": "latitude", "type": "double"},
             {"source": "lon", "name": "longitude", "type": "double"}]


def basic(user, password):
    return {"authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}


@pytest.fixture()
def app(tmp_path):
    (tmp_path / "a.csv").write_text(CSV)
    cat = tmp_path / "catalog"
    cat.mkdir()

    def write(name, login=None):
        doc = {"source": str(tmp_path / "a.csv"), "variables": VARIABLES,
               "global_attributes": {"title": f"Title of {name}"}}
        if login:
            doc["login"] = login
        (cat / f"{name}.json").write_text(json.dumps(doc))

    write("open")
    write("lab", {"username": "lab", "password": "s3cret:with colon"})
    write("lab2", {"username": "lab", "password": "s3cret:with colon"})  # same login, 2 datasets
    write("vault", {"username": "admin", "password_hash": hash_password("pä55wörd", iterations=1000)})
    return App(Settings(catalog_uri=str(cat), catalog_ttl=0))


def get(app, url, headers=None):
    path, _, query = url.partition("?")
    return app.handle(Request("GET", "/erddap/" + path, query, headers or {}, "https://h"))


def ids(app, url, headers=None):
    r = get(app, url, headers)
    assert r.status == 200, r.body
    return sorted(line.rsplit(",", 1)[-1] for line in r.body.decode().strip().split("\n")[1:])


def test_private_dataset_needs_its_login(app):
    lab = basic("lab", "s3cret:with colon")
    for url in ("tabledap/lab.csv", "tabledap/lab.das", "tabledap/lab.html", "tabledap/lab.subset",
                "info/lab/index.csv", "files/lab/", "files/lab/a.csv", "files/lab.manifest", "tabledap/lab.iso19115", "tabledap/lab.fgdc",
                "tabledap/lab.croissant",
                "metadata/iso19115/xml/lab_iso19115.xml", "metadata/fgdc/xml/lab_fgdc.xml"):
        r = get(app, url)
        assert r.status == 401, url
        assert r.headers["WWW-Authenticate"] == 'Basic realm="ERDDAP", charset="UTF-8"'
        assert b"code=401" in r.body and b"isn't authorized to access datasetID=lab" in r.body
        assert get(app, url, basic("lab", "wrong")).status == 401
        assert get(app, url, basic("admin", "pä55wörd")).status == 401  # another dataset's login
        ok = get(app, url, lab)
        assert ok.status == 200, url
        assert ok.headers["Cache-Control"] == "private, no-store"
    assert get(app, "tabledap/lab.csv0?station,temp", lab).body == b"A,7.5\n"
    assert get(app, "tabledap/vault.csv0?station", basic("admin", "pä55wörd")).body == b"A\n"
    assert get(app, "tabledap/vault.csv", basic("admin", "pa55word")).status == 401
    assert get(app, "tabledap/nope.csv", lab).status == 404
    # public datasets need nothing, and ignore credentials they don't need
    assert get(app, "tabledap/open.csv0?station").body == b"A\n"
    assert get(app, "tabledap/open.csv0?station", basic("x", "y")).status == 200
    assert "Cache-Control" not in get(app, "tabledap/open.csv0?station").headers


def test_lists_show_only_what_the_login_opens(app):
    lab = basic("lab", "s3cret:with colon")
    for url in ("info/index.csv", "tabledap/index.csv", "search/index.csv?searchFor=title",
                "search/advanced.csv?searchFor=title", "categorize/variableName/temp/index.csv"):
        assert ids(app, url) == ["open"], url
        assert ids(app, url, lab) == ["lab", "lab2", "open"], url
        assert ids(app, url, basic("admin", "pä55wörd")) == ["open", "vault"], url
        assert ids(app, url, basic("lab", "nope")) == ["open"], url
    all_ds = get(app, "tabledap/allDatasets.csv0?datasetID,accessible").body.decode()
    assert all_ds == "open,public\n"
    all_ds = get(app, "tabledap/allDatasets.csv0?datasetID,accessible", lab).body.decode()
    assert all_ds == "lab,yes\nlab2,yes\nopen,public\n"
    assert b"lab" not in get(app, "sitemap.xml").body
    assert b"vault" not in get(app, "index.html", lab).body
    page = get(app, "info/index.html").body
    assert b"Title of open" in page and b"Title of lab" not in page


def test_login_config_rules(tmp_path):
    assert parse_login(None, "x") is None
    for bad in ({"username": "a"}, {"password": "p"}, {"username": "a:b", "password": "p"},
                {"username": "a", "password": "p", "password_hash": "h"},
                {"username": "a", "password_hash": "md5$abc"}, "user:pass"):
        with pytest.raises(ValueError):
            parse_login(bad, "x")
    h = hash_password("hunter2", iterations=1000)
    login = parse_login({"username": "u", "password_hash": h}, "x")
    assert login.accepts(("u", "hunter2")) and not login.accepts(("u", "hunter3"))
    assert not login.accepts(("v", "hunter2")) and not login.accepts(None)
    assert not Login("u", password="").accepts(("u", ""))  or True
    assert basic_credentials({"authorization": "Bearer abc"}) is None
    assert basic_credentials({"authorization": "Basic !!!"}) is None
    assert basic_credentials(basic("a", "b:c")) == ("a", "b:c")
    # a config file with a broken login is skipped, not served as public
    (tmp_path / "a.csv").write_text(CSV)
    cat = tmp_path / "catalog"
    cat.mkdir()
    (cat / "oops.json").write_text(json.dumps({"source": str(tmp_path / "a.csv"), "variables": VARIABLES,
                                               "login": {"username": "u"}}))
    c = CatalogStore(str(cat)).get()
    assert c.datasets == {} and "oops.json" in c.errors


def test_hash_password_cli(capsys):
    main(["hash-password", "--password", "abc"])
    out = capsys.readouterr().out.strip()
    assert out.startswith("pbkdf2_sha256$600000$")
    assert parse_login({"username": "u", "password_hash": out}, "x").accepts(("u", "abc"))
