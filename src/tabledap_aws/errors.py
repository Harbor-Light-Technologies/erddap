"""ERDDAP-style errors.

ERDDAP reports every failure as a plain-text OPeNDAP error body:

    Error {
        code=404;
        message="Not Found: Your query produced no matching results. (nRows = 0)";
    }
"""
from __future__ import annotations

from .javafmt import to_json_string

QUERY_ERROR = "Query error: "
THERE_IS_NO_DATA = "Your query produced no matching results."

_PREFIX = {
    400: "Bad Request: ",
    401: "Unauthorized: ",
    403: "Forbidden: ",
    404: "Not Found: ",
    408: "Request Timeout: ",
    413: "Payload Too Large: ",
    416: "Requested Range Not Satisfiable: ",
    422: "Unprocessable Content: ",
    429: "Too Many Requests: ",
    500: "Internal Server Error: ",
    503: "Service Unavailable: ",
}


class ErddapError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message

    def body(self) -> str:
        msg = _PREFIX.get(self.status, "") + self.message
        return (
            "Error {\n"
            f"    code={self.status};\n"
            f"    message={to_json_string(msg, first_u=65536, encode_newline=False)};\n"
            "}\n"
        )


class QueryError(ErddapError):
    """HTTP 400. The request can never succeed as written."""

    def __init__(self, message: str):
        super().__init__(400, QUERY_ERROR + message)


class NoDataError(ErddapError):
    """HTTP 404. The request was valid but matched no rows."""

    def __init__(self, detail: str = "(nRows = 0)"):
        super().__init__(404, f"{THERE_IS_NO_DATA} {detail}".strip())


class NotFoundError(ErddapError):
    def __init__(self, message: str):
        super().__init__(404, message)


def unknown_dataset(dataset_id: str) -> NotFoundError:
    return NotFoundError(f"Currently unknown datasetID={dataset_id}")
