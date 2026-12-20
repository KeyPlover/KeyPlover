"""Ephemeral browser identities. Only the server holds the session database."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from pathlib import Path
from types import SimpleNamespace

from .access import DEFAULTS, TEAMS, active, log, manage
from .common import Failure, require
from .profiles import resolve
from .recovery import write_once
from .team import cli, decision, edit, revision, transaction, transition

ROOT = Path(__file__).resolve().parents[1]
IDLE = 300
LIFETIME = 1800
ITEMS = [
    (
        "Fieldwork",
        "fieldwork.test",
        "field",
        "Design",
        "Shared design library and brand references.",
        1,
    ),
    (
        "Northstar",
        "northstar.test",
        "star",
        "Work",
        "Workspace for the launch calendar and quarterly planning.",
        1,
    ),
    (
        "Orbit",
        "orbit.test",
        "orbit",
        "Engineering",
        "Issue tracking for the platform team.",
        0,
    ),
    (
        "Canopy",
        "canopy.test",
        "leaf",
        "Personal",
        "Reading list and saved articles.",
        0,
    ),
    (
        "Parallax",
        "parallax.test",
        "layers",
        "Design",
        "Prototypes and illustration files.",
        1,
    ),
    (
        "Sundial",
        "sundial.test",
        "sun",
        "Work",
        "Time tracking and team availability.",
        0,
    ),
    (
        "Relay",
        "relay.test",
        "relay",
        "Engineering",
        "Build notifications and release notes.",
        0,
    ),
    (
        "Tidal",
        "tidal.test",
        "wave",
        "Personal",
        "Weekly playlists and listening history.",
        0,
    ),
]


def totp(seed, now):
    # RFC 6238, SHA-1, 30-second step, six digits. Only accept the current step.
    mac = hmac.digest(seed, struct.pack(">Q", int(now) // 30), "sha1")
    offset = mac[-1] & 15
    value = int.from_bytes(mac[offset : offset + 4], "big") & 0x7FFFFFFF
    return f"{value % 1000000:06d}"


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def initialize(folder):
    dbpath = folder / "lab.db"
    ids = folder / "cli"
    cli(
        [
            str(dbpath),
            "init",
            "--environment",
            "dev",
            "--directory",
            str(ids),
            "--spec",
            str(ROOT / "examples/project.json"),
        ]
    )
    # No CLI bearer credentials needed by this separate, disposable web lab.
    for path in ids.iterdir():
        path.unlink()
    ids.rmdir()
    for part in ("passwords", "authenticators"):
        (folder / part).mkdir(mode=0o700)
    with transaction(dbpath) as db:
        db.execute(
            "CREATE TABLE login(name TEXT PRIMARY KEY,salt BLOB,password BLOB,seed BLOB,used INTEGER,failures INTEGER,until INTEGER)"
        )
        db.execute(
            "CREATE TABLE sessions(id TEXT PRIMARY KEY,verifier BLOB UNIQUE,name TEXT,started INTEGER,seen INTEGER)"
        )
        db.execute(
            "CREATE TABLE items(id INTEGER PRIMARY KEY AUTOINCREMENT,owner TEXT,title TEXT,username TEXT,site TEXT,icon TEXT,tag TEXT,notes TEXT,favorite INTEGER,password TEXT,updated INTEGER)"
        )
        for name in DEFAULTS:
            password = secrets.token_urlsafe(16)
            salt = secrets.token_bytes(16)
            seed = secrets.token_bytes(20)
            db.execute(
                "INSERT INTO login VALUES(?,?,?,?, -1,0,0)",
                (name, salt, derive(password, salt), seed),
            )
            write_once(folder / "passwords" / name, password.encode())
            write_once(folder / "authenticators" / name, base64.b32encode(seed))
            for title, site, icon, tag, notes, favorite in ITEMS:
                db.execute(
                    "INSERT INTO items(owner,title,username,site,icon,tag,notes,favorite,password,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        name,
                        title,
                        name + "@keyplover.test",
                        site,
                        icon,
                        tag,
                        notes,
                        favorite,
                        secrets.token_urlsafe(20),
                        int(time.time()),
                    ),
                )
    return dbpath


def fingerprint(raw):
    return hashlib.sha256(raw.encode()).digest()


def login(db, body, now):
    name = body.get("name")
    password = body.get("password")
    code = body.get("code")
    require(
        all(isinstance(x, str) and len(x) <= 128 for x in (name, password, code)),
        "Sign-in failed",
    )
    row = db.execute(
        "SELECT salt,password,seed,used,failures,until FROM login WHERE name=?", (name,)
    ).fetchone()
    salt, expected, seed, used, fails, until = row or (
        bytes(16),
        bytes(32),
        bytes(20),
        -1,
        0,
        0,
    )
    require(now >= until, "Sign-in failed")
    correct = hmac.compare_digest(derive(password, salt), expected)
    second = hmac.compare_digest(totp(seed, now).encode(), code.encode())
    if not (
        row
        and correct
        and second
        and used < now // 30
        and active(db, name, DEFAULTS[name])
    ):
        db.execute(
            "UPDATE login SET failures=?,until=? WHERE name=?",
            ((fails + 1) % 5, now + 60 if fails == 4 else 0, name),
        )
        raise Failure("Sign-in failed")
    db.execute(
        "UPDATE login SET used=?,failures=0,until=0 WHERE name=?", (now // 30, name)
    )
    raw = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?,?,?)",
        (secrets.token_hex(8), fingerprint(raw), name, now, now),
    )
    return raw, name


def session(db, raw, now):
    db.execute(
        "DELETE FROM sessions WHERE seen<=? OR started<=?", (now - IDLE, now - LIFETIME)
    )
    row = db.execute(
        "SELECT s.id,s.name,m.team FROM sessions s JOIN members m ON m.name=s.name WHERE s.verifier=?",
        (fingerprint(raw),),
    ).fetchone()
    require(row and active(db, row[1], row[2]), "Session ended")
    return row


def rows(cursor):
    keys = [col[0] for col in cursor.description]
    return [dict(zip(keys, row, strict=True)) for row in cursor]


def state(db, who, team, sid):
    head, env, spec, author = revision(db)
    permissions = TEAMS[team]
    result = {
        "name": who,
        "team": team,
        "permissions": sorted(permissions),
        "sid": sid,
        "sessions": rows(
            db.execute(
                "SELECT id,started,seen FROM sessions WHERE name=? ORDER BY started DESC",
                (who,),
            )
        ),
        "items": rows(
            db.execute(
                "SELECT id,title,username,site,icon,tag,notes,favorite,updated FROM items WHERE owner=? ORDER BY id",
                (who,),
            )
        ),
        "project": {
            "revision": head,
            "author": author,
            "environment": env,
            **decision(db, head),
        },
    }
    if "checkout" in permissions:
        result["project"]["fields"] = spec["environments"][env]["preview"]
        result["project"]["message"] = resolve(spec, env, "preview")[0]["MESSAGE"]
    for action in ("members", "audit"):
        if action in permissions:
            result[action] = manage(db, SimpleNamespace(action=action), head, env, who)
    return result


def perform(db, action, body, who, team, sid):
    if action == "end":
        require(type(body.get("id")) is str, "Session unavailable")
        cursor = db.execute(
            "DELETE FROM sessions WHERE name=? AND id=?", (who, body.get("id"))
        )
        require(cursor.rowcount == 1, "Session unavailable")
        return
    if action == "others":
        db.execute("DELETE FROM sessions WHERE name=? AND id!=?", (who, sid))
        return
    if action in ("favorite", "reveal", "save", "rotate", "delete"):
        key = body.get("id")
        if key is not None or action != "save":
            require(type(key) is int, "Item unavailable")
            item = db.execute(
                "SELECT password FROM items WHERE owner=? AND id=?", (who, key)
            ).fetchone()
            require(item, "Item unavailable")
        if action == "reveal":
            return {"password": item[0]}
        if action == "delete":
            db.execute("DELETE FROM items WHERE owner=? AND id=?", (who, key))
            return
        if action == "rotate":
            db.execute(
                "UPDATE items SET password=?,updated=? WHERE owner=? AND id=?",
                (secrets.token_urlsafe(20), int(time.time()), who, key),
            )
            return
        if action == "favorite":
            db.execute(
                "UPDATE items SET favorite=1-favorite WHERE owner=? AND id=?",
                (who, key),
            )
        else:
            fields = [
                body.get(k) for k in ("title", "username", "site", "tag", "notes")
            ]
            require(
                all(
                    type(v) is str and len(v) <= limit and "\x00" not in v
                    for v, limit in zip(fields, [60, 100, 100, 24, 500], strict=True)
                )
                and fields[0].strip(),
                "Check item fields",
            )
            if key is None:
                key = db.execute(
                    "INSERT INTO items(owner,icon,favorite,password) VALUES(?,'key',0,?)",
                    (who, secrets.token_urlsafe(20)),
                ).lastrowid
            db.execute(
                "UPDATE items SET title=?,username=?,site=?,tag=?,notes=?,updated=? WHERE owner=? AND id=?",
                (*fields, int(time.time()), who, key),
            )
            return {"selected": key}
        return
    require(action in TEAMS[team], "Permission denied")
    head, env, spec, _ = revision(db)
    if action in ("policy", "revoke"):
        args = SimpleNamespace(
            action=action, member=body.get("member"), required=body.get("required")
        )
        require(
            (
                action == "revoke"
                and type(args.member) is str
                and args.member in DEFAULTS
            )
            or (
                action == "policy"
                and type(args.required) is int
                and args.required in (1, 2)
            ),
            "Invalid request",
        )
        manage(db, args, head, env, who)
        if action == "revoke":
            db.execute("DELETE FROM sessions WHERE name=?", (args.member,))
        return
    require(body.get("revision") == head, "Revision changed. Refresh and retry.")
    if action == "edit":
        spec["environments"][env]["preview"] = body.get("fields")
        edit(db, head, who, spec)
    else:
        transition(db, head, who, action)


ACTIONS = {
    "state",
    "check",
    "login",
    "logout",
    "others",
    "end",
    "reveal",
    "favorite",
    "delete",
    "rotate",
    "save",
    "review",
    "submit",
    "approve",
    "request-changes",
    "withdraw",
    "edit",
    "policy",
    "revoke",
}


def request(path, raw, action, body):
    require(action in ACTIONS and type(body) is dict, "Invalid request")
    who = "unknown"
    with transaction(path) as db:
        now = int(time.time())
        try:
            if action == "login":
                raw_new, who = login(db, body, now)
                db.execute("DELETE FROM sessions WHERE verifier=?", (fingerprint(raw),))
                log(db, who, action, "allowed")
                return {}, raw_new
            sid, who, team = session(db, raw, now)
            db.execute("SAVEPOINT change")
            require(
                (action == "state" and "session" not in body)
                or body.get("session") == sid,
                "Session ended",
            )
            if action == "check":
                return {}, None
            if action == "logout":
                db.execute("DELETE FROM sessions WHERE id=?", (sid,))
                log(db, who, action, "allowed")
                return {}, ""
            db.execute("UPDATE sessions SET seen=? WHERE id=?", (now, sid))
            extra = (
                {} if action == "state" else perform(db, action, body, who, team, sid)
            )
            if action != "state":
                subject = (
                    body.get("member")
                    if action == "revoke"
                    else str(body["required"])
                    if action == "policy"
                    else None
                )
                log(db, who, action, "allowed", revision(db)[0], subject)
            if action == "end" and body["id"] == sid:
                return {}, ""
            if action == "reveal":
                return extra, None
            return {**state(db, who, team, sid), **(extra or {})}, None
        except Failure:
            if who != "unknown":
                db.execute("ROLLBACK TO change")
            log(db, who, action, "denied")
            db.commit()
            raise
