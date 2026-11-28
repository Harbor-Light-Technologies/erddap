"""AWS Lambda entry point (Lambda Function URL or API Gateway HTTP API, payload format 2.0)."""
from __future__ import annotations

import base64
from urllib.parse import unquote

from .app import App, Request, Settings

_app: App | None = None


def handler(event, context):  # noqa: ARG001
    global _app
    if _app is None:
        _app = App(Settings.from_env())
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    http = (event.get("requestContext") or {}).get("http") or {}
    host = headers.get("x-forwarded-host") or headers.get("host", "localhost")
    scheme = headers.get("x-forwarded-proto", "https")
    req = Request(
        method=http.get("method", "GET").upper(),
        path=unquote(event.get("rawPath") or "/"),
        query=event.get("rawQueryString") or "",
        headers=headers,
        base_url=f"{scheme}://{host}",
    )
    resp = _app.handle(req)
    return {
        "statusCode": resp.status,
        "headers": {k: str(v) for k, v in resp.headers.items()},
        "body": base64.b64encode(resp.body).decode("ascii"),
        "isBase64Encoded": True,
    }
