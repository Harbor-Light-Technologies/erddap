"""A small local HTTP server for development:  python -m tabledap_aws.server catalog.json"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from .app import App, Request, Settings


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self):
            parts = urlsplit(self.path)
            host = self.headers.get("Host", "localhost")
            req = Request(self.command, unquote(parts.path), parts.query,
                          {k.lower(): v for k, v in self.headers.items()}, f"http://{host}")
            resp = app.handle(req)
            self.send_response(resp.status)
            for k, v in resp.headers.items():
                if k.lower() != "content-length":
                    self.send_header(k, v)
            length = resp.headers.get("Content-Length", str(len(resp.body)))
            self.send_header("Content-Length", length)
            self.end_headers()
            self.wfile.write(resp.body)

        do_GET = do_HEAD = do_OPTIONS = do_POST = _serve  # noqa: N815

        def log_message(self, fmt, *args):  # quieter logs
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    return Handler


def serve(catalog_uri: str, port: int = 8080, prefix: str = "/erddap", results_uri: str | None = None):
    app = App(Settings(catalog_uri=catalog_uri, path_prefix=prefix, results_uri=results_uri))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    print(f"Serving http://127.0.0.1:{port}{prefix}/index.html")
    httpd.serve_forever()


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8080)
