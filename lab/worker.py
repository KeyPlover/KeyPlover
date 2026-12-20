"""Broker. Its container never mounts bootstrap material or an admin module."""

import json
import subprocess
import sys
from pathlib import Path

from .common import (
    CURRENT,
    FIELDS,
    HISTORY,
    NEIGHBORS,
    PRIVATE,
    Status,
    api,
    digest,
    entry,
    require,
)

TOKEN = PRIVATE / "lease"


def login(credentials):
    auth = api("auth/approle/login", credentials)["auth"]
    require(0 < auth["lease_duration"] <= 60, "unbounded lease")
    require(set(auth["policies"]) == {"demo"}, "unexpected policy")
    return auth


def launch(token, expected):
    values = api(CURRENT, token=token)["data"]
    require(
        set(values) == FIELDS
        and all(isinstance(v, str) and "\x00" not in v for v in values.values()),
        "invalid workload schema",
    )
    require(digest(values) == expected, "unexpected published configuration")
    child = subprocess.run(
        [sys.executable, "-I", "-B", "/app/lab/consumer.py"],
        env=values,
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        user=65534,
        group=65534,
        extra_groups=[],
        timeout=5,
    )
    require(
        child.returncode == 0
        and not child.stderr
        and child.stdout.strip() == expected.encode(),
        "consumer mismatch",
    )


def blocked(token, status):
    try:
        launch(token, "")
    except Status as error:
        require(error.status == status, "wrong denial")
        return
    raise RuntimeError("unauthorized launch")


def run(action):
    if action in ("denied", "sealed"):
        blocked(TOKEN.read_text(), 403 if action == "denied" else 503)
        return
    require(action == "run", "unknown broker action")
    require(
        not (PRIVATE / "bootstrap").exists() and not Path("/app/lab/admin.py").exists(),
        "administrative mount present",
    )
    message = json.load(sys.stdin)
    require(
        set(message) == {"grant", "expected"}
        and set(message["grant"]) == {"role_id", "secret_id"},
        "invalid handoff",
    )
    auth = login(message["grant"])
    token = auth["client_token"]
    TOKEN.write_text(token)
    api("auth/approle/login", message["grant"], expected=(400, 403))
    for path in (
        *NEIGHBORS,
        "current/demo?list=true",
        HISTORY + "?version=1",
        "sys/storage/raft/snapshot",
        "sys/policies/acl/demo",
        "auth/approle/role/demo/role-id",
    ):
        api(path, token=token, expected=(403,))
    api(CURRENT, {"forbidden": "synthetic"}, token, expected=(403,))
    require(
        digest(api(CURRENT + "?version=1", token=token)["data"]) == message["expected"],
        "old version visible",
    )
    launch(token, message["expected"])
    # Only the revocation handle travels back. The bearer token stays here.
    print(json.dumps({"accessor": auth["accessor"]}))


if __name__ == "__main__":
    entry(run)
