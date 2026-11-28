"""Dataset metadata documents: .fgdc, .iso19115 (ISO 19115-2/19139) and .croissant.

The documents are produced by ERDDAP's own logic, translated from Java (see
_erddap_metadata.py and scripts/java_to_python.py), so their structure and wording are
ERDDAP's.  They describe the whole dataset; the query part of the request is ignored.
"""
from __future__ import annotations

import io
import time
import types

from . import _erddap_metadata as generated
from .base import Output, WriteContext
from .metadata_shims import ISO_VERSION, EDDTableShim, set_context

_CREATED: dict[int, float] = {}  # dataset object -> when this server first loaded it


def _shim(ctx: WriteContext, server: dict) -> EDDTableShim:
    ds = ctx.dataset
    created = _CREATED.setdefault(id(ds), time.time() * 1000)
    set_context(ctx.erddap_url, server)
    shim = EDDTableShim(ds, created)
    # the translated Erddap.java statics call each other through `self`
    shim.getJsonldInfo = types.MethodType(generated.getJsonldInfo, shim)
    return shim


def write_fgdc(ctx: WriteContext, server: dict) -> Output:
    buf = io.StringIO()
    generated.writeFGDC(_shim(ctx, server), 0, buf)
    return Output(buf.getvalue().encode("utf-8"), "application/xml;charset=UTF-8", ".xml")


def write_iso19115(ctx: WriteContext, server: dict) -> Output:
    buf = io.StringIO()
    generated.writeISO19115_2(_shim(ctx, server), 0, buf, ISO_VERSION.ISO19115_2)
    return Output(buf.getvalue().encode("utf-8"), "application/xml;charset=UTF-8", ".xml")


def write_croissant(ctx: WriteContext, server: dict) -> Output:
    buf = io.StringIO()
    shim = _shim(ctx, server)
    generated.theSchemaDotOrgDatasetJson(shim, None, None, 0, buf, shim)
    # ERDDAP writes this response as ISO-8859-1
    return Output(buf.getvalue().encode("iso-8859-1", "replace"), "application/ld+json", ".jsonld")
