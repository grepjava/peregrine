"""Raw WSGI app for the v2 scenario of the-benchmarker/web-frameworks.

The suite has no raw WSGI entry, so this one is ours. It shares the parsing of
the ASGI app beside it.
"""

import hashlib
import json

from asgi import (
    _extract_multipart_boundary,
    _is_eight_ascii_digits,
    _is_json_content_type,
    _parse_multipart_upload,
    _parse_seed_query,
    _validate_deserialization,
)


_REASONS = {200: "200 OK", 400: "400 Bad Request", 404: "404 Not Found", 415: "415 Unsupported Media Type"}


def _read_body(environ):
    length = environ.get("CONTENT_LENGTH")
    return environ["wsgi.input"].read(int(length)) if length else environ["wsgi.input"].read()


def _respond(environ):
    """(status, JSON-serializable value or None for an empty body)."""
    method = environ["REQUEST_METHOD"]
    path = environ.get("PATH_INFO") or "/"
    query = environ.get("QUERY_STRING", "").encode("latin-1")
    content_type = environ.get("CONTENT_TYPE", "").encode("latin-1")

    if method == "GET":
        if path == "/":
            return 200, None
        if path.startswith("/user/"):
            user_id = path[6:]
            return (200, {"id": user_id}) if _is_eight_ascii_digits(user_id) else (400, None)
        if path == "/serialization":
            seed = _parse_seed_query(query)
            return (400, None) if seed is None else (200, [{"seed": seed} for _ in range(100)])
    elif method == "POST":
        body = _read_body(environ)
        if path == "/user":
            return 200, None
        if path == "/deserialization":
            if not _is_json_content_type(content_type):
                return 415, None
            checksum = None if query else _validate_deserialization(body)
            return (400, None) if checksum is None else (200, {"count": 100, "checksum": checksum})
        if path == "/upload":
            status, boundary = _extract_multipart_boundary(content_type)
            if status != 200:
                return status, None
            data = _parse_multipart_upload(body, boundary)
            if data is None:
                return 400, None
            return 200, {
                "first_byte": data[0] if data else None,
                "last_byte": data[-1] if data else None,
                "checksum": hashlib.sha256(data).hexdigest(),
            }
    return 404, None


def application(environ, start_response):
    status, value = _respond(environ)
    headers = []
    body = b""
    if value is not None:
        body = json.dumps(value, separators=(",", ":")).encode()
        headers.append(("Content-Type", "application/json"))
    headers.append(("Content-Length", str(len(body))))
    start_response(_REASONS[status], headers)
    return [body]
