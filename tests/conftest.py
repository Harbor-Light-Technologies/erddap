import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)


@pytest.fixture(scope="session")
def catalog(tmp_path_factory):
    from make_fixtures import build
    from tabledap_aws.catalog import Catalog

    root = tmp_path_factory.mktemp("data")
    return Catalog.load(build(str(root)))


@pytest.fixture(scope="session")
def erddap_expected():
    with open(os.path.join(HERE, "expected", "nccsv_scalar.json"), encoding="utf-8") as f:
        return json.load(f)
