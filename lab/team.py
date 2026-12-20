"""Transactional review of a synthetic environment. Credentials are generated locally."""

import argparse
import copy
import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .access import MINIMUM, TEAMS, active, authorized, bootstrap, log, manage
from .common import Failure, digest, require
from .profiles import ENVIRONMENTS, changes, load, report, validate
from .recovery import write_once


@contextmanager
def transaction(path, create=False):
    require(
        path.parent.stat().st_uid == os.getuid()
        and path.parent.stat().st_mode & 0o077 == 0,
        "use a private workspace directory",
    )
    if create:
        write_once(path, b"")
    require(
        not path.is_symlink()
        and path.is_file()
        and path.stat().st_uid == os.getuid()
        and path.stat().st_mode & 0o077 == 0,
        "private workspace file required",
    )
    try:
        with (
            closing(
                sqlite3.connect(
                    path.resolve().as_uri() + "?mode=rw", uri=True, timeout=5
                )
            ) as db,
            db,
        ):
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN IMMEDIATE")
            yield db
    except sqlite3.Error:
        raise Failure("review database unavailable") from None


def record(db, rev, actor, action):
    db.execute("INSERT INTO events VALUES(?,?,?)", (rev, actor, action))


def save(db, rev, env, spec, actor):
    validate(spec)
    raw = json.dumps(spec, ensure_ascii=False)
    require(len(raw.encode()) <= 131072, "merged fixture too large")
    db.execute(
        "INSERT INTO revisions VALUES(?,?,?,?,?)",
        (rev, env, raw, digest([env, spec]), actor),
    )
    record(db, rev, actor, "draft")


def revision(db, number=None):
    if number is None:
        number = db.execute("SELECT max(id) FROM revisions").fetchone()[0]
    row = db.execute(
        "SELECT env,body,fingerprint,author FROM revisions WHERE id=?", (number,)
    ).fetchone()
    require(row is not None, "unknown revision")
    env, body, fingerprint, author = row
    spec = json.loads(body)
    validate(spec)
    require(digest([env, spec]) == fingerprint, "revision mismatch")
    return number, env, spec, author


def events(db, number):
    return db.execute(
        "SELECT actor,action FROM events WHERE rev=? ORDER BY rowid", (number,)
    ).fetchall()


def editor(db, actor):
    return active(db, actor, "editors") or active(db, actor, "owners")


def edit(db, base, actor, proposal):
    require(editor(db, actor), "editor required")
    head, env, current, _ = revision(db)
    _, _, original, _ = revision(db, base)
    validate(proposal)

    def preview(spec):
        return spec["environments"][env]["preview"]

    allowed = copy.deepcopy(original)
    allowed["environments"][env]["preview"] = preview(proposal)
    require(allowed == proposal, "edit only the selected preview")
    delta = changes(preview(original), preview(current), preview(proposal))
    conflicts = [k for k, state in delta.items() if state == "conflict"]
    require(not conflicts, "conflict on " + ", ".join(conflicts))
    merged = preview(current)
    for key, state in delta.items():
        if state == "remove":
            del merged[key]
        elif state in ("add", "update"):
            merged[key] = preview(proposal)[key]
    require(current != revision(db)[2], "no new edits")
    save(db, head + 1, env, current, actor)
    return head + 1


def decision(db, number):
    _, env, _, author = revision(db, number)
    required = db.execute("SELECT quorum FROM policy WHERE env=?", (env,)).fetchone()[0]
    require(MINIMUM[env] <= required <= 2, "invalid policy")
    reviewed = set()
    votes = set()
    submitted = False
    rejected = False
    for actor, action in events(db, number):
        if action == "submit" and actor == author:
            submitted = True
        elif action == "policy":
            reviewed.clear()
            votes.clear()
        elif action == "request-changes":
            rejected = True
        elif action == "withdraw":
            reviewed.discard(actor)
            votes.discard(actor)
        elif actor != author and active(db, actor, "reviewers"):
            if action == "review":
                reviewed.add(actor)
            elif action == "approve" and actor in reviewed:
                votes.add(actor)
    if not editor(db, author):
        state = "author inactive"
    elif rejected:
        state = "changes requested"
    elif not submitted:
        state = "draft"
    elif len(votes) >= required:
        state = "approved"
    else:
        state = "pending"
    return {
        "status": state,
        "required": required,
        "approvals": sorted(votes),
        "reviewed": sorted(reviewed),
    }


def transition(db, number, actor, action):
    head, env, spec, author = revision(db)
    require(number == head, "stale revision")
    status = decision(db, number)
    state = status["status"]
    if action == "submit":
        require(actor == author and state == "draft", "author and new draft required")
    else:
        require(
            active(db, actor, "reviewers") and actor != author,
            "independent reviewer required",
        )
        if action == "withdraw":
            require(actor in status["approvals"], "no active vote")
        else:
            require(state == "pending", "review is closed")
            require(
                action in ("review", "request-changes", "approve"), "invalid decision"
            )
            require(actor not in status["approvals"], "already approved")
            if action != "review":
                require(actor in status["reviewed"], "review this revision first")
    record(db, head, actor, action)
    preview = report(spec, env)
    if head > 1:
        previous = revision(db, head - 1)[2]["environments"][env]["preview"]
        latest = spec["environments"][env]["preview"]
        preview["since_previous_revision"] = changes(previous, previous, latest)
    return preview


def approved(path, number, environment, credential):
    with (
        transaction(path) as db,
        authorized(db, credential, "admit", number, environment),
    ):
        head, env, spec, _ = revision(db)
        require(
            (number, environment) == (head, env),
            "wrong approval scope or stale revision",
        )
        require(decision(db, head)["status"] == "approved", "approval required")
        return spec


def cli(argv):
    parser = argparse.ArgumentParser(prog="./kplo team")
    parser.add_argument("database", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--environment", required=True, choices=ENVIRONMENTS)
    init.add_argument("--spec", required=True, type=Path)
    init.add_argument("--directory", required=True, type=Path)
    for action in (
        "history",
        "status",
        "audit",
        "members",
        "enroll",
        "revoke",
        "policy",
        "checkout",
        "edit",
        "submit",
        "review",
        "request-changes",
        "approve",
        "withdraw",
    ):
        cmd = sub.add_parser(action)
        cmd.add_argument("--credential", type=Path, required=True)
        if action in ("enroll", "revoke"):
            cmd.add_argument("--member", required=True)
        if action == "enroll":
            cmd.add_argument(
                "--team", required=True, choices=sorted(set(TEAMS) - {"admins"})
            )
            cmd.add_argument("--directory", required=True, type=Path)
        if action == "policy":
            cmd.add_argument("--required", choices=(1, 2), type=int, required=True)
        if action in (
            "checkout",
            "edit",
            "submit",
            "review",
            "request-changes",
            "approve",
            "withdraw",
        ):
            cmd.add_argument("--revision", type=int, required=True)
        if action in ("checkout", "review"):
            cmd.add_argument("--out", type=Path, required=True)
        if action == "edit":
            cmd.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args(argv)
    action = args.action
    if action == "init":
        proposal = load(args.spec)
        with transaction(args.database, True) as db:
            db.execute(
                "CREATE TABLE revisions(id INTEGER PRIMARY KEY,env TEXT,body TEXT,fingerprint TEXT,author TEXT)"
            )
            db.execute("CREATE TABLE events(rev INTEGER,actor TEXT,action TEXT)")
            bootstrap(db, args.environment, args.directory)
            save(db, 1, args.environment, proposal, "alice")
            log(db, "bootstrap", "init", "allowed", 1, args.environment)
            print(
                json.dumps(
                    {"revision": 1, "environment": args.environment, "status": "draft"}
                )
            )
        return
    number = getattr(args, "revision", None)
    require(number is None or 0 < number < 2**63, "invalid revision")
    subject = None
    if action in ("enroll", "revoke"):
        require(
            re.fullmatch("[a-z][a-z0-9_]{1,23}", args.member),
            "invalid synthetic member",
        )
        subject = args.member + ("/" + args.team if action == "enroll" else "")
    if action == "policy":
        subject = str(args.required)
    with (
        transaction(args.database) as db,
        authorized(db, args.credential, action, number, subject) as actor,
    ):
        head, env, _, _ = revision(db)
        if action in ("members", "enroll", "policy", "revoke", "audit"):
            print(json.dumps(manage(db, args, head, env, actor), indent=2))
            return
        if action == "status":
            print(
                json.dumps({"revision": head, "environment": env, **decision(db, head)})
            )
            return
        if action == "history":
            print(
                json.dumps(
                    [
                        {"revision": n, "environment": e, "actor": a, "event": s}
                        for n, e, a, s in db.execute(
                            "SELECT rev,env,actor,action FROM events JOIN revisions ON id=rev ORDER BY events.rowid"
                        )
                    ],
                    indent=2,
                )
            )
            return
        result = {}
        if action == "edit":
            head = edit(db, number, actor, load(args.spec))
            log(db, actor, "draft", "allowed", head)
        elif action == "checkout":
            head = number
        else:
            preview = transition(db, number, actor, action)
            if action == "review":
                result["plan"] = preview
        if action in ("checkout", "review"):
            write_once(
                args.out,
                (json.dumps(revision(db, head)[2], ensure_ascii=False) + "\n").encode(),
            )
        print(
            json.dumps(
                {"revision": head, "environment": env, **decision(db, head), **result}
            )
        )
