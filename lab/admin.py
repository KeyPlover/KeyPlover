"""Privileged lab operations. Mounted only in the administrative container."""

import json
import re
import secrets
import sys
import time
import urllib.error

from .common import (
    CURRENT,
    ENVIRONMENT,
    NEIGHBORS,
    PRIVATE,
    Status,
    api,
    digest,
    entry,
    require,
)
from .configuration import Publisher, import_record, preview, rollback
from .profiles import config, validate

BOOT = PRIVATE / "bootstrap"
POLICY = 'path "' + CURRENT + '" { capabilities = ["read"] }'
ROLE = "auth/approle/role/demo"
SNAP = "sys/storage/raft/snapshot"


def fixture(message=" synthetic = 🪶\nsecond line\n"):
    return {"DEMO_TOKEN": "kp_test_" + secrets.token_hex(24), "DEMO_MESSAGE": message}


def initialize():
    for _ in range(60):
        try:
            status = api("sys/init")
            break
        except urllib.error.URLError:
            time.sleep(0.25)
    else:
        raise RuntimeError("unavailable")
    require(status["initialized"] is False, "refusing an initialized server")
    init = api("sys/init", {"secret_shares": 1, "secret_threshold": 1})
    unseal(init)
    return init


def unseal(init):
    api("sys/unseal", {"key": init["keys"][0]})
    for _ in range(100):
        if api("sys/leader")["is_self"]:
            return
        time.sleep(0.2)
    raise RuntimeError("no leader")


def enable(root):
    api("sys/auth/approle", {"type": "approle"}, root)
    api(
        ROLE,
        {
            "token_policies": ["demo"],
            "token_no_default_policy": True,
            "token_ttl": "60s",
            "token_max_ttl": "60s",
            "secret_id_num_uses": 1,
            "secret_id_ttl": "60s",
        },
        root,
    )


def profile(name):
    spec = json.loads((PRIVATE / "profile").read_text())
    return config(spec, ENVIRONMENT, name, fixture()["DEMO_TOKEN"])


def setup():
    init = initialize()
    BOOT.write_text(json.dumps(init))
    root = init["root_token"]
    for mount, version in (("current", "1"), ("history", "2")):
        api(
            "sys/mounts/" + mount, {"type": "kv", "options": {"version": version}}, root
        )
    api("sys/policies/acl/demo", {"policy": POLICY}, root)
    enable(root)
    for path in NEIGHBORS:
        api(path, fixture(), root)
    publisher = Publisher(root)
    first = profile("base")
    publisher.publish(publisher.stage(first, 0))
    require(publisher.current() == first, "import mismatch")
    (PRIVATE / "neighbors").write_text(
        digest([api(path, token=root)["data"] for path in NEIGHBORS])
    )


def configure(p, action):
    if action == "stage":
        initial = p.current()
        proposed = json.dumps(profile("preview"))
        changes = preview(initial, proposed)
        require(
            "DEMO_TOKEN" in changes and p.current() == initial,
            "preview failed",
        )
        p.stage(import_record(proposed), 1)
        require(p.current() == initial, "staging changed current")
        try:
            p.stage(fixture(), 1)
        except Status as error:
            require(error.status == 400, "wrong CAS rejection")
        else:
            raise RuntimeError("CAS accepted stale writer")
    elif action == "resume":
        require(p.publish(2), "missing interrupted update")
    elif action == "rollback":
        require(not p.publish(2), "retry rewrote current")
        old = p.version(1)["values"]
        live = p.current()
        require(live["DEMO_TOKEN"] != old["DEMO_TOKEN"], "rotation missing")
        p.publish(p.stage(rollback(old, live), 2))
        require(
            p.current()
            == {"DEMO_TOKEN": live["DEMO_TOKEN"], "DEMO_MESSAGE": old["DEMO_MESSAGE"]},
            "unsafe rollback",
        )


def grant(root):
    return {
        "role_id": api(ROLE + "/role-id", token=root)["data"]["role_id"],
        "secret_id": api(ROLE + "/secret-id", {}, root)["data"]["secret_id"],
    }


def snapshot(root, p):
    # A test-only outstanding grant makes the snapshot deliberately stale.
    probe = api(
        "auth/token/create",
        {"policies": ["demo"], "no_default_policy": True, "ttl": "10m"},
        root,
    )["auth"]
    require(
        api(CURRENT, token=probe["client_token"])["data"] == p.current(), "probe denied"
    )
    (PRIVATE / "probe").write_text(json.dumps(probe))
    (PRIVATE / "old-grant").write_text(json.dumps(grant(root)))
    (PRIVATE / "expected").write_text(digest([p.version(i) for i in (1, 2, 3)]))
    archive = api(SNAP, token=root, raw=True)
    require(b"kp_test_" not in archive, "plaintext snapshot marker")
    sys.stdout.buffer.write(archive)


def rotate(root, p):
    probe = json.loads((PRIVATE / "probe").read_text())
    api("auth/token/revoke-accessor", {"accessor": probe["accessor"]}, root)
    api(CURRENT, token=probe["client_token"], expected=(403,))
    # This trusted recovery journal survives the loss of the source server.
    replacement = fixture(p.current()["DEMO_MESSAGE"])
    (PRIVATE / "replacement").write_text(json.dumps(replacement))
    p.publish(p.stage(replacement, 3))


def restore(init, p):
    fresh = initialize()
    api(SNAP + "-force", sys.stdin.buffer.read(), fresh["root_token"], raw=True)
    # Force restore is asynchronous. Wait for the source barrier to replace the target.
    for _ in range(150):
        try:
            if api("sys/seal-status")["sealed"]:
                break
        except (urllib.error.URLError, Status):
            pass
        time.sleep(0.2)
    else:
        raise RuntimeError("restore never sealed")
    unseal(init)
    require(
        digest([p.version(i) for i in (1, 2, 3)]) == (PRIVATE / "expected").read_text(),
        "history mismatch",
    )
    require(p.current() == p.version(3)["values"], "restore mismatch")
    root = init["root_token"]
    require(
        api("sys/policies/acl/demo", token=root)["data"]["policy"] == POLICY,
        "policy changed",
    )
    probe = json.loads((PRIVATE / "probe").read_text())
    api("auth/token/revoke-accessor", {"accessor": probe["accessor"]}, root)
    api(CURRENT, token=probe["client_token"], expected=(403,))
    # Retire restored role IDs and any still-valid SecretIDs before admission.
    api("sys/auth/approle", token=root, method="DELETE")
    enable(root)
    api(
        "auth/approle/login",
        json.loads((PRIVATE / "old-grant").read_text()),
        expected=(400, 403),
    )
    replacement = json.loads((PRIVATE / "replacement").read_text())
    require(
        replacement["DEMO_TOKEN"] != p.current()["DEMO_TOKEN"], "missing replacement"
    )
    p.publish(p.stage(replacement, 3))
    require(p.current() == replacement, "recovery journal mismatch")
    require(
        digest([api(path, token=root)["data"] for path in NEIGHBORS])
        == (PRIVATE / "neighbors").read_text(),
        "neighbor changed",
    )


STATE = ("bootstrap", "probe", "old-grant", "expected", "neighbors", "replacement")


def export_ledger(p):
    require(p.current() == p.version(4)["values"], "uncommitted recovery revision")
    print(
        json.dumps(
            {
                "format": 1,
                "path": CURRENT,
                "base": 3,
                "head": 4,
                "committed": digest(p.current()),
                "state": {k: (PRIVATE / k).read_text() for k in STATE},
            }
        )
    )


def load_ledger(record):
    require(
        record["format"] == 1
        and record["path"] == CURRENT
        and record["base"] == 3
        and record["head"] == 4,
        "wrong journal scope or revision",
    )
    state = record["state"]
    require(
        set(state) == set(STATE)
        and digest(import_record(state["replacement"])) == record["committed"],
        "incomplete recovery journal",
    )
    for key in STATE:
        with (PRIVATE / key).open("x") as dest:
            dest.write(state[key])


def run(action):
    if action == "load-ledger":
        load_ledger(json.load(sys.stdin))
        return
    if action == "init":
        spec = json.load(sys.stdin)
        validate(spec)
        (PRIVATE / "profile").write_text(json.dumps(spec))
        setup()
        return
    init = json.loads(BOOT.read_text())
    root = init["root_token"]
    p = Publisher(root)
    if action == "ledger":
        export_ledger(p)
    elif action in ("stage", "resume", "rollback"):
        configure(p, action)
    elif action == "issue":
        print(json.dumps({"grant": grant(root), "expected": digest(p.current())}))
    elif action == "revoke":
        api(
            "auth/token/revoke-accessor",
            {"accessor": json.load(sys.stdin)["accessor"]},
            root,
        )
    elif action == "snapshot":
        snapshot(root, p)
    elif action == "rotate":
        rotate(root, p)
    elif action == "restore":
        restore(init, p)
    elif action == "checkpoint":
        marker = sys.stdin.buffer.read().decode()
        require(re.fullmatch("[a-f0-9]{64}", marker), "invalid checkpoint")
        api("current/checkpoints/" + marker, {"restored": True}, root)
    elif action == "seal":
        api("sys/seal", {}, root)
    else:
        raise ValueError


if __name__ == "__main__":
    entry(run)
