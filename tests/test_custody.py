"""Offline checks for independent unlock grants and verification limits."""

import contextlib
import io
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import personal
from lab.factor import Custodian, totp


class CustodyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        field = patch.object(personal, "BASE", self.base)
        field.start()
        self.addCleanup(field.stop)

    def issue(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            personal.issue("alice")
        return out.getvalue().strip()

    def test_one_use_and_owner_scope(self):
        grant = self.issue()
        self.assertNotIn(grant, (self.base / "alice.grant").read_text())
        self.assertFalse(personal.consume("bob", grant))
        self.assertTrue(personal.consume("alice", grant))
        self.assertFalse(personal.consume("alice", grant))

    def test_expired_or_replaced(self):
        first = self.issue()
        second = self.issue()
        self.assertFalse(personal.consume("alice", first))
        self.assertFalse(personal.consume("alice", second))
        current = self.issue()
        with patch("lab.personal.time.time", return_value=time.time() + 91):
            self.assertFalse(personal.consume("alice", current))

    def test_verification_limits_are_independent(self):
        seed = secrets.token_bytes(20)
        (self.base / "alice").write_bytes(seed)
        guard = Custodian(self.base)
        for _ in range(5):
            self.assertFalse(guard.verify("alice", "bad")["ok"])
        self.assertFalse(guard.verify("alice", totp(seed, time.time()))["ok"])
        with patch("lab.factor.time.time", return_value=time.time() + 61):
            self.assertTrue(guard.verify("alice", totp(seed, time.time()))["ok"])

    def test_locked_session_has_no_item_fallback(self):
        for action in ("reveal", "sync", "rotate", "save", "delete", "favorite"):
            reply = personal.handle("alice", action, "unbound", {})
            self.assertEqual(reply, {"ok": False, "locked": True})
