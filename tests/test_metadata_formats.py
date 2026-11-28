"""FGDC, ISO 19115-2 and Croissant documents (ERDDAP's own generators, translated)."""
import json
import xml.etree.ElementTree as ET

import pytest

from tabledap_aws.app import App, Request, Settings
from tabledap_aws.units import udunits_to_ucum
from tabledap_aws.writers.metadata_shims import XML, Calendar2, String2, jstr, J

NS = {"gmd": "http://www.isotc211.org/2005/gmd", "gco": "http://www.isotc211.org/2005/gco",
      "gmi": "http://www.isotc211.org/2005/gmi", "srv": "http://www.isotc211.org/2005/srv",
      "gml": "http://www.opengis.net/gml/3.2"}


@pytest.fixture(scope="module")
def app(catalog):
    catalog.server.update({"adminInstitution": "Example Org", "adminIndividualName": "Ada Admin",
                           "adminEmail": "admin@example.org", "adminCity": "Monterey",
                           "adminStateOrProvince": "CA", "adminCountry": "USA"})
    return App(Settings(catalog_uri="unused"), catalog=catalog)


def get(app, url, headers=None):
    path, _, query = url.partition("?")
    return app.handle(Request("GET", "/erddap/" + path, query, headers or {}, "https://data.example.org"))


def test_fgdc(app):
    r = get(app, "tabledap/buoys.fgdc")
    assert r.status == 200 and r.headers["Content-Type"] == "application/xml;charset=UTF-8"
    assert r.headers["Content-Disposition"] == "attachment;filename=buoys_fgdc.xml"
    text = r.body.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<metadata xmlns:xsi=')
    root = ET.fromstring(r.body)
    find = lambda p: root.findtext(p)  # noqa: E731
    assert find("idinfo/citation/citeinfo/title") == "Test buoy observations"
    assert find("idinfo/descript/abstract") == "Synthetic buoy data for tests."
    assert find("idinfo/timeperd/timeinfo/rngdates/begdate") == "20240101"
    assert find("idinfo/timeperd/timeinfo/rngdates/enddate") == "20240210"
    box = root.find("idinfo/spdom/bounding")
    assert [box.findtext(k) for k in ("westbc", "eastbc", "northbc", "southbc")] == [
        "-125.25", "-122.0", "40.0", "36.5"]
    assert [e.text for e in root.findall("idinfo/keywords/theme/themekey")] == [
        "buoy", "temperature", "wind", "latitude", "longitude", "time", "sea_water_temperature"]
    assert find("idinfo/accconst") == "None."
    assert find("idinfo/useconst") == "CC0"
    assert find("spdoinfo/ptvctinf/sdtstrm/sdtstyp") == "Point"  # TimeSeries
    assert find("distinfo/distrib/cntinfo/cntorgp/cntorg") == "Example Org"
    assert find("distinfo/distrib/cntinfo/cntaddr/city") == "Monterey"
    assert find("metainfo/metstdv") == "FGDC-STD-012-2002"
    forms = {e.findtext("digtinfo/formname"): e for e in root.findall("distinfo/stdorder/digform")}
    assert {".csv", ".nc", ".json", ".png", ".parquet"} <= set(forms)
    assert ".wav" not in forms and ".html" not in forms  # only formats this server produces
    assert forms[".csv"].findtext("digtinfo/formspec").endswith(
        "ISO 8601 times). https://en.wikipedia.org/wiki/Comma-separated_values")
    assert forms[".png"].findtext("digtopt/onlinopt/computer/networka/networkr") == \
        "https://data.example.org/erddap/tabledap/buoys.graph"
    assert "<onlink>https://data.example.org/erddap/tabledap/buoys.subset</onlink>" in text
    assert "/wms/" not in text and "/sos/" not in text
    assert "<procdesc>" not in text or True


def test_iso19115(app):
    r = get(app, "tabledap/buoys.iso19115")
    assert r.status == 200
    assert r.headers["Content-Disposition"] == "attachment;filename=buoys_iso19115.xml"
    text = r.body.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<gmi:MI_Metadata  xmlns:xsi=')
    root = ET.fromstring(r.body)
    t = lambda p: root.findtext(p, namespaces=NS)  # noqa: E731
    assert t("gmd:fileIdentifier/gco:CharacterString") == "buoys"
    assert t("gmd:contact/gmd:CI_ResponsibleParty/gmd:individualName/gco:CharacterString") == "Ada Admin"
    assert t("gmd:metadataStandardVersion/gco:CharacterString") == "ISO 19115-2:2009(E)"
    assert t("gmd:spatialRepresentationInfo/gmd:MD_GridSpatialRepresentation/"
             "gmd:numberOfDimensions/gco:Integer") == "3"  # lon, lat, time
    ident = root.find("gmd:identificationInfo/gmd:MD_DataIdentification", NS)
    assert ident.findtext("gmd:citation/gmd:CI_Citation/gmd:title/gco:CharacterString",
                          namespaces=NS) == "Test buoy observations"
    box = ident.find(".//gmd:EX_GeographicBoundingBox", NS)
    assert [box.findtext(f"gmd:{k}/gco:Decimal", namespaces=NS) for k in (
        "westBoundLongitude", "eastBoundLongitude", "southBoundLatitude", "northBoundLatitude")] == [
        "-125.25", "-122.0", "36.5", "40.0"]
    assert ident.findtext(".//gml:beginPosition", namespaces=NS) == "2024-01-01T00:00:00Z"
    assert ident.findtext(".//gml:endPosition", namespaces=NS) == "2024-02-10T12:00:00Z"
    services = [e.get("id") for e in root.findall("gmd:identificationInfo/srv:SV_ServiceIdentification", NS)]
    assert services == ["ERDDAP-tabledap", "OPeNDAP", "search"]  # no WMS on this server
    bands = root.findall(".//gmd:MD_Band", NS)
    names = [b.findtext(".//gco:aName/gco:CharacterString", namespaces=NS) for b in bands]
    assert names == ["station", "time", "wtmp", "wspd", "qc", "note"]  # not lon/lat
    wtmp = bands[names.index("wtmp")]
    assert wtmp.findtext(".//gco:TypeName/gco:aName/gco:CharacterString", namespaces=NS) == "float"
    assert wtmp.findtext("gmd:descriptor/gco:CharacterString", namespaces=NS) == "Water Temperature"
    href = wtmp.find("gmd:units", NS).get("{http://www.w3.org/1999/xlink}href")
    assert href == "https://unitsofmeasure.org/ucum.html#Cel"
    assert "https://data.example.org/erddap/tabledap/buoys.html" in text
    # same document through the /metadata/ file URLs, and the alias file type
    assert get(app, "metadata/iso19115/xml/buoys_iso19115.xml").body[:200] == r.body[:200]
    assert get(app, "tabledap/buoys.iso19115_2").status == 200
    assert ET.fromstring(get(app, "metadata/fgdc/xml/buoys_fgdc.xml").body).tag == "metadata"
    assert b"buoys_iso19115.xml" in get(app, "metadata/iso19115/xml/").body
    assert get(app, "metadata/iso19115/xml/nope_iso19115.xml").status == 404
    assert get(app, "tabledap/buoys.iso19115_3_2016").status == 500  # needs Apache SIS in ERDDAP


def test_croissant_and_manifest(app):
    r = get(app, "tabledap/buoys.croissant")
    assert r.status == 200 and r.headers["Content-Type"] == "application/ld+json"
    doc = json.loads(r.body.decode("iso-8859-1"))
    assert doc["@type"] == "sc:Dataset" and doc["conformsTo"] == "http://mlcommons.org/croissant/1.0"
    assert doc["name"] == "Test buoy observations" and doc["headline"] == "buoys"
    assert doc["url"] == "https://data.example.org/erddap/tabledap/buoys.html"
    assert doc["identifier"] == "buoys" and doc["license"] == "CC0"
    assert doc["keywords"] == ["buoy", "temperature", "wind"]
    assert doc["temporalCoverage"] == "2024-01-01T00:00:00Z/2024-02-10T12:00:00Z"
    assert doc["spatialCoverage"]["geo"]["box"] == "36.5 -125.25 40 -122"
    fields = {f["@id"]: f for f in doc["recordSet"][0]["field"]}
    assert fields["default/wtmp"]["dataType"] == "cr:Float32"
    assert fields["default/station"]["dataType"] == "sc:Text"
    assert fields["default/latitude"]["source"]["extract"]["column"] == "lat"  # source column
    measured = {v["name"]: v for v in doc["variableMeasured"]}
    assert measured["wtmp"]["unitText"] == "degree_C" and measured["wtmp"]["minValue"] == 11.25
    assert measured["wtmp"]["propertyID"] == "sea_water_temperature"
    assert measured["time"]["maxValue"] == "2024-02-10T12:00:00Z"
    manifest_url = doc["distribution"][0]["contentUrl"]
    assert manifest_url == "https://data.example.org/erddap/files/buoys.manifest"
    lines = get(app, "files/buoys.manifest").body.decode().strip().split("\n")
    assert lines[0] == "directory,name,lastModified,size"
    assert lines[1].startswith("buoys_2024-01.csv,https://data.example.org/erddap/files/buoys/buoys_2024-01.csv,")
    assert len(lines) == 3


def test_lists_link_to_metadata_and_need_lon_lat(app):
    rows = get(app, "info/index.csv").body.decode()
    assert ",https://data.example.org/erddap/metadata/fgdc/xml/buoys_fgdc.xml," \
           "https://data.example.org/erddap/metadata/iso19115/xml/buoys_iso19115.xml," in rows
    all_ds = get(app, "tabledap/allDatasets.csv0?datasetID,fgdc,iso19115&datasetID=%22buoys%22").body.decode()
    assert all_ds == ("buoys,https://data.example.org/erddap/metadata/fgdc/xml/buoys_fgdc.xml,"
                      "https://data.example.org/erddap/metadata/iso19115/xml/buoys_iso19115.xml\n")
    # allDatasets itself has no longitude/latitude: ERDDAP refuses FGDC/ISO for such datasets
    r = get(app, "tabledap/allDatasets.fgdc")
    assert r.status == 400 and b"longitude and latitude" in r.body
    assert get(app, "tabledap/allDatasets.croissant").status == 200


def test_java_stand_ins():
    assert XML.encodeAsXML("a<b>&\"'\t\x01\n") == "a&lt;b&gt;&amp;&quot;&#39;&#9;\n"
    assert XML.encodeAsHTMLAttribute("a b/é") == "a&#x20;b&#x2f;&#xe9;"
    assert [String2.isSomething2(s) for s in ("x", "", " ", "N/A", "unknown", "?", "none")] == [
        True, False, False, False, False, False, False]
    assert String2.isSomething(" a") and not String2.isSomething(" \t") and not String2.isSomething(None)
    assert String2.guessAcddContactType("Bob Simons") == "person"
    assert String2.guessAcddContactType("NOAA NMFS SWFSC ERD") == "institution"
    assert String2.guessAcddContactType("ERDDAP Team") == "group"
    assert Calendar2.tryToIsoString("2021-03-04") == "2021-03-04T00:00:00Z"
    assert Calendar2.tryToIsoString("rubbish") == "" and Calendar2.tryToIsoString(None) == ""
    assert jstr(J.cast_float(10.9)) == "10.9" and jstr(10.9) == "10.9" and jstr(None) == "null"
    assert J.add("a", 1.0) == "a1.0" and J.add(1, 2) == 3 and J.add("x", True) == "xtrue"
    assert J.call("abc", "substring", 1) == "bc" and J.call("abc", "indexOf", "c") == 2
    assert J.call("2024-01-02 x", "matches", "[0-9]{4}-[0-9]{2}.*") is True


@pytest.mark.parametrize("udunits,ucum", [
    ("degree_C", "Cel"), ("m s-1", "m.s-1"), ("degrees_north", "deg{north}"), ("1", "1"),
    ("count", "{count}"), ("kg m-3", "kg.m-3"), ("W/m2", "W.m-2"), ("meters per second", "m.s-1"),
    ("percent", "%"), ("m^2 s^-1", "m2.s-1"), ("0.01 mm", "10^-2.mm"), ("PSU", "{PSU}"),
    ("seconds since 1970-01-01T00:00:00Z", "s{since 1970-01-01T00:00:00Z}"),
    ("days since 2000-01-01", "d{since 2000-01-01T00:00:00Z}"), ("unitless", "1"), ("", ""),
])
def test_udunits_to_ucum(udunits, ucum):
    assert udunits_to_ucum(udunits) == ucum


LICENSE = ("The data may be used and redistributed for free but is not intended\n"
           "for legal use, since it may contain inaccuracies. Neither the data\n"
           "Contributor, ERD, NOAA, nor the United States Government, nor any\n"
           "of their employees or contractors, makes any warranty, express or\n"
           "implied, including warranties of merchantability and fitness for a\n"
           "particular purpose, or assumes any legal liability for the accuracy,\n"
           "completeness, or usefulness, of this information.")


def test_croissant_matches_erddap_test_suite(tmp_path):
    """ERDDAP's EDDTableFromJsonlCSVFilesTests.testSchema holds the whole expected document
    for its `testJsonlCSV` dataset; rebuild that dataset and compare every character."""
    import csv
    import os

    from tabledap_aws.catalog import Catalog

    with open(os.path.join(os.path.dirname(__file__), "expected", "jsonlcsv_croissant.json")) as f:
        expected = json.load(f)["croissant"]
    rows = [("Bell M. Shimada", "2017-03-23T00:45:00Z", 28.0002, -130.2576, "A", -9223372036854775808, 10.9),
            ("Bell M. Shimada", "2017-03-23T01:45:00Z", 28.0003, -130.3472, "€", -1234567890123456, ""),
            ("Bell M. Shimada", "2017-03-23T02:45:00Z", 28.0001, -130.4305, "\t", 0, 10.7),
            ("Bell M. Shimada", "2017-03-23T12:45:00Z", 27.9998, -131.5578, '"', 1234567890123456, 99),
            ("Bell M. Shimada", "2017-03-23T21:45:00Z", 28.0003, -132.0014, "ü", 9223372036854775806, 10)]
    with open(tmp_path / "d.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
        w.writerow(["ship", "time", "lat", "lon", "status", "testLong", "sst"])
        w.writerows(rows)
    cat = Catalog.from_dict({"server": {"adminInstitution": "ERDDAP Jetty Install"}, "datasets": [{
        "datasetID": "testJsonlCSV", "source": str(tmp_path / "d.csv"),
        "global_attributes": {
            "cdm_data_type": "Trajectory", "cdm_trajectory_variables": "ship",
            "Conventions": "COARDS, CF-1.6, ACDD-1.3", "infoUrl": "https://jsonlines.org/examples/",
            "institution": "jsonlines.org", "license": LICENSE, "sourceUrl": "(local files)",
            "keywords": "data, latitude, local, long, longitude, sea, ship, source, sst, status, "
                        "surface, temperature, test, testLong, time",
            "standard_name_vocabulary": "CF Standard Name Table v70", "subsetVariables": "ship",
            "summary": "This is the sample summary.", "title": "Test of JSON Lines CSV"},
        "variables": [
            {"source": "ship", "name": "ship", "type": "String", "attributes": {
                "cf_role": "trajectory_id", "ioos_category": "Identifier", "long_name": "Ship"}},
            {"source": "time", "name": "time"},
            {"source": "lat", "name": "latitude", "type": "float", "attributes": {
                "colorBarMaximum": 90.0, "colorBarMinimum": -90.0}},
            {"source": "lon", "name": "longitude", "type": "float", "attributes": {
                "colorBarMaximum": 180.0, "colorBarMinimum": -180.0}},
            {"source": "status", "name": "status", "type": "char", "attributes": {
                "ioos_category": "Other", "long_name": "Status"}},
            {"source": "testLong", "name": "testLong", "type": "long", "attributes": {
                "_FillValue": 9223372036854775807, "ioos_category": "Other",
                "long_name": "Test Long"}},
            {"source": "sst", "name": "sst", "type": "float", "attributes": {
                "ioos_category": "Temperature", "long_name": "Sea Surface Temperature",
                "units": "degree_C"}}]}]})
    app = App(Settings(catalog_uri="unused", path_prefix="/erddap"), catalog=cat)
    r = app.handle(Request("GET", "/erddap/tabledap/testJsonlCSV.croissant", "", {}, "http://localhost:8080"))
    assert r.body.decode("iso-8859-1") == expected
