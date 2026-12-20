"""Private, workspace-local synthetic identities and authorization decisions."""

import hashlib
import os
import re
import secrets
import stat
import time
from contextlib import contextmanager

from .common import Failure, require
from .recovery import write_once

TEAMS = {
    "admins": {"members", "enroll", "revoke", "policy", "audit"},
    "editors": {"checkout", "edit", "submit", "history"},
    "reviewers": {
        "checkout",
        "review",
        "approve",
        "request-changes",
        "withdraw",
        "history",
    },
    "operators": {"admit", "history"},
    "auditors": {"history", "audit", "members"},
}
for permissions in TEAMS.values():
    permissions.add("status")

DEFAULTS = {
    "admin": "admins",
    "alice": "editors",
    "bob": "editors",
    "casey": "reviewers",
    "drew": "reviewers",
    "runner": "operators",
    "audit": "auditors",
}
MINIMUM = {"dev": 1, "staging": 2}


def log(db, actor, action, result, number=None, subject=None):
    db.execute(
        "INSERT INTO audit(at,actor,action,result,revision,subject) VALUES(?,?,?,?,?,?)",
        (int(time.time()), actor, action, result, number, subject),
    )


def enroll(db, name, team, directory):
    require(
        re.fullmatch("[a-z][a-z0-9_]{1,23}", name)
        and name not in {"unknown", "bootstrap"}
        and team in TEAMS,
        "invalid synthetic member",
    )
    require(
        not db.execute("SELECT 1 FROM members WHERE name=?", (name,)).fetchone(),
        "identity already used",
    )
    require(
        directory.is_dir()
        and not directory.is_symlink()
        and directory.stat().st_uid == os.getuid()
        and directory.stat().st_mode & 0o077 == 0,
        "private credential directory required",
    )
    token = secrets.token_bytes(32)
    db.execute(
        "INSERT INTO members VALUES(?,?,?,?,0)",
        (name, team, hashlib.sha256(token).digest(), int(time.time()) + 3600),
    )
    write_once(directory / (name + ".kp-id"), token)


def schema(db, env):
    db.execute(
        "CREATE TABLE members(name TEXT PRIMARY KEY,team TEXT,verifier BLOB UNIQUE,expires INTEGER,revoked INTEGER)"
    )
    db.execute("CREATE TABLE policy(env TEXT,quorum INTEGER)")
    db.execute("INSERT INTO policy VALUES(?,?)", (env, MINIMUM[env]))
    db.execute(
        "CREATE TABLE audit(seq INTEGER PRIMARY KEY,at INTEGER,actor TEXT,action TEXT,result TEXT,revision INTEGER,subject TEXT)"
    )
    for op in ("UPDATE", "DELETE"):
        db.execute(
            f"CREATE TRIGGER audit_no_{op} BEFORE {op} ON audit BEGIN SELECT RAISE(ABORT,'append only'); END"
        )


def bootstrap(db, env, directory):
    directory.mkdir(mode=0o700)
    schema(db, env)
    for name, team in DEFAULTS.items():
        enroll(db, name, team, directory)
        log(db, "bootstrap", "enroll", "allowed", 1, name + "/" + team)
    log(db, "bootstrap", "policy", "allowed", 1, str(MINIMUM[env]))


def account_name(value):
    """Match mixed-case browser input to the existing ASCII account namespace."""
    if not isinstance(value, str):
        return value
    name = value.strip()
    return name.lower() if name.isascii() else name


def member_team(db, name):
    row = db.execute("SELECT team FROM members WHERE name=?", (name,)).fetchone()
    return row[0] if row else None


def active(db, name, team):
    return (
        db.execute(
            "SELECT 1 FROM members WHERE name=? AND team=? AND revoked=0 AND (expires IS NULL OR expires>?)",
            (name, team, int(time.time())),
        ).fetchone()
        is not None
    )


def identify(db, path):
    try:
        with os.fdopen(
            os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as f:
            info = os.fstat(f.fileno())
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid()
                and info.st_mode & 0o077 == 0
                and info.st_size == 32,
                "credential rejected",
            )
            verifier = hashlib.sha256(f.read(33)).digest()
    except OSError:
        raise Failure("credential rejected") from None
    row = db.execute(
        "SELECT name,team FROM members WHERE verifier=?", (verifier,)
    ).fetchone()
    require(row is not None, "credential rejected")
    return row


@contextmanager
def authorized(db, path, action, number=None, subject=None):
    """Rollback a denied operation while committing its value-free audit entry."""
    actor = "unknown"
    db.execute("SAVEPOINT request")
    try:
        actor, team = identify(db, path)
        require(active(db, actor, team), "credential rejected")
        require(action in TEAMS.get(team, set()), "permission denied")
        yield actor
    except (Failure, OSError):
        db.execute("ROLLBACK TO request")
        db.execute("RELEASE request")
        log(db, actor, action, "denied", number, subject)
        db.commit()
        raise
    else:
        db.execute("RELEASE request")
        log(db, actor, action, "allowed", number, subject)


def manage(db, args, head, env, actor):
    if args.action == "enroll":
        enroll(db, args.member, args.team, args.directory)
    elif args.action == "revoke":
        row = db.execute(
            "UPDATE members SET revoked=1 WHERE name=? AND revoked=0 AND team NOT IN ('admins','owners')",
            (args.member,),
        )
        require(row.rowcount == 1, "member unavailable")
    elif args.action == "policy":
        require(MINIMUM[env] <= args.required <= 2, "below environment minimum")
        require(
            db.execute(
                "UPDATE policy SET quorum=? WHERE quorum!=?",
                (args.required, args.required),
            ).rowcount
            == 1,
            "unchanged policy",
        )
        db.execute("INSERT INTO events VALUES(?,?,?)", (head, actor, "policy"))
    elif args.action == "members":
        return [
            dict(zip(("member", "team", "expires", "revoked"), row, strict=True))
            for row in db.execute(
                "SELECT name,team,expires,revoked FROM members ORDER BY name"
            )
        ]
    elif args.action == "audit":
        return [
            dict(
                zip(
                    (
                        "sequence",
                        "utc_seconds",
                        "actor",
                        "action",
                        "result",
                        "revision",
                        "subject",
                    ),
                    row,
                    strict=True,
                )
            )
            for row in db.execute("SELECT * FROM audit ORDER BY seq")
        ]
    return {"status": "ok"}
