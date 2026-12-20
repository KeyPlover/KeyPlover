"""One-shot OpenBao exercise. Run only inside the disposable lab container."""

import hashlib
import json
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CURRENT = "current/demo/dev"
POLICY = 'path "current/demo/dev" { capabilities = ["read"] }'
FIELDS = {"DEMO_TOKEN", "DEMO_MESSAGE"}
URL = "http://127.0.0.1:8200/v1/"


class Failure(Exception):
    """Fixed diagnostic only. Never include a response or credentials."""


def require(condition, label):
    if not condition:
        raise Failure(label)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def api(path, body=None, token=None, expected=(200, 204)):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Vault-Token"] = token
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(URL + path, data=data, headers=headers)
    try:
        with http.open(request, timeout=30) as response:
            status = response.status
            result = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        status, result = error.code, {}
    require(status in expected, "unexpected HTTP status " + str(status))
    return result


def setup():
    for _ in range(60):
        try:
            status = api("sys/init")
            break
        except urllib.error.URLError:
            time.sleep(0.25)
    else:
        raise Failure("server unavailable")
    require(status["initialized"] is False, "refusing an initialized server")
    init = api("sys/init", {"secret_shares": 1, "secret_threshold": 1})
    api("sys/unseal", {"key": init["keys"][0]})
    root = init["root_token"]
    for _ in range(60):
        if not api("sys/leader")["is_self"]:
            time.sleep(0.25)
        else:
            break

    else:
        raise Failure("Raft leader unavailable")

    def admin(path, body):
        return api(path, body, root)

    for mount, version in (("current", "1"), ("history", "2")):
        admin("sys/mounts/" + mount, {"type": "kv", "options": {"version": version}})
    admin("sys/auth/approle", {"type": "approle"})
    admin("sys/policies/acl/demo", {"policy": POLICY})
    admin(
        "auth/approle/role/demo",
        {
            "token_policies": ["demo"],
            "token_no_default_policy": True,
            "token_ttl": "60s",
            "token_max_ttl": "60s",
            "secret_id_num_uses": 1,
            "secret_id_ttl": "60s",
        },
    )
    for project in ("demo", "neighbor"):
        for env in ("dev", "prod"):
            admin(f"current/{project}/{env}", fixture())
    admin("history/data/demo/dev", {"data": fixture()})
    current = fixture()
    admin(CURRENT, current)
    return root, current


def fixture():
    return {
        "DEMO_TOKEN": "kp_test_" + secrets.token_hex(24),
        "DEMO_MESSAGE": " synthetic = 🪶\nsecond line\n",
    }


def issue(root):
    role = api("auth/approle/role/demo/role-id", token=root)["data"]["role_id"]
    secret = api("auth/approle/role/demo/secret-id", {}, root)["data"]["secret_id"]
    return {"role_id": role, "secret_id": secret}


def login(credentials):
    auth = api("auth/approle/login", credentials)["auth"]
    require(0 < auth["lease_duration"] <= 60, "unbounded lease")
    return auth["client_token"]


def digest(values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def launch(token, expected):
    # No cached reads. Construct the child's entire environment from the grant.
    values = api(CURRENT, token=token)["data"]
    require(
        set(values) == FIELDS
        and all(isinstance(v, str) and "\x00" not in v for v in values.values()),
        "invalid workload schema",
    )
    child = subprocess.run(
        [sys.executable, "-I", "-B", "/app/consumer.py"],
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
    except Failure as error:
        require(
            str(error) == "unexpected HTTP status " + str(status),
            "launch did not fail at authorization",
        )
        return
    raise Failure("unauthorized launch")


def run():
    require(
        Path("/.dockerenv").is_file()
        and Path(__file__).resolve() == Path("/app/worker.py")
        and {p.name for p in Path("/sys/class/net").iterdir()} == {"lo"},
        "use ./kplo demo in an isolated Docker namespace",
    )
    root, current = setup()
    print("PASS  isolated storage and four synthetic configurations")
    grant = issue(root)
    token = login(grant)
    api("auth/approle/login", grant, expected=(400, 403))
    print("PASS  single-use AppRole login and bounded lease")
    for path in (
        "current/demo/prod",
        "current/neighbor/dev",
        "current/neighbor/prod",
        "current/demo?list=true",
        "history/data/demo/dev?version=1",
    ):
        api(path, token=token, expected=(403,))
    api(CURRENT, fixture(), token, expected=(403,))
    require(
        api(CURRENT + "?version=1", token=token)["data"] == current, "old value visible"
    )
    print("PASS  cross-scope reads, listing, history and writes denied")
    launch(token, digest(current))
    print("PASS  fixed child received exact values without broker credentials")
    api("auth/token/revoke", {"token": token}, root)
    blocked(token, 403)
    print("PASS  revoked token cannot launch")
    fresh = login(issue(root))
    launch(fresh, digest(current))
    api("sys/seal", {}, root)
    blocked(fresh, 503)
    print("PASS  sealed backend prevents a new launch")


if __name__ == "__main__":
    try:
        run()
    except Exception as error:  # noqa: BLE001 - prevent raw errors crossing the lab boundary
        print(
            "FAIL ", str(error) if isinstance(error, Failure) else type(error).__name__
        )
        sys.exit(1)
