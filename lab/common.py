"""Small fixed-address API client shared by the two isolated processes."""

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ENVIRONMENT = os.environ.get("KP_LAB_ENV", "dev")
if ENVIRONMENT not in ("dev", "staging"):
    raise ValueError("invalid lab environment")
CURRENT = f"current/demo/{ENVIRONMENT}"
OTHER = "current/demo/staging" if ENVIRONMENT == "dev" else "current/demo/dev"
NEIGHBORS = (OTHER, "current/neighbor/dev", "current/neighbor/staging")
HISTORY = f"history/data/demo/{ENVIRONMENT}"
FIELDS = {"DEMO_TOKEN", "DEMO_MESSAGE"}
URL = "http://127.0.0.1:8200/v1/"
PRIVATE = Path("/private")


class Failure(Exception):
    """Only fixed diagnostics, never service responses."""


class Status(Failure):
    def __init__(self, status):
        super().__init__(f"unexpected HTTP status {status}")
        self.status = status


def require(condition, label):
    if not condition:
        raise Failure(label)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def api(path, body=None, token=None, expected=(200, 204), *, raw=False, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Vault-Token"] = token
    data = body
    if isinstance(body, bytes):
        headers["Content-Type"] = "application/octet-stream"
    elif body is not None:
        data = json.dumps(body).encode()
    request = urllib.request.Request(
        URL + path, data=data, headers=headers, method=method
    )
    try:
        with http.open(request, timeout=35) as response:
            status = response.status
            result = response.read()
    except urllib.error.HTTPError as error:
        status, result = error.code, b""
        error.close()
    if status not in expected:
        raise Status(status)
    return result if raw else json.loads(result or b"{}")


def digest(values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def entry(command):
    try:
        require(
            Path("/.dockerenv").is_file()
            and Path(__file__).parent == Path("/app/lab")
            and {p.name for p in Path("/sys/class/net").iterdir()} == {"lo"},
            "isolated lab required",
        )
        command(sys.argv[1])
    except Exception as error:  # noqa: BLE001 - suppress service bodies and credentials
        print(
            str(error) if isinstance(error, Failure) else type(error).__name__,
            file=sys.stderr,
        )
        sys.exit(1)
