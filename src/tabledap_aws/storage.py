"""File access.  The same code path serves local folders (tests, dev), S3 and http(s) URLs.

A dataset's source may be given as

* an S3 path          s3://bucket/prefix/*.csv        (read with the function's IAM role)
* a URL               https://example.org/data/a.csv  (downloaded, then cached on local disk)
* a local path        /data/buoys/*.csv               (development)

or a list of these.  S3 and local paths may contain * ? [] wildcards; URLs cannot, because
a web server can't be listed.
"""
from __future__ import annotations

import email.utils
import fnmatch
import hashlib
import json
import os
import posixpath
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

from pyarrow import fs as pafs

from .errors import ErddapError

_cache: dict[str, pafs.FileSystem] = {}
_url_locks: dict[str, threading.Lock] = {}
_url_locks_guard = threading.Lock()


@dataclass
class SourceFile:
    path: str  # path inside the filesystem returned with it
    size: int
    mtime_ns: int
    origin: str  # what the catalog named: the URL, s3://bucket/key, or the local path


def is_url(uri: str) -> bool:
    return uri.startswith(("http://", "https://"))


def is_s3(uri: str) -> bool:
    return uri.startswith("s3://")


def _s3() -> pafs.FileSystem:
    if "s3" not in _cache:
        _cache["s3"] = pafs.S3FileSystem(region=os.environ.get("AWS_REGION"))
    return _cache["s3"]


def _local() -> pafs.FileSystem:
    if "local" not in _cache:
        _cache["local"] = pafs.LocalFileSystem()
    return _cache["local"]


def split_uri(uri: str) -> tuple[pafs.FileSystem, str]:
    """Return (filesystem, path-within-filesystem).  URLs are fetched into the local cache."""
    if is_s3(uri):
        return _s3(), uri[5:]
    if is_url(uri):
        return _local(), fetch_url(uri)
    if uri.startswith("file://"):
        uri = uri[7:]
    return _local(), os.path.abspath(uri)


# ------------------------------------------------------------------ URLs


def url_cache_dir() -> str:
    d = os.environ.get("URL_CACHE_DIR") or os.path.join(tempfile.gettempdir(), "tabledap-url-cache")
    os.makedirs(d, exist_ok=True)
    return d


def url_extension(url: str) -> str:
    """The file extension of a URL's path (ignores any ?query, e.g. presigned parameters)."""
    return posixpath.splitext(urlsplit(url).path)[1].lower()


def fetch_url(url: str) -> str:
    """Download a URL into the local cache and return the cached file's path.

    The copy is reused for URL_CACHE_TTL_SECONDS (default 300); after that the server is
    asked whether the file changed (ETag / Last-Modified), so an unchanged file is not
    downloaded again.  If the server can't be reached, the cached copy is used.
    """
    ttl = float(os.environ.get("URL_CACHE_TTL_SECONDS", "300"))
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]
    path = os.path.join(url_cache_dir(), key + url_extension(url))
    meta_path = path + ".meta"
    with _url_locks_guard:
        lock = _url_locks.setdefault(key, threading.Lock())
    with lock:
        meta: dict = {}
        if os.path.exists(path) and os.path.exists(meta_path):
            try:
                with open(meta_path) as f:
                    meta = json.load(f)
            except (OSError, ValueError):
                meta = {}
            if time.time() - meta.get("checked_at", 0) < ttl:
                return path
        headers = {"User-Agent": "tabledap-aws", "Accept-Encoding": "identity"}
        if meta.get("etag"):
            headers["If-None-Match"] = meta["etag"]
        if meta.get("last_modified"):
            headers["If-Modified-Since"] = meta["last_modified"]
        timeout = float(os.environ.get("URL_TIMEOUT_SECONDS", "60"))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers),
                                        timeout=timeout) as resp:
                tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.part"
                try:
                    with open(tmp, "wb") as out:
                        while chunk := resp.read(1 << 20):
                            out.write(chunk)
                    os.replace(tmp, path)
                finally:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                meta = {"url": url, "etag": resp.headers.get("ETag"),
                        "last_modified": resp.headers.get("Last-Modified")}
                lm = email.utils.parsedate_to_datetime(meta["last_modified"]) \
                    if meta["last_modified"] else None
                if lm is not None:
                    os.utime(path, (lm.timestamp(), lm.timestamp()))
        except urllib.error.HTTPError as e:
            if e.code != 304:
                if not meta:
                    raise ErddapError(500, f"Unable to download source file {_redact(url)}: "
                                           f"HTTP {e.code}") from None
                print(f"WARNING: {_redact(url)} returned HTTP {e.code}; using the cached copy")
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            if not meta:
                raise ErddapError(500, f"Unable to download source file {_redact(url)}: "
                                       f"{getattr(e, 'reason', e)}") from None
            print(f"WARNING: {_redact(url)} is unreachable ({e}); using the cached copy")
        meta["checked_at"] = time.time()
        with open(meta_path, "w") as f:
            json.dump(meta, f)
        return path


def _redact(url: str) -> str:
    """Drop the query string from messages: it may hold a signature or token."""
    return url.split("?", 1)[0]


# ------------------------------------------------------------------ listing


def _expand_one(uri: str) -> list[SourceFile]:
    if is_url(uri):
        if any(ch in urlsplit(uri).path for ch in "*["):
            raise ErddapError(500, f"Wildcards can't be used in a URL source ({_redact(uri)}): "
                                   "list each file's URL, or use an s3:// path.")
        path = fetch_url(uri)
        st = os.stat(path)
        return [SourceFile(path, st.st_size, st.st_mtime_ns, uri)]
    filesystem, path = split_uri(uri)
    origin = (lambda p: "s3://" + p) if is_s3(uri) else (lambda p: p)
    wild = next((i for i, ch in enumerate(path) if ch in "*?["), -1)
    if wild < 0:
        info = filesystem.get_file_info(path)
        if info.type == pafs.FileType.Directory:
            infos = filesystem.get_file_info(pafs.FileSelector(path, recursive=True))
        else:
            infos = [info]
        return sorted((SourceFile(i.path, i.size, i.mtime_ns or 0, origin(i.path))
                       for i in infos if i.is_file), key=lambda f: f.path)
    base = posixpath.dirname(path[:wild])
    infos = filesystem.get_file_info(pafs.FileSelector(base, recursive=True, allow_not_found=True))
    return sorted((SourceFile(i.path, i.size, i.mtime_ns or 0, origin(i.path))
                   for i in infos if i.is_file and fnmatch.fnmatchcase(i.path, path)),
                  key=lambda f: f.path)


def resolve(source: str | list[str]) -> tuple[pafs.FileSystem, list[SourceFile]]:
    """Expand a source (one uri or a list) into the files to read and their filesystem."""
    uris = [source] if isinstance(source, str) else list(source)
    if not uris:
        return _local(), []
    kinds = {"s3" if is_s3(u) else "local" for u in uris}  # URLs are read from the local cache
    if len(kinds) > 1:
        raise ErddapError(500, "A dataset's sources can't mix s3:// paths with URLs or local "
                               "paths.")
    files: list[SourceFile] = []
    for u in uris:
        files.extend(_expand_one(u))
    return (_s3() if kinds == {"s3"} else _local()), files


def expand(uri: str | list[str]) -> list[tuple[str, int, int]]:
    """[(path, size, mtime_ns)] of the files a source names."""
    return [(f.path, f.size, f.mtime_ns) for f in resolve(uri)[1]]


# ------------------------------------------------------------------ small files


def is_directory(uri: str) -> bool:
    """True if the uri names a folder / S3 prefix rather than one file."""
    if is_url(uri):
        return False
    if uri.endswith("/"):
        return True
    filesystem, path = split_uri(uri)
    return filesystem.get_file_info(path).type == pafs.FileType.Directory


def list_dir(uri: str, suffix: str = "") -> list[tuple[str, int, int]]:
    """[(uri, size, mtime_ns)] of the files directly inside a folder / S3 prefix."""
    filesystem, path = split_uri(uri.rstrip("/"))
    prefix = "s3://" if is_s3(uri) else ""
    infos = filesystem.get_file_info(pafs.FileSelector(path, recursive=False, allow_not_found=True))
    return sorted((prefix + i.path, i.size, i.mtime_ns or 0) for i in infos
                  if i.is_file and i.path.endswith(suffix))


def read_bytes(uri: str) -> bytes:
    filesystem, path = split_uri(uri)
    with filesystem.open_input_stream(path) as f:
        return f.read()


def read_json(uri: str):
    return json.loads(read_bytes(uri).decode("utf-8"))


def write_bytes(uri: str, data: bytes) -> None:
    if is_url(uri):
        raise ValueError("can't write to a URL")
    filesystem, path = split_uri(uri)
    if isinstance(filesystem, pafs.LocalFileSystem):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    with filesystem.open_output_stream(path) as f:
        f.write(data)
