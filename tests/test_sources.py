"""Parquet sources, time formats, and the CLI helpers."""
import json
import os

import pyarrow as pa
import pyarrow.parquet as pq

from tabledap_aws.catalog import Catalog
from tabledap_aws.cli import init_dataset, main
from tabledap_aws.engine import run_query
from tabledap_aws.query import parse_query
from tabledap_aws.writers import WriteContext, write


def _csv(ds, query):
    q = parse_query(ds, query)
    ctx = WriteContext(ds.dataset_id, ".csv", "http://x/t.csv", query, "http://x", "t", dataset=ds)
    return write(run_query(ds, q), ctx).body.decode("iso-8859-1")


def test_parquet_source_and_time_formats(tmp_path):
    import datetime as dt

    t0 = dt.datetime(2024, 5, 1, tzinfo=dt.timezone.utc)
    table = pa.table({
        "id": pa.array([1, 2, 3], pa.int32()),
        "when": pa.array([t0 + dt.timedelta(hours=h) for h in range(3)], pa.timestamp("ms", tz="UTC")),
        "epoch_ms": pa.array([1714521600000, 1714525200000, None], pa.int64()),
        "local": pa.array(["01/05/2024 00:00", "01/05/2024 01:00", "bad"]),
        "v": pa.array([1.5, float("nan"), 3.5]),
    })
    pq.write_table(table, tmp_path / "d.parquet")
    cat = Catalog.from_dict({"datasets": [{
        "datasetID": "pq", "source": {"uri": str(tmp_path / "*.parquet")},
        "variables": [
            {"source": "id", "name": "id", "type": "int"},
            {"source": "when", "name": "time"},
            {"source": "epoch_ms", "name": "t2", "time_format": "epoch_millis"},
            {"source": "local", "name": "t3", "time_format": "%d/%m/%Y %H:%M"},
            {"source": "v", "name": "v", "type": "double"}]}]})
    ds = cat.get("pq")
    assert ds.source_format == "parquet"
    assert _csv(ds, "") == (
        "id,time,t2,t3,v\n,UTC,UTC,UTC,\n"
        "1,2024-05-01T00:00:00Z,2024-05-01T00:00:00Z,2024-05-01T00:00:00Z,1.5\n"
        "2,2024-05-01T01:00:00Z,2024-05-01T01:00:00Z,2024-05-01T01:00:00Z,NaN\n"
        "3,2024-05-01T02:00:00Z,,,3.5\n")
    assert _csv(ds, "id&time>2024-05-01T00:30:00Z&v!=NaN").split("\n")[2:] == ["3", ""]
    assert _csv(ds, "id&t2=NaN").split("\n")[2] == "3"
    assert ds.minmax("time") == (1714521600.0, 1714528800.0)


def test_cli_init_stats_check(tmp_path, capsys):
    (tmp_path / "a.csv").write_text("Station ID,lat,lon,time,temp\nA,1.5,2.5,2024-01-01T00:00:00Z,7\n"
                                    "B,3.5,4.5,2024-01-02T00:00:00Z,9\n")
    entry = init_dataset("demo", str(tmp_path / "*.csv"))
    names = {v["name"]: v for v in entry["variables"]}
    assert set(names) == {"Station_ID", "latitude", "longitude", "time", "temp"}
    assert names["temp"]["type"] == "int" and names["time"]["time_format"] == "iso8601"
    assert entry["global_attributes"]["cdm_data_type"] == "Point"
    cat_path = tmp_path / "catalog.json"
    cat_path.write_text(json.dumps({"datasets": [entry]}))
    main(["stats", str(cat_path), "--write"])
    stats = json.loads(cat_path.read_text())["datasets"][0]["stats"]
    assert stats["temp"] == [7, 9] and stats["latitude"] == [1.5, 3.5]
    try:
        main(["check", str(cat_path)])
    except SystemExit as e:
        assert e.code == 0
    assert "ok    demo" in capsys.readouterr().out
    assert os.path.exists(cat_path)
