"""Public CLI and database checks for generated identities and approval rules."""

import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab.common import Failure
from lab.team import approved, transaction

ROOT = Path(__file__).resolve().parents[1]


class Access(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "team.db"
        self.ids = self.folder / "ids"
        self.n = 0

    def init(self, env="dev"):
        self.env = env
        self.call(
            None,
            "init",
            "--environment",
            env,
            "--directory",
            self.ids,
            "--spec",
            ROOT / "examples/project.json",
        )

    def key(self, name):
        return self.ids / (name + ".kp-id")

    def call(self, name, action, *args, deny=False):
        cmd = [ROOT / "kplo", "team", self.db, action, *args]
        if name:
            cmd.extend(["--credential", self.key(name)])
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2 if deny else 0, result.stderr)
        if deny:
            self.assertFalse(result.stdout)
            return None
        return json.loads(result.stdout)

    def act(self, name, action, deny=False):
        self.n += 1
        args = ["--revision", "1"]
        if action in ("review", "checkout"):
            args.extend(["--out", self.folder / f"copy-{self.n}"])
        return self.call(name, action, *args, deny=deny)

    def vote(self, name):
        self.act(name, "review")
        return self.act(name, "approve")

    def admit(self, name="runner"):
        return approved(self.db, 1, self.env, self.key(name))

    def test_quorum_and_withdrawal(self):
        self.init("staging")
        self.act("alice", "submit")
        self.call("admin", "policy", "--required", "1", deny=True)
        self.assertEqual(self.vote("casey")["status"], "pending")
        self.act("casey", "approve", deny=True)
        with self.assertRaises(Failure):
            self.admit()
        self.assertEqual(self.vote("drew")["status"], "approved")
        self.admit()
        self.act("casey", "withdraw")
        with self.assertRaises(Failure):
            self.admit()
        self.act("casey", "approve", deny=True)
        self.vote("casey")
        self.admit()

    def test_policy_change_invalidates_review(self):
        self.init()
        self.act("alice", "submit")
        self.vote("casey")
        self.admit()
        self.call("admin", "policy", "--required", "2")
        with self.assertRaises(Failure):
            self.admit()
        self.act("casey", "approve", deny=True)
        self.vote("casey")
        self.vote("drew")
        self.admit()

    def test_membership_revocation_and_replacement(self):
        self.init()
        self.act("alice", "submit")
        self.vote("casey")
        self.call("admin", "revoke", "--member", "casey")
        self.act("casey", "checkout", deny=True)
        status = self.call("runner", "status")
        self.assertEqual(status["approvals"], [])
        self.assertEqual(status["status"], "pending")
        with self.assertRaises(Failure):
            self.admit()
        for who in ("casey", "river"):
            self.call(
                "admin",
                "enroll",
                "--member",
                who,
                "--team",
                "reviewers",
                "--directory",
                self.ids,
                deny=who == "casey",
            )
        self.vote("river")
        self.admit()
        self.call("admin", "revoke", "--member", "runner")
        with self.assertRaises(Failure):
            self.admit()
        self.assertTrue(
            any(
                x["member"] == "runner" and x["revoked"]
                for x in self.call("audit", "members")
            )
        )

    def test_inactive_author_blocks_admission(self):
        self.init()
        self.act("alice", "submit")
        self.vote("casey")
        self.call("admin", "revoke", "--member", "alice")
        with self.assertRaises(Failure):
            self.admit()

    def test_boundaries_and_audit(self):
        self.init()
        for name, action in (
            ("admin", "checkout"),
            ("runner", "approve"),
            ("casey", "submit"),
            ("audit", "review"),
            ("alice", "review"),
        ):
            self.act(name, action, deny=True)
        self.call("bob", "audit", deny=True)
        self.call("audit", "revoke", "--member", "alice", deny=True)
        self.call("admin", "revoke", "--member", "admin", deny=True)
        self.act("alice", "submit")
        self.vote("casey")
        with self.assertRaises(Failure):
            self.admit("bob")
        trail = self.call("audit", "audit")
        self.assertEqual([x["sequence"] for x in trail], list(range(1, len(trail) + 1)))
        self.assertEqual(sum(r["result"] == "denied" for r in trail), 9)
        self.assertNotIn("Development", json.dumps(trail))
        for token in self.ids.iterdir():
            self.assertEqual(token.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(token.read_bytes(), self.db.read_bytes())
        with transaction(self.db) as db, self.assertRaises(sqlite3.IntegrityError):
            db.execute("DELETE FROM audit")

    def test_wrong_workspace_and_expiry(self):
        self.init()
        self.act("alice", "submit")
        self.vote("casey")
        with (
            patch("lab.access.time.time", return_value=10**10),
            self.assertRaises(Failure),
        ):
            self.admit()
        old = self.key("runner")
        self.ids = self.folder / "other"
        self.db = self.folder / "other.db"
        self.init()
        with self.assertRaisesRegex(Failure, "credential rejected"):
            approved(self.db, 1, "dev", old)
        self.assertEqual(self.call("audit", "audit")[-1]["actor"], "unknown")

    def test_credential_files_and_name_only_login_refused(self):
        self.init()
        self.call(None, "history", "--actor", "alice", deny=True)
        self.key("alias").symlink_to(self.key("alice"))
        self.call("alias", "history", deny=True)
        self.key("alice").chmod(0o644)
        self.call("alice", "history", deny=True)
        self.key("bob").write_bytes(b"bad")
        self.call("bob", "history", deny=True)
        self.call("missing", "history", deny=True)
