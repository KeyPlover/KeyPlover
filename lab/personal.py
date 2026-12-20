"""Isolated personal client. Use stock web registration and the stock bw client."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from lab.channel import USERS, listen

HOST = "https://localhost:8443"
BASE = Path("/tmp")
clients = {}


def web(user, register, expected=None):
    from playwright.sync_api import TimeoutError as WaitTimeout
    from playwright.sync_api import sync_playwright

    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(
            args=["--ignore-certificate-errors-spki-list=" + (BASE / "pin").read_text()]
        )
        page = browser.new_page(locale="en-US")
        page.set_default_timeout(12000)
        page.goto(HOST + "/#/" + ("register" if register else "login"))

        def click(text):
            page.get_by_text(text, exact=True).first.click()

        page.locator("input[type=email]:visible").fill(user + "@example.com")
        click("Continue")
        pw = (BASE / user).read_text()
        fields = page.locator("input[type=password]:visible")
        fields.first.wait_for()
        if register:
            for field in fields.all():
                field.fill(pw)
            page.locator("input[type=checkbox]").uncheck()
            page.get_by_role("button", name="Create account").click()
        else:
            fields.first.fill(pw)
            page.get_by_role("button", name="Log in", exact=True).click()
        extension = page.get_by_text("Add it later", exact=True)
        account = (
            page.get_by_text(user[:2].upper(), exact=True).filter(visible=True).first
        )
        extension.or_(account).first.wait_for()
        if extension.is_visible():
            click("Add it later")
            click("Skip to web app")
        account.wait_for()
        try:
            page.get_by_text("Skip", exact=True).click(timeout=1500)
        except WaitTimeout:
            pass
        if expected:
            click(expected["title"])
            page.get_by_text("View login", exact=True).first.wait_for()
            if (
                page.locator("textarea:visible").first.input_value()
                != expected["notes"]
            ):
                raise ValueError
            page.get_by_role("button", name="Close").first.click()
        account.click()
        click("Lock now")
        page.get_by_text("Your vault is locked", exact=True).filter(
            visible=True
        ).first.wait_for()
        browser.close()


def issue(user):
    code = secrets.token_urlsafe(12)
    path = BASE / (user + ".new")
    path.write_text(hashlib.sha256(code.encode()).hexdigest())
    path.replace(BASE / (user + ".grant"))
    print(code)


def consume(user, code):
    path = BASE / (user + ".grant")
    if not path.exists():
        return False
    valid = 0 <= time.time() - path.stat().st_mtime < 90 and hmac.compare_digest(
        path.read_text(), hashlib.sha256(code.encode()).hexdigest()
    )
    path.unlink()
    return valid


class Client:
    def __init__(self, user, sid):
        self.user = user
        self.sid = sid
        self.last = time.monotonic()
        master = BASE / user
        if not master.exists():
            master.write_text(secrets.token_urlsafe(27) + "aA1!")
        if not (BASE / (user + ".ready")).exists():
            web(user, True)
            (BASE / (user + ".ready")).touch()
        self.home = Path(tempfile.mkdtemp(dir=BASE))
        self.env = {
            "HOME": str(self.home),
            "PATH": "/usr/bin:/bin",
            "BITWARDENCLI_APPDATA_DIR": str(self.home),
            "NODE_EXTRA_CA_CERTS": "/tmp/ca.pem",
        }
        try:
            self.bw("config", "server", HOST)
            self.env["BW_SESSION"] = (
                self.bw("login", user + "@example.com", "--passwordfile", str(master))
                .decode()
                .strip()
            )
            self.refresh()
        except BaseException:
            self.close()
            raise

    def bw(self, *args, data=None):
        raw = base64.b64encode(json.dumps(data).encode()) if data is not None else b""
        return subprocess.run(
            ["/bw", *args, "--raw", "--nointeraction"],
            env=self.env,
            input=raw,
            capture_output=True,
            timeout=32,
            check=True,
        ).stdout

    def close(self):
        self.env.clear()
        shutil.rmtree(self.home)

    def refresh(self):
        records = json.loads(self.bw("list", "items"))
        self.records = {
            r["id"]: r
            for r in records
            if r["type"] == 1
            and not r.get("organizationId")
            and not r.get("deletedDate")
        }

    def metadata(self):
        return [
            {
                "id": k,
                "title": r["name"],
                "username": r["login"].get("username") or "",
                "site": ((r["login"].get("uris") or [{}])[0].get("uri") or ""),
                "tag": next(
                    (
                        v.get("value")
                        for v in r.get("fields") or []
                        if v["name"] == "Tag"
                    ),
                    "",
                ),
                "notes": r.get("notes") or "",
                "favorite": bool(r.get("favorite")),
                "icon": {
                    "Design": "field",
                    "Work": "star",
                    "Engineering": "orbit",
                    "Personal": "leaf",
                }.get(
                    next(
                        (
                            v.get("value")
                            for v in r.get("fields") or []
                            if v["name"] == "Tag"
                        ),
                        "",
                    ),
                    "key",
                ),
                "updated": r.get("revisionDate"),
            }
            for k, r in self.records.items()
        ]

    def act(self, action, body):
        self.last = time.monotonic()
        key = body.get("id")
        if action == "sync":
            self.bw("sync")
            self.refresh()
        elif action != "unlock":
            if action == "save" and key is None:
                obj = {"type": 1, "login": {"password": secrets.token_urlsafe(20)}}
            else:
                obj = json.loads(json.dumps(self.records[key]))
            if action == "reveal":
                return {"password": obj["login"]["password"]}
            if action == "delete":
                self.bw("delete", "item", key)
                del self.records[key]
            else:
                if action == "favorite":
                    obj["favorite"] = not obj.get("favorite")
                elif action == "rotate":
                    obj["login"]["password"] = secrets.token_urlsafe(20)
                elif action == "save":
                    if (
                        not all(
                            type(body.get(k)) is str
                            and len(body[k]) <= limit
                            and "\x00" not in body[k]
                            for k, limit in zip(
                                ("title", "username", "site", "tag", "notes"),
                                (60, 100, 100, 24, 500),
                                strict=True,
                            )
                        )
                        or not body["title"].strip()
                    ):
                        raise ValueError
                    obj.update(
                        name=body["title"],
                        notes=body["notes"],
                        fields=[{"name": "Tag", "type": 0, "value": body["tag"]}],
                    )
                    obj["login"].update(
                        username=body["username"],
                        uris=[{"uri": body["site"]}] if body["site"] else [],
                    )
                else:
                    raise ValueError
                args = ("edit", "item", key) if key else ("create", "item")
                record = json.loads(self.bw(*args, data=obj))
                key = record["id"]
                self.records[key] = record
        return {"items": self.metadata(), "selected": key if action == "save" else None}


def sweep():
    for key, c in list(clients.items()):
        if time.monotonic() - c.last >= 300:
            clients.pop(key).close()


def handle(user, action, sid, body):
    if action in ("lock", "revoke"):
        for key, c in list(clients.items()):
            if c.user == user and (action == "revoke" or c.sid == sid):
                clients.pop(key).close()
        return {"ok": True}
    key = (user, sid)
    if action == "unlock":
        if not consume(user, body["grant"]):
            return {"ok": False}
        if key in clients:
            clients.pop(key).close()
        clients[key] = Client(user, sid)
    if key not in clients:
        return {"ok": False, "locked": True}
    return {"ok": True, **clients[key].act(action, body)}


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 2 and sys.argv[1] in USERS:
        issue(sys.argv[1])
    else:
        cert = sys.stdin.buffer.read()
        (BASE / "ca.pem").write_bytes(cert)
        pub = subprocess.run(
            ["openssl", "x509", "-pubkey", "-noout"],
            input=cert,
            capture_output=True,
            check=True,
        ).stdout
        der = subprocess.run(
            ["openssl", "pkey", "-pubin", "-outform", "DER"],
            input=pub,
            capture_output=True,
            check=True,
        ).stdout
        (BASE / "pin").write_bytes(base64.b64encode(hashlib.sha256(der).digest()))
        listen(handle, sweep)
