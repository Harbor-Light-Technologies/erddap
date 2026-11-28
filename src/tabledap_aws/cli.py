"""Command-line helpers.

The catalog is a folder (or S3 prefix) holding one JSON file per dataset.

    python -m tabledap_aws.cli init-dataset --id buoys --source "s3://bucket/buoys/*.csv" [--out CATALOG]
    python -m tabledap_aws.cli init-dataset --id ctd --source "https://example.org/ctd.csv" [--out CATALOG]
        Inspect the source files and draft the dataset's config file (review it before use).

    python -m tabledap_aws.cli stats CATALOG [--only buoys] [--write]
        Compute each variable's min/max (ERDDAP's actual_range) and store them in the config
        file(s), so the server doesn't have to scan the data after a cold start.

    python -m tabledap_aws.cli check CATALOG
        Load the catalog and run a 1-row query against every dataset.

    python -m tabledap_aws.cli hash-password
        Turn a password into the "password_hash" value for a dataset's "login".

    python -m tabledap_aws.cli split catalog.json CATALOG
        Convert a combined catalog.json into one file per dataset.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

import pyarrow as pa

from . import storage
from .catalog import Catalog

_GUESS = {"lat": "latitude", "latitude": "latitude", "lon": "longitude", "long": "longitude",
          "longitude": "longitude", "time": "time", "datetime": "time", "date": "time",
          "timestamp": "time", "depth": "depth", "altitude": "altitude"}


def _safe_name(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", s.strip())
    return s if re.match(r"^[A-Za-z]", s) else "v_" + s


def init_dataset(dataset_id: str, source: str) -> dict:
    import pyarrow.csv as pacsv
    import pyarrow.parquet as pq

    sources = [s.strip() for s in source.split(",")] if storage.is_url(source) else [source]
    filesystem, files = storage.resolve(sources)
    if not files:
        sys.exit(f"No files match {source}")
    first = files[0].path
    source = sources[0] if len(sources) == 1 else sources
    small_ints: set[str] = set()
    if first.lower().endswith((".parquet", ".pq")):
        schema = pq.read_schema(first, filesystem=filesystem)
    else:
        with filesystem.open_input_stream(first) as f:
            reader = pacsv.open_csv(f, read_options=pacsv.ReadOptions(block_size=4 << 20))
            schema = reader.schema
            sample = reader.read_next_batch()
        # CSV integers are inferred as 64-bit; use "int" when the sampled values fit in 32 bits
        import pyarrow.compute as pc

        for i, fld in enumerate(schema):
            if pa.types.is_integer(fld.type):
                mm = pc.min_max(sample.column(i)).as_py()
                if mm["min"] is None or (-2**31 < mm["min"] and mm["max"] < 2**31 - 1):
                    small_ints.add(fld.name)
    variables, used = [], set()
    for fld in schema:
        t = fld.type
        guess = _GUESS.get(fld.name.strip().lower())
        name = guess if guess and guess not in used else _safe_name(fld.name)
        used.add(name)
        var: dict = {"source": fld.name, "name": name}
        if pa.types.is_timestamp(t) or pa.types.is_date(t) or name == "time":
            var["time_format"] = "iso8601"
        elif pa.types.is_integer(t):
            var["type"] = "int" if (t.bit_width <= 32 or fld.name in small_ints) else "long"
        elif pa.types.is_floating(t):
            var["type"] = "float" if t.bit_width <= 32 else "double"
        else:
            var["type"] = "String"
        var["attributes"] = {"long_name": fld.name.replace("_", " ").strip().title(),
                             "ioos_category": "Time" if "time_format" in var else (
                                 "Location" if name in ("latitude", "longitude", "depth", "altitude")
                                 else "Unknown")}
        variables.append(var)
    return {
        "datasetID": dataset_id,
        "source": {"uri": source},
        "global_attributes": {
            "title": dataset_id, "summary": f"Data from {dataset_id}.", "institution": "???",
            "infoUrl": "", "cdm_data_type": "Point" if {"latitude", "longitude", "time"} <= used
            else "Other", "license": "", "subsetVariables": "",
        },
        "variables": variables,
    }


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="tabledap_aws.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init-dataset")
    a.add_argument("--id", required=True)
    a.add_argument("--source", required=True,
                   help="s3:// path (wildcards allowed), a URL (comma-separate several), or a local path")
    a.add_argument("--out", help="catalog folder to write {id}.json into (default: print)")
    d = sub.add_parser("split", help="split a combined catalog.json into one file per dataset")
    d.add_argument("catalog")
    d.add_argument("out")
    b = sub.add_parser("stats")
    b.add_argument("catalog")
    b.add_argument("--write", action="store_true", help="save the statistics into the catalog")
    b.add_argument("--only", help="with a catalog folder: just this datasetID's file")
    c = sub.add_parser("check")
    c.add_argument("catalog")
    h = sub.add_parser("hash-password", help='make a "password_hash" value for a dataset login')
    h.add_argument("--password", help="the password (omit to be prompted)")
    args = p.parse_args(argv)

    if args.cmd == "hash-password":
        import getpass

        from .auth import hash_password

        pw = args.password if args.password is not None else getpass.getpass("Password: ")
        print(hash_password(pw))
        return
    if args.cmd == "init-dataset":
        text = json.dumps(init_dataset(args.id, args.source), indent=2)
        if args.out:
            target = args.out.rstrip("/") + f"/{args.id}.json"
            storage.write_bytes(target, (text + "\n").encode("utf-8"))
            print(f"wrote {target}", file=sys.stderr)
        else:
            print(text)
    elif args.cmd == "split":
        doc = storage.read_json(args.catalog)
        out = args.out.rstrip("/")
        if doc.get("server"):
            storage.write_bytes(f"{out}/server.json", (json.dumps(doc["server"], indent=2) + "\n").encode())
        for d in doc["datasets"]:
            storage.write_bytes(f"{out}/{d['datasetID']}.json", (json.dumps(d, indent=2) + "\n").encode())
            print(f"wrote {out}/{d['datasetID']}.json", file=sys.stderr)
    elif args.cmd == "stats":
        from .catalog import SERVER_FILE, _parse_dataset

        def compute(d: dict, default_id: str | None) -> dict:
            ds = _parse_dataset({**d, "stats": {}}, default_id)
            d["stats"] = ds.ensure_stats()
            print(ds.dataset_id, json.dumps(d["stats"]), file=sys.stderr)
            return d

        if storage.is_directory(args.catalog):  # one file per dataset: update each in place
            for uri, _, _ in storage.list_dir(args.catalog, ".json"):
                name = uri.rsplit("/", 1)[-1]
                if name == SERVER_FILE or (args.only and name != args.only + ".json"):
                    continue
                d = compute(storage.read_json(uri), name[:-5])
                if args.write:
                    storage.write_bytes(uri, (json.dumps(d, indent=2) + "\n").encode("utf-8"))
                else:
                    print(json.dumps(d, indent=2))
        else:
            doc = storage.read_json(args.catalog)
            doc["datasets"] = [compute(d, None) for d in doc["datasets"]]
            text = json.dumps(doc, indent=1)
            if args.write:
                storage.write_bytes(args.catalog, text.encode("utf-8"))
            else:
                print(text)
    else:
        from .engine import run_query
        from .query import Function, Query

        cat = Catalog.load(args.catalog)
        bad = len(cat.errors)
        for key, problem in cat.errors.items():
            print(f"FAIL  {key}: {problem}")
        for did, ds in cat.datasets.items():
            try:
                t = run_query(ds, Query(ds.var_names, [], [Function("orderByLimit", ["1"])], {}))
                print(f"ok    {did}: {len(ds.variables)} variables, first row read ({t.nrows})")
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"FAIL  {did}: {e}")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
