import math

import pytest

from tabledap_aws.errors import ErddapError, NoDataError, QueryError
from tabledap_aws.engine import run_query
from tabledap_aws.query import parse_query, split_query
from tabledap_aws.timeutil import iso_to_epoch, now_to_epoch
from tabledap_aws.writers import WriteContext, write


def csv(catalog, dataset, query, ft=".csv"):
    ds = catalog.get(dataset)
    q = parse_query(ds, query)
    ctx = WriteContext(dataset, ft, "http://x/erddap/tabledap/" + dataset + ft, query,
                       "http://x/erddap", dataset, dataset=ds, jsonp=q.jsonp, display=q.display)
    return write(run_query(ds, q), ctx).body.decode("iso-8859-1")


def rows(text):
    return text.strip().split("\n")[2:]


def test_split_handles_fully_encoded_queries():
    # erddapy percent-encodes everything, including the connecting &'s
    assert split_query("a%2Cb%26time%3E%3D5%26s%3D%22x%26y%22") == ["a,b", "time>=5", 's="x&y"']
    assert split_query('a,b&s="x&y"&time%3E5') == ["a,b", 's="x&y"', "time>5"]
    assert split_query("") == [""]
    with pytest.raises(QueryError):
        split_query('a&s="unclosed')


def test_result_variables_and_all(catalog):
    assert csv(catalog, "buoys", "station,wtmp&time=2024-01-01T00:00:00Z").split("\n")[0] == "station,wtmp"
    head = csv(catalog, "buoys", "&time=2024-01-01").split("\n")
    assert head[0] == "station,latitude,longitude,time,wtmp,wspd,qc,note"
    assert head[1] == ",degrees_north,degrees_east,UTC,degree_C,m s-1,,"
    assert len(head) - 3 == 3


def test_numeric_operators(catalog):
    q = "station,wtmp&time=2024-01-01T00:00:00Z"
    assert rows(csv(catalog, "buoys", q + "&wtmp>12.25")) == ["C3,13.25"]
    assert rows(csv(catalog, "buoys", q + "&wtmp>=12.25")) == ["B2,12.25", "C3,13.25"]
    assert rows(csv(catalog, "buoys", q + "&wtmp<12.25")) == ["A1,11.25"]
    assert rows(csv(catalog, "buoys", q + "&wtmp!=12.25")) == ["A1,11.25", "C3,13.25"]
    assert rows(csv(catalog, "buoys", q + "&wtmp=12.25")) == ["B2,12.25"]
    # float32 columns compare as floats: 11.25 stored as float32 still equals 11.25
    assert rows(csv(catalog, "buoys", q + "&wtmp<=11.25")) == ["A1,11.25"]


def test_string_operators_and_regex(catalog):
    q = "station&time=2024-01-01T00:00:00Z"
    assert rows(csv(catalog, "buoys", q + '&station="B2"')) == ["B2"]
    assert rows(csv(catalog, "buoys", q + '&station!="B2"')) == ["A1", "C3"]
    assert rows(csv(catalog, "buoys", q + '&station>="b2"')) == ["B2", "C3"]  # case-insensitive
    assert rows(csv(catalog, "buoys", q + '&station=~"(A1|C3)"')) == ["A1", "C3"]
    # a regex must match the whole value
    with pytest.raises(NoDataError):
        csv(catalog, "buoys", q + '&station=~"A"')
    with pytest.raises(QueryError, match="double quotes"):
        csv(catalog, "buoys", q + "&station=B2")


def test_missing_values(catalog):
    # wspd is blank for B2 on day 3; qc uses missing_value=-99 for A1 on day 5
    assert len(rows(csv(catalog, "buoys", "station,time&wspd=NaN"))) == 4
    assert len(rows(csv(catalog, "buoys", "station,time&wspd!=NaN"))) == 116
    out = rows(csv(catalog, "buoys", "station,qc&qc=NaN&time<2024-02-01&distinct()"))
    assert out == ["A1,NaN"]
    assert '["A1", null]' in csv(catalog, "buoys", "station,qc&qc=NaN&distinct()", ".json")


def test_time_constraints(catalog):
    assert iso_to_epoch("2024-01-01") == 1704067200
    assert iso_to_epoch("2024-01-01T12:30") == 1704067200 + 12.5 * 3600
    assert iso_to_epoch("2024-01-01T00:00:00-08:00") == 1704067200 + 8 * 3600
    assert iso_to_epoch("2024-01") == 1704067200
    assert rows(csv(catalog, "buoys", 'time&station="A1"&time>=max(time)-12hours')) == [
        "2024-02-10T00:00:00Z", "2024-02-10T12:00:00Z"]
    assert rows(csv(catalog, "buoys", 'time&station="A1"&time=1704067200')) == ["2024-01-01T00:00:00Z"]
    assert rows(csv(catalog, "buoys", 'time&station="A1"&time<min(time)+1day')) == [
        "2024-01-01T00:00:00Z", "2024-01-01T12:00:00Z"]
    with pytest.raises(NoDataError):
        csv(catalog, "buoys", "time&time>now-7days")
    from datetime import datetime, timezone

    now = datetime(2024, 3, 31, 12, 0, 0, tzinfo=timezone.utc)
    assert now_to_epoch("now-1month", now) == datetime(2024, 2, 29, 12, 0, 1, tzinfo=timezone.utc).timestamp()
    assert now_to_epoch("now-2", now) == now.timestamp() - 1
    with pytest.raises(QueryError):
        now_to_epoch("now-5fortnights")


def test_errors(catalog):
    for bad, match in [("nope", "Unrecognized variable"), ("station,station", "listed twice"),
                       ("station&nope>5", "Unrecognized variable"),
                       ("station&wtmp>abc", "Numeric tests"), ("station&wtmp", "No operator"),
                       ('station&orderBy("wtmp")', "isn't in the list of results variables"),
                       ('station&orderByLimit("station")', "limitN"),
                       ("station&time>2024-13-45", "Invalid ISO"),
                       ("station&.jsonp=bad-name", "jsonp")]:
        with pytest.raises(QueryError, match=match):
            csv(catalog, "buoys", bad)
    with pytest.raises(ErddapError) as e:
        catalog.get("missing")
    assert e.value.status == 404 and "Currently unknown datasetID=missing" in e.value.body()


def test_functions(catalog):
    assert rows(csv(catalog, "buoys", "station,latitude&distinct()")) == ["A1,36.5", "B2,37.25", "C3,40.0"]
    assert rows(csv(catalog, "buoys", 'station,wtmp&orderByMax("station,wtmp")')) == [
        "A1,15.0", "B2,16.0", "C3,17.0"]
    assert rows(csv(catalog, "buoys", 'station,wtmp&orderByMin("station,wtmp")')) == [
        "A1,11.25", "B2,12.25", "C3,13.25"]
    assert rows(csv(catalog, "buoys", 'wtmp&orderByMinMax("wtmp")')) == ["11.25", "17.0"]
    assert rows(csv(catalog, "buoys", 'station,wspd&orderByCount("station")')) == [
        "A1,40", "B2,36", "C3,40"]
    assert csv(catalog, "buoys", 'station,wspd&orderByCount("station")').split("\n")[1] == ",count"
    assert rows(csv(catalog, "buoys", 'station,time&orderByLimit("station,1")')) == [
        "A1,2024-01-01T00:00:00Z", "B2,2024-01-01T00:00:00Z", "C3,2024-01-01T00:00:00Z"]
    assert rows(csv(catalog, "buoys", 'station,time,wtmp&station="A1"&orderByMean("station,time/1month")')) == [
        "A1,2024-01-01T00:00:00Z,12.625", "A1,2024-02-01T00:00:00Z,13.625"]
    assert rows(csv(catalog, "buoys", 'time,wtmp&station="A1"&time<2024-01-03&orderByDescending("time")'))[0] \
        == "2024-01-02T12:00:00Z,12.0"
    out = rows(csv(catalog, "buoys", 'station,time&station="A1"&time<2024-01-11&orderByClosest("station,time/5days")'))
    # 5-day bins are multiples of 5 days since 1970: 2024-01-03 and 2024-01-08 here
    assert out == ["A1,2024-01-03T00:00:00Z", "A1,2024-01-08T00:00:00Z"]
    total = rows(csv(catalog, "buoys", 'station,wspd&orderBySum("station")'))
    assert total[0].startswith("A1,") and math.isclose(float(total[0].split(",")[1]), 180.0)
