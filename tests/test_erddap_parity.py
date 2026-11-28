"""Compare our output with the output ERDDAP's own test-suite expects.

The expected strings come from ERDDAP's EDDTableFromNccsvFilesTests.java (see
scripts/extract_erddap_expected.py); the dataset is rebuilt by make_fixtures.nccsv_scalar.
"""
import json
import os
import re
from urllib.parse import quote

import pytest

from tabledap_aws.engine import run_query
from tabledap_aws.query import parse_query
from tabledap_aws.writers import METADATA_ONLY, WriteContext, write

BASE = "http://127.0.0.1:8080/cwexperimental"
with open(os.path.join(os.path.dirname(__file__), "expected", "nccsv_scalar.json"),
          encoding="utf-8") as _f:
    CASES = [c for c in json.load(_f) if c["segments"]]
# ERDDAP dumps the .nc files with ncdump for its tests; we compare the header part.
HEADER_OF = {".nc": ".ncHeader", ".ncCF": ".ncCFHeader"}
SKIP = {".ncCFMA": "multidimensional-array CF files are not implemented",
        ".mat": "ERDDAP's test for .mat is commented out (binary format)",
        ".png": "images are not compared"}


def annotated(s: str) -> str:
    """ERDDAP's String2.annotatedString: show control/non-ASCII chars as [code]."""
    out = []
    for ch in s:
        o = ord(ch)
        if o < 32 or o > 126:
            out.append(f"[{o}]")
            if ch == "\n":
                out.append("\n")
        else:
            out.append(ch)
    return "".join(out) + "[end]"


@pytest.mark.parametrize("case", CASES, ids=[f"{c['method']}{c['ext']}:{c['query'][:24]}" for c in CASES])
def test_matches_erddap(case, catalog):
    ft = case["ext"]
    if ft in SKIP:
        pytest.skip(SKIP[ft])
    ds = catalog.get("testNccsvScalar11")
    use = HEADER_OF.get(ft, ft)
    ctx = WriteContext("testNccsvScalar11", use, f"{BASE}/tabledap/testNccsvScalar11{ft}",
                       case["query"], BASE, "EDDTableFromNccsvFiles_char", dataset=ds)
    query = parse_query(ds, quote(case["query"], safe="=&,()<>!~.:-_/*"))
    ctx.jsonp = query.jsonp
    table = None if use in METADATA_ONLY and use != ".dds" else run_query(ds, query)
    out = write(table, ctx)
    got = out.body.decode("utf-8" if "UTF-8" in out.content_type else "iso-8859-1")
    got = re.sub(r"<CreateTime>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", "<CreateTime>9999-99-99T99:99:99", got)
    for seg in case["segments"]:
        expected = seg["text"]
        # ERDDAP's test server uses a separate https base URL for this one link
        expected = expected.replace("https://127.0.0.1:8443/", "http://127.0.0.1:8080/")
        if ft == ".geoJson":  # the Java source has one unescaped euro sign (a typo there)
            expected = expected.replace("€", "\\u20ac")
        is_annotated = expected.rstrip().endswith("[end]") or "[10]" in expected[:200]
        actual = annotated(got) if is_annotated else got
        if use != ft:  # keep only the header part of ERDDAP's ncdump output
            cut = expected.find("[10]\n[10]\n  data:")
            if cut >= 0:
                expected = expected[: cut + 5]
        assert expected in actual
