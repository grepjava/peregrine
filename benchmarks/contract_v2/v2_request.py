"""The requests of the-benchmarker/web-frameworks v2 scenario, for load generators.

    python v2_request.py ROUTE DIRECTORY

prints the method, path, content type and body file of ROUTE, one a line, the
last two empty for a request without a body. The body is written to DIRECTORY.
Sizes are those of the suite's load scripts: 100 items with six-digit ids, and
a 256 KiB upload. The suite varies the contents between requests; here every
request is the same.
"""

import json
import sys
from pathlib import Path


BOUNDARY = "benchmark-boundary"
ROUTES = {
    "index": ("GET", "/"),
    "create": ("POST", "/user"),
    "user": ("GET", "/user/00000042"),
    "serialization": ("GET", "/serialization?seed=abcdefgh"),
    "deserialization": ("POST", "/deserialization"),
    "upload": ("POST", "/upload"),
}


def request(route, directory):
    """(method, path, content type, body file) of a route."""
    method, path = ROUTES[route]
    if route == "deserialization":
        content_type = "application/json"
        items = [
            {
                "id": 100000 + i,
                "name": f"User {i}",
                "active": i % 2 == 0,
                "tags": ["api", "benchmark"],
                "profile": {"score": i, "note": None},
            }
            for i in range(100)
        ]
        body = json.dumps({"items": items}, separators=(",", ":")).encode()
    elif route == "upload":
        content_type = f"multipart/form-data; boundary={BOUNDARY}"
        head = (
            f"--{BOUNDARY}\r\n"
            'Content-Disposition: form-data; name="file"; filename="payload.bin"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        )
        body = head.encode() + b"abcdefgh" * 32768 + f"\r\n--{BOUNDARY}--\r\n".encode()
    else:
        return method, path, "", ""
    file = Path(directory) / f"{route}.body"
    file.write_bytes(body)
    return method, path, content_type, str(file)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ROUTES:
        sys.exit(f"usage: v2_request.py {{{','.join(ROUTES)}}} DIRECTORY")
    print("\n".join(request(*sys.argv[1:])))
