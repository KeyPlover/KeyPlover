"""Transactional review of a synthetic environment. Actors are local test roles."""

import argparse
import copy
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .common import Failure, digest, require
from .profiles import ENVIRONMENTS, changes, load, report, validate
from .recovery import write_once

EDITORS = ("alice", "bob")
REVIEWERS = ("casey", "drew")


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


def edit(db, base, actor, proposal):
    require(actor in EDITORS, "editor required")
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


def transition(db, number, actor, action):
    head, env, spec, author = revision(db)
    require(number == head, "stale revision")
    history = events(db, head)
    state = history[-1][1]
    if action == "submit":
        require(actor == author and state == "draft", "author and new draft required")
    else:
        require(actor in REVIEWERS and actor != author, "independent reviewer required")
        require(state in ("submit", "review"), "review is closed")
        require(action in ("review", "request-changes", "approve"), "invalid decision")
        if action != "review":
            require((actor, "review") in history, "review this revision first")
    record(db, head, actor, action)
    preview = report(spec, env)
    if head > 1:
        previous = revision(db, head - 1)[2]["environments"][env]["preview"]
        latest = spec["environments"][env]["preview"]
        preview["since_previous_revision"] = changes(previous, previous, latest)
    return preview


def approved(path, number, environment):
    with transaction(path) as db:
        head, env, spec, author = revision(db)
        require(
            (number, environment) == (head, env),
            "wrong approval scope or stale revision",
        )
        history = events(db, head)
        who, status = history[-1]
        require(
            status == "approve"
            and who in REVIEWERS
            and who != author
            and (who, "review") in history
            and (author, "submit") in history,
            "approval required",
        )
        return spec


def cli(argv):
    parser = argparse.ArgumentParser(prog="./kplo team")
    parser.add_argument("database", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--environment", required=True, choices=ENVIRONMENTS)
    init.add_argument("--spec", required=True, type=Path)
    sub.add_parser("history")
    for action in (
        "checkout",
        "edit",
        "submit",
        "review",
        "request-changes",
        "approve",
    ):
        cmd = sub.add_parser(action)
        cmd.add_argument("--revision", type=int, required=True)
        if action in ("checkout", "review"):
            cmd.add_argument("--out", type=Path, required=True)
        if action == "edit":
            cmd.add_argument("--spec", type=Path, required=True)
        if action != "checkout":
            cmd.add_argument("--actor", required=True, choices=EDITORS + REVIEWERS)
    args = parser.parse_args(argv)
    action = args.action
    proposal = load(args.spec) if action in ("init", "edit") else None
    with transaction(args.database, action == "init") as db:
        if action == "init":
            db.execute(
                "CREATE TABLE revisions(id INTEGER PRIMARY KEY,env TEXT,body TEXT,fingerprint TEXT,author TEXT)"
            )
            db.execute("CREATE TABLE events(rev INTEGER,actor TEXT,action TEXT)")
            save(db, 1, args.environment, proposal, "alice")
        elif action == "edit":
            edit(db, args.revision, args.actor, proposal)
        elif action == "history":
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
        elif action != "checkout":
            preview = transition(db, args.revision, args.actor, action)
            if action == "review":
                print(json.dumps(preview, indent=2))
        n, env, spec, _ = revision(db, args.revision if action == "checkout" else None)
        if action in ("checkout", "review"):
            write_once(
                args.out,
                (json.dumps(spec, ensure_ascii=False) + "\n").encode(),
            )
        print(
            json.dumps(
                {"revision": n, "environment": env, "status": events(db, n)[-1][1]}
            )
        )
