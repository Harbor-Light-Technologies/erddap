"""HTTP routing: maps an ERDDAP-style request to a response.

The router mirrors Erddap.doGet in the ERDDAP source: the first path segment after the
prefix selects the protocol (tabledap, info, search, ...).
"""
from __future__ import annotations

import gzip
import hashlib
import os
import posixpath
import threading
import traceback
from dataclasses import dataclass, field
from urllib.parse import parse_qs, quote, unquote, urlsplit

from . import ERDDAP_VERSION, ERDDAP_VERSION_FULL, discovery, html, storage
from .catalog import Catalog, CatalogStore, Dataset
from .engine import distinct_values, run_query
from .errors import ErddapError, NoDataError, NotFoundError, QueryError
from .model import ResultTable
from .query import Query, parse_query
from .writers import FILE_TYPES, METADATA_ONLY, Output, WriteContext, write
from .writers.text import html_table

LANGUAGE_CODES = {
    "bn", "zh-CN", "zh-TW", "cs", "da", "nl", "fi", "fr", "de", "el", "gu", "hi", "hu", "id", "ga",
    "it", "ja", "ko", "mr", "no", "pl", "pt", "pa", "ro", "ru", "es", "sw", "sv", "tl", "th", "tr",
    "uk", "ur", "vi", "en",
}
NOT_OFFERED = {"griddap", "wms", "wcs", "sos", "rest", "rss", "subscriptions",
               "convert", "opensearch1.1"}
_SAVE_AS_EXT = {".cdf", ".csv", ".itx", ".js", ".jsonl", ".kml", ".mat", ".nc", ".pdf", ".tif",
                ".tsv", ".xml", ".parquet"}
_COMPRESSIBLE = ("text/", "application/json", "application/javascript", "application/xhtml",
                 "application/x-jsonlines", "application/vnd.google-earth", "application/x-netcdf",
                 "application/octet-stream", "application/x-download", "application/xml")


@dataclass
class Request:
    method: str
    path: str  # percent-decoded path, e.g. /erddap/tabledap/buoys.csv
    query: str  # raw, still percent-encoded
    headers: dict = field(default_factory=dict)  # lower-case names
    base_url: str = ""  # scheme://host


@dataclass
class Response:
    status: int
    headers: dict
    body: bytes = b""


@dataclass
class Settings:
    catalog_uri: str
    path_prefix: str = "/erddap"
    base_url: str | None = None  # overrides the request's host (e.g. behind CloudFront)
    results_uri: str | None = None  # s3://bucket/prefix for responses too large to return inline
    max_inline_bytes: int = 4_000_000
    catalog_ttl: float = 60.0
    cors_origin: str = "*"

    @classmethod
    def from_env(cls) -> "Settings":
        g = os.environ.get
        return cls(
            catalog_uri=os.environ["CATALOG_URI"],
            path_prefix="/" + g("PATH_PREFIX", "/erddap").strip("/") if g("PATH_PREFIX", "/erddap").strip("/") else "",
            base_url=g("BASE_URL") or None,
            results_uri=g("RESULTS_URI") or None,
            max_inline_bytes=int(g("MAX_INLINE_BYTES", "4000000")),
            catalog_ttl=float(g("CATALOG_TTL_SECONDS", "60")),
            cors_origin=g("CORS_ALLOW_ORIGIN", "*"),
        )


class App:
    def __init__(self, settings: Settings, catalog: Catalog | None = None):
        self.settings = settings
        self._fixed_catalog = catalog
        self._request = threading.local()
        self._store = None if catalog is not None else CatalogStore(settings.catalog_uri,
                                                                    settings.catalog_ttl)

    # ------------------------------------------------------------ catalog
    @property
    def catalog(self) -> Catalog:
        """The current catalog; changed dataset definitions are picked up every catalog_ttl."""
        view = getattr(self._request, "catalog", None)
        if view is not None:
            return view  # already narrowed to what this request's login may see
        return self._fixed_catalog if self._store is None else self._store.get()

    # ------------------------------------------------------------ entry point
    def handle(self, req: Request) -> Response:
        try:
            if req.method == "OPTIONS":
                resp = Response(204, {})
            elif req.method not in ("GET", "HEAD"):
                resp = self._error(ErddapError(405, f"Method {req.method} is not allowed."))
            else:
                from .auth import basic_credentials

                self._request.catalog = None
                credentials = basic_credentials(req.headers)
                self._request.catalog = self.catalog.for_credentials(credentials)
                resp = self._route(req)
                if credentials is not None:  # may hold private data: shared caches must not keep it
                    resp.headers.setdefault("Cache-Control", "private, no-store")
        except ErddapError as e:
            resp = self._error(e)
        except Exception as e:  # noqa: BLE001 - last line of defence: always answer ERDDAP-style
            traceback.print_exc()
            resp = self._error(ErddapError(500, f"{type(e).__name__}: {e}"))
        finally:
            self._request.catalog = None
        resp.headers.setdefault("Access-Control-Allow-Origin", self.settings.cors_origin)
        resp.headers.setdefault("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        resp.headers.setdefault("Access-Control-Allow-Headers",
                               "Authorization, Accept, Accept-Encoding, Content-Type, Range")
        if req.method == "HEAD":
            resp.headers["Content-Length"] = str(len(resp.body))
            resp.body = b""
        return resp

    def _error(self, e: ErddapError) -> Response:
        headers = {"Content-Type": "text/plain;charset=UTF-8", "Content-Description": "dods-error"}
        if e.status == 401:  # makes browsers show their username/password prompt
            headers["WWW-Authenticate"] = 'Basic realm="ERDDAP", charset="UTF-8"'
            headers["Cache-Control"] = "no-store"
        return Response(e.status, headers, e.body().encode("utf-8"))

    def erddap_url(self, req: Request) -> str:
        return (self.settings.base_url or req.base_url).rstrip("/") + self.settings.path_prefix

    # ------------------------------------------------------------ routing
    def _route(self, req: Request) -> Response:
        prefix = self.settings.path_prefix
        path = req.path
        url = self.erddap_url(req)
        if prefix and not (path == prefix or path.startswith(prefix + "/")):
            if path in ("", "/"):
                return _redirect(url + "/index.html")
            raise NotFoundError("The first subdirectory or file in the request URL doesn't exist.")
        rest = path[len(prefix):].lstrip("/")
        first, _, after = rest.partition("/")
        if first in LANGUAGE_CODES:  # /erddap/de/tabledap/... : language prefix (text is English)
            if not after:
                return _redirect(url + "/index.html")
            rest = after
            first, _, after = rest.partition("/")
        params = {k: v[-1] for k, v in parse_qs(req.query, keep_blank_values=True).items()}

        if rest in ("", "index.htm"):
            return _redirect(url + "/index.html")
        if first.startswith("index."):
            return self._index(req, url, first, params)
        if first == "tabledap":
            return self._tabledap(req, url, after)
        if first == "info":
            return self._info(req, url, after, params)
        if first == "search":
            return self._search(req, url, after, params)
        if first == "categorize":
            return self._categorize(req, url, after, params)
        if first == "files":
            return self._files(req, url, after)
        if first == "metadata":
            return self._metadata(req, url, after)
        if rest == "version":
            return self._version(req, params)
        if rest == "version_string":
            return _text(f"ERDDAP_version_string={ERDDAP_VERSION_FULL}\n")
        if rest == "sitemap.xml":
            return self._sitemap(url)
        if rest == "images/erddap2.css":
            return Response(200, {"Content-Type": "text/css;charset=UTF-8",
                                  "Cache-Control": "max-age=86400"}, html.CSS.encode())
        if first in NOT_OFFERED:
            if first == "griddap" and after.startswith("index."):
                raise NoDataError("(There are no griddap datasets on this server.)")
            raise NotFoundError(f"The {first} service isn't offered by this server.")
        raise NotFoundError("The first subdirectory or file in the request URL doesn't exist.")

    # ------------------------------------------------------------ small endpoints
    def _version(self, req: Request, params: dict) -> Response:
        accept = req.headers.get("accept", "")
        if accept.lower() == "application/json" or params.get("format", "").lower() == "json":
            body = ('{\n  "version": "%s",\n  "version_full": "%s",\n  "deployment_info": "%s"\n}'
                    % (ERDDAP_VERSION, ERDDAP_VERSION_FULL, "tabledap-aws"))
            return Response(200, {"Content-Type": "application/json;charset=UTF-8"}, body.encode())
        return _text(f"ERDDAP_version={ERDDAP_VERSION}\n")

    def _sitemap(self, url: str) -> Response:
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        pages = [f"{url}/index.html", f"{url}/info/index.html", f"{url}/tabledap/index.html"]
        for d in self.catalog.datasets:
            pages += [f"{url}/info/{d}/index.html", f"{url}/tabledap/{d}.html"]
        out += [f"<url><loc>{p}</loc></url>" for p in pages]
        out.append("</urlset>")
        return Response(200, {"Content-Type": "application/xml;charset=UTF-8"},
                        ("\n".join(out) + "\n").encode())

    def _index(self, req: Request, url: str, name: str, params: dict) -> Response:
        ext = name[len("index"):]
        if ext == ".html":
            return _html(html.index_page(self.catalog, url))
        self._require_plain(ext)
        rows = [("info", f"{url}/info/index{ext}?page=1&itemsPerPage=1000"),
                ("search", f"{url}/search/index{ext}?page=1&itemsPerPage=1000&searchFor="),
                ("categorize", f"{url}/categorize/index{ext}?page=1&itemsPerPage=1000"),
                ("tabledap", f"{url}/tabledap/index{ext}?page=1&itemsPerPage=1000")]
        table = ResultTable([discovery._strings("Resource", [r[0] for r in rows]),
                             discovery._strings("URL", [r[1] for r in rows])], {})
        return self._plain(req, url, table, ext, "Resources")

    @staticmethod
    def _require_plain(ext: str) -> None:
        if ext not in discovery.PLAIN_FILE_TYPES:
            raise NotFoundError(f"Unsupported file type: {ext or '(none)'}. The plain file types "
                                f"are: .html, {', '.join(discovery.PLAIN_FILE_TYPES)}.")

    def _plain(self, req: Request, url: str, table: ResultTable, ext: str, name: str) -> Response:
        """Send an info/search-style table in one of the plain file types."""
        if table.nrows == 0:
            raise NoDataError()
        params = {k: v[-1] for k, v in parse_qs(req.query, keep_blank_values=True).items()}
        ctx = WriteContext(name, ext, url + "/" + name, req.query, url, name,
                           jsonp=params.get(".jsonp"), plain=True)
        if ctx.jsonp and ext not in (".json", ".geoJson", ".ncoJson"):
            raise QueryError(".jsonp is only allowed for .json, .geoJson and .ncoJson requests.")
        return self._send(req, write(table, ctx), name, ext)

    def _dataset_list(self, req: Request, url: str, ids: list[str], ext: str, params: dict,
                      title: str, crumbs: list, name: str, intro: str = "") -> Response:
        if not ids:
            raise NoDataError()
        ids_sorted = [d.dataset_id for d in sorted((self.catalog.get(i) for i in ids),
                                                   key=lambda d: (d.title.lower(), d.dataset_id))] \
            if name != "search" else ids
        page_ids = discovery.paginate(ids_sorted, params)
        if ext == ".html":
            table = discovery.datasets_table(self.catalog, page_ids, url, ".html")
            if name == "search":  # keep relevance order
                order = {d: i for i, d in enumerate(page_ids)}
                import numpy as np

                idx = np.argsort([order[d] for d in table.col("Dataset ID").values.tolist()])
                table = table.take(idx)
            body = (intro + f"<p>{len(ids)} matching dataset(s).\n"
                    + html.linked_dataset_table(table, url))
            return _html(html.page(title, body, url, crumbs))
        self._require_plain(ext)
        table = discovery.datasets_table(self.catalog, page_ids, url, ext)
        if name == "search":
            order = {d: i for i, d in enumerate(page_ids)}
            import numpy as np

            idx = np.argsort([order[d] for d in table.col("Dataset ID").values.tolist()])
            table = table.take(idx)
        return self._plain(req, url, table, ext, name)

    # ------------------------------------------------------------ info
    def _info(self, req: Request, url: str, after: str, params: dict) -> Response:
        if after in ("", "index.htm"):
            return _redirect(f"{url}/info/index.html?page=1&itemsPerPage=1000")
        parts = after.split("/")
        if len(parts) == 1 and not parts[0].startswith("index.") and parts[0].count(".") == 1:
            did, ext = parts[0].split(".")  # /info/{id}.{ext} is shorthand for /info/{id}/index.{ext}
            parts = [did, "index." + ext]
        if not parts[-1].startswith("index."):
            raise NotFoundError("An /info/ request must end with index.{fileType}.")
        ext = parts[-1][len("index"):]
        if len(parts) == 1:
            return self._dataset_list(
                req, url, list(self.catalog.datasets), ext, params, "ERDDAP - List of All Datasets",
                [("info", "")], "info")
        if len(parts) != 2:
            raise NotFoundError("An /info/ request has too many subdirectories.")
        ds = self.catalog.get(parts[0])
        table = discovery.info_table(ds)
        if ext == ".html":
            return _html(html.info_page(ds, table, url))
        self._require_plain(ext)
        return self._plain(req, url, table, ext, f"info_{ds.dataset_id}")

    # ------------------------------------------------------------ search
    def _search(self, req: Request, url: str, after: str, params: dict) -> Response:
        if after == "":
            return _redirect(f"{url}/search/index.html?page=1&itemsPerPage=1000")
        if after.startswith("index."):
            ext = after[len("index"):]
            ids = discovery.search(self.catalog, params.get("searchFor", ""))
            form = (f'<form action="{url}/search/index.html" method="get">'
                    '<input type="hidden" name="page" value="1">'
                    '<input type="hidden" name="itemsPerPage" value="1000">'
                    f'<input type="text" name="searchFor" size="40" value="'
                    f'{html.e(params.get("searchFor", ""))}"> <input type="submit" value="Search">'
                    "</form>")
            if not ids and ext == ".html":
                return _html(html.page("ERDDAP - Search", form + "<p>Your query produced no "
                                       "matching results.", url, [("search", "")]))
            return self._dataset_list(req, url, ids, ext, params, "ERDDAP - Search",
                                      [("search", "")], "search", form)
        if after.startswith("advanced."):
            ext = after[len("advanced"):]
            ids = discovery.advanced_search(self.catalog, params)
            if not ids and ext == ".html":
                return _html(html.page("ERDDAP - Advanced Search", "<p>Your query produced no "
                                       "matching results.", url, [("advanced search", "")]))
            return self._dataset_list(req, url, ids, ext, params, "ERDDAP - Advanced Search",
                                      [("advanced search", "")], "search")
        raise NotFoundError("Unknown /search/ request. Use search/index.{fileType} or "
                            "search/advanced.{fileType}.")

    # ------------------------------------------------------------ categorize
    def _categorize(self, req: Request, url: str, after: str, params: dict) -> Response:
        parts = [p for p in after.split("/") if p != ""]
        if not parts or not parts[-1].startswith("index."):
            return _redirect(f"{url}/categorize/{'/'.join(parts + ['index.html'])}")
        ext = parts[-1][len("index"):]
        levels = parts[:-1]
        if ext != ".html":
            self._require_plain(ext)
        if len(levels) == 0:
            attrs = list(discovery.CATEGORY_ATTRIBUTES)
            table = ResultTable([
                discovery._strings("Categorize", attrs),
                discovery._strings("URL", [f"{url}/categorize/{a}/index{ext}?page=1&itemsPerPage=1000"
                                           for a in attrs])], {})
            title = "ERDDAP - Categorize"
        elif len(levels) == 1:
            table = discovery.category_table(self.catalog, levels[0], url, ext)
            title = f"ERDDAP - Categorize - {levels[0]}"
        elif len(levels) == 2:
            ids = discovery.category_datasets(self.catalog, levels[0], levels[1])
            return self._dataset_list(req, url, ids, ext, params, "ERDDAP - Categorize",
                                      [("categorize", f"{url}/categorize/index.html"),
                                       (levels[0], f"{url}/categorize/{levels[0]}/index.html"),
                                       (levels[1], "")], "categorize")
        else:
            raise NotFoundError("A /categorize/ request has too many subdirectories.")
        if ext == ".html":
            names = table.columns[0].values.tolist()
            links = table.columns[1].values.tolist()
            body = "<ul>" + "".join(f'<li><a href="{html.e(h)}">{html.e(n)}</a>'
                                    for n, h in zip(names, links)) + "</ul>"
            return _html(html.page(title, body, url, [("categorize", "")]))
        return self._plain(req, url, table, ext, "categorize")

    # ------------------------------------------------------------ metadata
    def _metadata(self, req: Request, url: str, after: str) -> Response:
        """/metadata/{fgdc|iso19115}/xml/{datasetID}_{fgdc|iso19115}.xml  (and folder listings)."""
        parts = [p for p in after.split("/") if p]
        kinds = {"fgdc": (".fgdc", "_fgdc.xml"), "iso19115": (".iso19115", "_iso19115.xml")}
        if not parts:
            body = "<ul>" + "".join(f'<li><a href="{url}/metadata/{k}/xml/">{k}/</a>' for k in kinds) + "</ul>"
            return _html(html.page("ERDDAP - Metadata", body, url, [("metadata", "")]))
        if parts[0] not in kinds or (len(parts) > 1 and parts[1] != "xml") or len(parts) > 3:
            raise NotFoundError("Unknown /metadata/ request. Use metadata/fgdc/xml/ or "
                                "metadata/iso19115/xml/.")
        ft, suffix = kinds[parts[0]]
        if len(parts) < 3:
            if len(parts) == 1:
                return _redirect(f"{url}/metadata/{parts[0]}/xml/")
            ids = sorted(i for i, d in self.catalog.datasets.items() if discovery.has_lon_lat(d))
            body = "<ul>" + "".join(f'<li><a href="{i}{suffix}">{i}{suffix}</a>' for i in ids) + "</ul>"
            return _html(html.page(f"ERDDAP - Metadata - {parts[0]}", body, url,
                                   [("metadata", f"{url}/metadata/"), (parts[0], "")]))
        if not parts[2].endswith(suffix):
            raise NotFoundError(f"File not found: metadata/{after}")
        ds = self.catalog.get(parts[2][: -len(suffix)])
        name = ds.dataset_id + suffix[:-4]
        ctx = WriteContext(ds.dataset_id, ft, f"{url}/tabledap/{ds.dataset_id}{ft}", "", url, name,
                           dataset=ds, server=self.catalog.server)
        out = write(None, ctx)
        return Response(200, {"Content-Type": out.content_type}, out.body)

    # ------------------------------------------------------------ files
    def _files(self, req: Request, url: str, after: str) -> Response:
        if "/../" in "/" + after or "\\" in after or "//" in after:
            raise QueryError("/../ and // are not allowed!")
        if "/" not in after and after.endswith(".manifest"):
            return self._manifest(req, url, after[: -len(".manifest")])
        did, _, sub = after.partition("/")
        if not did:
            return _html(html.page("ERDDAP - Files", "<ul>" + "".join(
                f'<li><a href="{url}/files/{d}/">{d}/</a>' for d in sorted(self.catalog.datasets))
                + "</ul>", url, [("files", "")]))
        ds = self.catalog.get(did)
        filesystem, rel = self._file_names(ds)
        if "/" not in after:
            return _redirect(f"{url}/files/{did}/")
        if sub in rel:
            return self._send_file(filesystem, rel[sub], sub)
        if sub.startswith("index.") and sub != "index.html":
            ext = sub[len("index"):]
            self._require_plain(ext)
            from .model import make_column

            names = sorted(rel)
            table = ResultTable([
                discovery._strings("Name", names),
                make_column("Last modified", "long", [rel[n].mtime_ns // 1_000_000 for n in names]),
                make_column("Size", "long", [rel[n].size for n in names]),
                discovery._strings("Description", [""] * len(names))], {})
            return self._plain(req, url, table, ext, f"files_{did}")
        if sub not in ("", "index.html"):
            raise NotFoundError(f"File not found: files/{after}")
        from .timeutil import epoch_to_iso

        rows = "".join(
            f'<tr><td><a href="{html.e(quote(n))}">{html.e(n)}</a>'
            f"<td>{epoch_to_iso(f.mtime_ns / 1e9)}<td class=\"R\">{f.size}</tr>" for n, f in sorted(rel.items()))
        body = (f"<p>Source files of dataset <kbd>{html.e(did)}</kbd>.\n"
                '<table class="erd commonBGColor"><tr><th>Name<th>Last modified<th>Size (bytes)</tr>'
                f"{rows}</table>")
        return _html(html.page(f"ERDDAP - Files - {did}", body, url,
                               [("files", f"{url}/files/"), (did, "")]))

    def _file_names(self, ds: Dataset) -> tuple[object, dict]:
        """-> (filesystem, {name shown under /files/{id}/: SourceFile})."""
        filesystem, files = storage.resolve(ds.source_uri)
        if not files:
            raise NotFoundError(f"datasetID={ds.dataset_id} has no source files.")
        if any(storage.is_url(f.origin) for f in files):
            # files fetched from URLs are listed under the name at the end of their URL
            rel: dict = {}
            for f in files:
                name = posixpath.basename(urlsplit(f.origin).path) if storage.is_url(f.origin) \
                    else posixpath.basename(f.path)
                name = name or "file"
                while name in rel:
                    name = "_" + name
                rel[name] = f
            return filesystem, rel
        root = posixpath.commonpath([posixpath.dirname(f.path) for f in files])
        return filesystem, {posixpath.relpath(f.path, root): f for f in files}

    def _manifest(self, req: Request, url: str, did: str) -> Response:
        """/files/{datasetID}.manifest: the list of data files that .croissant points to."""
        from .model import make_column

        ds = self.catalog.get(did)
        _, rel = self._file_names(ds)
        names = sorted(rel)
        table = ResultTable([
            discovery._strings("directory", names),
            discovery._strings("name", [f"{url}/files/{did}/{quote(n)}" for n in names]),
            make_column("lastModified", "long", [rel[n].mtime_ns // 1_000_000 for n in names]),
            make_column("size", "long", [rel[n].size for n in names])], {})
        return self._plain(req, url, table, ".csv", f"{did}_manifest")

    def _send_file(self, filesystem, f: storage.SourceFile, name: str) -> Response:
        name = posixpath.basename(name)
        ctype = "text/csv" if name.lower().endswith(".csv") else "application/octet-stream"
        disp = f'attachment;filename="{name}"'
        if storage.is_url(f.origin):
            return _redirect(f.origin)  # the file's own URL; no need to proxy it
        if storage.is_s3(f.origin):
            bucket, _, key = f.path.partition("/")
            return _redirect(_presign(bucket, key, ctype, disp))
        if f.size > self.settings.max_inline_bytes:
            raise ErddapError(413, "The file is too large to return directly.")
        with filesystem.open_input_stream(f.path) as stream:
            data = stream.read()
        return Response(200, {"Content-Type": ctype, "Content-Disposition": disp}, data)

    # ------------------------------------------------------------ tabledap
    def _tabledap(self, req: Request, url: str, after: str) -> Response:
        params = {k: v[-1] for k, v in parse_qs(req.query, keep_blank_values=True).items()}
        if after in ("", "index.htm"):
            return _redirect(f"{url}/tabledap/index.html?page=1&itemsPerPage=1000")
        if after == "documentation.html" or after in ("help", "help.html") or after.endswith(".help"):
            return _html(html.documentation_page(url))
        if after == "version" or after.startswith("version.") or after.endswith(".ver"):
            return _text(f"Core Version: DAP/2.0\nServer Version: dods/3.7\n"
                         f"ERDDAP_version: {ERDDAP_VERSION}\n")
        if "/" in after:
            raise NotFoundError("A tabledap request can't have subdirectories after the datasetID.")
        dot = after.rfind(".")
        if dot < 0:
            return _redirect(f"{url}/tabledap/{after}.html" + (f"?{req.query}" if req.query else ""))
        did, ft = after[:dot], after[dot:]
        if did == "index":
            return self._dataset_list(
                req, url, list(self.catalog.datasets), ft, params,
                "ERDDAP - List of tabledap Datasets", [("tabledap", "")], "tabledap")
        ds = discovery.all_datasets(self.catalog, url) if did == "allDatasets" \
            else self.catalog.get(did)
        if ft not in FILE_TYPES:
            raise NotFoundError(f"Unsupported fileType={ft}. See {url}/tabledap/documentation.html "
                                "for the list of file types.")
        kind = FILE_TYPES[ft][1]
        if kind == "page":
            return self._tabledap_page(req, url, ds, ft, params)
        query = parse_query(ds, req.query)
        if query.jsonp and ft not in (".json", ".geoJson", ".ncoJson") and not ft.startswith(".jsonl"):
            raise QueryError(".jsonp is only allowed for .json, .jsonl*, .geoJson and .ncoJson "
                             "requests.")
        from .query import percent_decode

        decoded = percent_decode(req.query or "")
        name = f"{ds.dataset_id}_{hashlib.md5((decoded + ft).encode('utf-8')).hexdigest()[:12]}"
        ctx = WriteContext(ds.dataset_id, ft, f"{url}/tabledap/{ds.dataset_id}{ft}", req.query or "",
                           url, name, jsonp=query.jsonp, display=query.display, dataset=ds,
                           server=self.catalog.server)
        if ft in METADATA_ONLY and ft != ".dds":
            if ft == ".fgdc":
                name = ctx.file_name = ds.dataset_id + "_fgdc"
            elif ft.startswith(".iso19115"):
                name = ctx.file_name = ds.dataset_id + "_iso19115"
            return self._send(req, write(None, ctx), name, ft)
        if ft == ".dds":
            table = _empty_table(ds, query)
        else:
            table = run_query(ds, query)
        return self._send(req, write(table, ctx), name, ft)

    def _tabledap_page(self, req: Request, url: str, ds: Dataset, ft: str, params: dict) -> Response:
        if ft == ".html":
            return _html(html.data_access_form(ds, url))
        if ft == ".graph":
            q = unquote(req.query or "")
            return _html(html.graph_form(ds, url, q if q.startswith("&") else ""))
        if ft == ".help":
            return _html(html.documentation_page(url))
        # .subset
        names = ds.subset_variables
        if not names:
            return _html(html.subset_form(ds, url, None, {}, "", None))
        distinct = distinct_values(ds, names)
        selected = {n: params[n].strip('"') for n in names if params.get(n)}
        view = distinct
        if selected:
            import numpy as np
            from .writers.base import sv_cells, time_strings

            keep = np.ones(distinct.nrows, dtype=bool)
            for n, val in selected.items():
                c = distinct.col(n)
                vals = time_strings(c) if c.is_time else (
                    c.values.tolist() if c.is_string else sv_cells(c, False))
                keep &= np.array([v == val for v in vals], dtype=bool)
            view = distinct.take(np.flatnonzero(keep))
        preview = html_table(view.take(__import__("numpy").arange(min(view.nrows, 1000))), False) \
            if view.nrows else "<p>No matching combinations."
        return _html(html.subset_form(ds, url, distinct, selected, preview, view.nrows))

    # ------------------------------------------------------------ sending
    def _send(self, req: Request, out: Output, name: str, ft: str) -> Response:
        headers = {"Content-Type": out.content_type, **out.headers}
        if out.extension in _SAVE_AS_EXT or ft == ".json":
            headers["Content-Disposition"] = f"attachment;filename={name}{out.extension}"
        headers["Content-Encoding"] = "identity"
        body = out.body
        accepts_gzip = "gzip" in req.headers.get("accept-encoding", "").lower()
        if accepts_gzip and len(body) > 1024 and out.content_type.startswith(_COMPRESSIBLE):
            body = gzip.compress(body, compresslevel=5)
            headers["Content-Encoding"] = "gzip"
            headers["Vary"] = "Accept-Encoding"
        if len(body) > self.settings.max_inline_bytes:
            if not self.settings.results_uri:
                raise ErddapError(413, "The response is too large to return directly and no "
                                       "results bucket is configured. Request less data.")
            return _redirect(self._offload(out, name, headers))
        if headers["Content-Encoding"] == "identity":
            del headers["Content-Encoding"]
        return Response(200, headers, body)

    def _offload(self, out: Output, name: str, headers: dict) -> str:
        """Store a large response in S3 and return a time-limited URL for it."""
        uri = f"{self.settings.results_uri.rstrip('/')}/{name}{out.extension}"
        storage.write_bytes(uri, out.body)
        if not uri.startswith("s3://"):
            return uri  # local development: a file path
        bucket, _, key = uri[5:].partition("/")
        return _presign(bucket, key, out.content_type,
                        headers.get("Content-Disposition", "inline"))


def _empty_table(ds: Dataset, query: Query) -> ResultTable:
    from .model import make_column

    return ResultTable([make_column(n, ds.var(n).dtype, []) for n in query.result_vars], {})


def _presign(bucket: str, key: str, content_type: str, disposition: str) -> str:
    import boto3

    s3 = boto3.client("s3")
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key, "ResponseContentType": content_type,
                "ResponseContentDisposition": disposition},
        ExpiresIn=int(os.environ.get("RESULT_URL_TTL_SECONDS", "900")))


def _redirect(location: str) -> Response:
    return Response(302, {"Location": location, "Content-Type": "text/plain;charset=UTF-8"}, b"")


def _html(text: str) -> Response:
    return Response(200, {"Content-Type": "text/html;charset=UTF-8"}, text.encode("utf-8"))


def _text(text: str) -> Response:
    return Response(200, {"Content-Type": "text/plain;charset=UTF-8"}, text.encode("utf-8"))
