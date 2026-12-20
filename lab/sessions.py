"""Ephemeral browser identities. Only the server holds the session database."""

import hashlib
import hmac
import secrets
import time
from pathlib import Path
from types import SimpleNamespace

from .access import DEFAULTS, TEAMS, active, log, manage
from .channel import call
from .common import Failure, require
from .profiles import resolve
from .recovery import write_once
from .team import cli, decision, edit, revision, transaction, transition

ROOT = Path(__file__).resolve().parents[1]
IDLE = 300
LIFETIME = 1800
PERSONAL = {"unlock", "lock", "sync", "reveal", "favorite", "save", "rotate", "delete"}


def verify(user, code):
    try:
        return call("factor", user=user, code=code).get("ok") is True
    except (OSError, ValueError, KeyError):
        return False


def close_client(user, sid):
    try:
        call("personal", user=user, action="lock", sid=sid, body={})
    except (OSError, ValueError, KeyError):
        pass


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
    (folder / "passwords").mkdir(mode=0o700)
    with transaction(dbpath) as db:
        db.execute(
            "CREATE TABLE login(name TEXT PRIMARY KEY,salt BLOB,password BLOB,failures INTEGER,until INTEGER)"
        )
        db.execute(
            "CREATE TABLE sessions(id TEXT PRIMARY KEY,verifier BLOB UNIQUE,name TEXT,started INTEGER,seen INTEGER)"
        )
        for name in DEFAULTS:
            password = secrets.token_urlsafe(16)
            salt = secrets.token_bytes(16)
            db.execute(
                "INSERT INTO login VALUES(?,?,?,0,0)",
                (name, salt, derive(password, salt)),
            )
            write_once(folder / "passwords" / name, password.encode())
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
        "SELECT salt,password,failures,until FROM login WHERE name=?", (name,)
    ).fetchone()
    salt, expected, fails, until = row or (bytes(16), bytes(32), 0, 0)
    require(now >= until, "Sign-in failed")
    correct = hmac.compare_digest(derive(password, salt), expected)
    if not (
        row and correct and active(db, name, DEFAULTS[name]) and verify(name, code)
    ):
        db.execute(
            "UPDATE login SET failures=?,until=? WHERE name=?",
            ((fails + 1) % 5, now + 60 if fails == 4 else 0, name),
        )
        raise Failure("Sign-in failed")
    db.execute("UPDATE login SET failures=0,until=0 WHERE name=?", (name,))
    raw = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?,?,?)",
        (secrets.token_hex(8), fingerprint(raw), name, now, now),
    )
    return raw, name


def session(db, raw, now):
    for old, user in db.execute(
        "SELECT id,name FROM sessions WHERE seen<=? OR started<=?",
        (now - IDLE, now - LIFETIME),
    ):
        close_client(user, old)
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
        close_client(who, body["id"])
        return
    if action == "others":
        for (other,) in db.execute(
            "SELECT id FROM sessions WHERE name=? AND id!=?", (who, sid)
        ):
            close_client(who, other)
        db.execute("DELETE FROM sessions WHERE name=? AND id!=?", (who, sid))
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
            for (other,) in db.execute(
                "SELECT id FROM sessions WHERE name=?", (args.member,)
            ):
                close_client(args.member, other)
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
    *PERSONAL,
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
    if action in PERSONAL:
        return personal_request(path, raw, action, body), None
    who = "unknown"
    with transaction(path) as db:
        now = int(time.time())
        try:
            if action == "login":
                raw_new, who = login(db, body, now)
                for old, user in db.execute(
                    "SELECT id,name FROM sessions WHERE verifier=?", (fingerprint(raw),)
                ):
                    close_client(user, old)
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
                close_client(who, sid)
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
            return {**state(db, who, team, sid), **(extra or {})}, None
        except Failure:
            if who != "unknown":
                db.execute("ROLLBACK TO change")
            log(db, who, action, "denied")
            db.commit()
            raise


def personal_request(path, raw, action, body):
    # Never hold a SQLite write lock across registration or synchronization.
    with transaction(path) as db:
        sid, who, _ = session(db, raw, int(time.time()))
        require(body.get("session") == sid, "Session ended")
        db.execute("UPDATE sessions SET seen=? WHERE id=?", (int(time.time()), sid))
    try:
        result = call(
            "personal",
            user=who,
            sid=sid,
            action=action,
            body={k: v for k, v in body.items() if k != "session"},
        )
    except (OSError, ValueError, KeyError):
        result = {"ok": False, "locked": True}
    with transaction(path) as db:
        try:
            require(
                session(db, raw, int(time.time()))[:2] == (sid, who), "Session ended"
            )
        except Failure:
            close_client(who, sid)
            raise
        log(db, who, "vault-" + action, "allowed" if result.get("ok") else "denied")
    require(
        result.get("ok"),
        "Vault locked" if result.get("locked") else "Vault request failed",
    )
    return result
