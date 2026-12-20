"""Offline authenticator. Only a new, unbound seed may leave this process."""

import base64
import hmac
import json
import os
import re
import secrets
import socketserver
import sqlite3
import time
from pathlib import Path

from lab.factor import totp

os.umask(0o077)
db = sqlite3.connect("/data/factors.db")
db.execute(
    "CREATE TABLE IF NOT EXISTS factors(id TEXT PRIMARY KEY,seed BLOB,expires INTEGER,used INTEGER,tries INTEGER,until INTEGER)"
)


def respond(user, code=None):
    now = int(time.time())
    if user == "@new":
        ident = secrets.token_hex(24)
        seed = secrets.token_bytes(20)
        db.execute("DELETE FROM factors WHERE expires>0 AND expires<?", (now,))
        db.execute("INSERT INTO factors VALUES(?,?,?,-1,0,0)", (ident, seed, now + 600))
        return {"id": ident, "secret": base64.b32encode(seed).decode()}
    row = db.execute(
        "SELECT seed,expires,used,tries,until FROM factors WHERE id=?", (user,)
    ).fetchone()
    if not row or not isinstance(code, str) or not re.fullmatch("[0-9]{6}", code):
        return {"ok": False}
    seed, end, last, tries, until = row
    if (end and end <= now) or now < until or now // 30 <= last:
        return {"ok": False}
    valid = hmac.compare_digest(code, totp(seed, now))
    if valid:
        db.execute(
            "UPDATE factors SET expires=0,used=?,tries=0 WHERE id=?", (now // 30, user)
        )
    else:
        db.execute(
            "UPDATE factors SET tries=?,until=? WHERE id=?",
            ((tries + 1) % 5, now + 60 if tries == 4 else 0, user),
        )
    return {"ok": valid}


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(4)
        try:
            with db:
                data = respond(**json.loads(self.rfile.readline(2048)))
        except Exception:  # noqa: BLE001 - never disclose request details
            data = {"ok": False}
        self.wfile.write(json.dumps(data).encode() + b"\n")


path = Path("/channel/socket")
path.unlink(missing_ok=True)
with socketserver.UnixStreamServer(str(path), Handler) as server:
    server.serve_forever()
