"""Access checks use generated credentials in disposable SQLite workspaces."""

import base64
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab.common import Failure
from lab.sessions import IDLE, LIFETIME, initialize, request, totp
from lab.team import transaction


class Sessions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            cls.db = initialize(cls.folder)

    def setUp(self):
        with transaction(self.db) as db:
            db.execute("DELETE FROM sessions")
            db.execute("UPDATE members SET revoked=0,expires=2000000000")
            db.execute("UPDATE login SET used=-1,failures=0,until=0")
        self.clock = patch("lab.sessions.time.time", return_value=1500000000).start()
        self.addCleanup(patch.stopall)

    def credentials(self, name):
        return {
            "name": name,
            "password": (self.folder / "passwords" / name).read_text(),
            "code": totp(
                base64.b32decode((self.folder / "authenticators" / name).read_bytes()),
                self.clock.return_value,
            ),
        }

    def signin(self, name="alice"):
        raw = request(self.db, "", "login", self.credentials(name))[1]
        info = request(self.db, raw, "state", {})[0]
        return raw, info

    def send(self, user, action, **kw):
        raw, info = user
        return request(self.db, raw, action, {"session": info["sid"], **kw})[0]

    def test_authenticator_standard_vector(self):
        self.assertEqual(totp(b"12345678901234567890", 59), "287082")

    def test_both_factors_and_replay(self):
        args = self.credentials("alice")
        for bad in [
            dict(args, password="synthetic-wrong"),
            dict(args, code="invalid"),
            dict(args, name="bob"),
        ]:
            with self.assertRaises(Failure):
                request(self.db, "", "login", bad)
        self.signin()
        with self.assertRaises(Failure):
            self.signin()

    def test_backoff(self):
        for _ in range(5):
            with self.assertRaises(Failure):
                request(
                    self.db, "", "login", {**self.credentials("alice"), "code": "bad"}
                )
        with self.assertRaises(Failure):
            self.signin()
        self.clock.return_value += 61
        self.signin()

    def test_isolated_rows_and_roles(self):
        a, b = self.signin(), self.signin("admin")
        key = a[1]["items"][0]["id"]
        self.assertNotIn("password", a[1]["items"][0])
        self.assertNotIn("audit", a[1])
        self.assertNotIn("fields", b[1]["project"])
        self.assertTrue(self.send(a, "reveal", id=key)["password"])
        for action in ("reveal", "favorite", "save", "delete", "rotate"):
            with self.assertRaises(Failure):
                self.send(b, action, id=key)
        with self.assertRaises(Failure):
            self.send(a, "revoke", member="admin")
        with self.assertRaises(Failure):
            self.send(a, "end", id=b[1]["sid"])
        with self.assertRaises(Failure):
            self.send(b, "state", session=a[1]["sid"])
        self.send(b, "check")

    def test_independent_logout_and_remote_termination(self):
        a = self.signin()
        self.clock.return_value += 30
        b = self.signin()
        self.assertEqual(len(b[1]["sessions"]), 2)
        self.send(a, "end", id=b[1]["sid"])
        with self.assertRaises(Failure):
            self.send(b, "state")
        self.send(a, "logout")
        with self.assertRaises(Failure):
            self.send(a, "state")

    def test_revoke_all_sessions(self):
        a = self.signin()
        self.clock.return_value += 30
        b = self.signin()
        self.send(b, "others")
        with self.assertRaises(Failure):
            self.send(a, "state")
        self.clock.return_value += 30
        c = self.signin()
        self.send(self.signin("admin"), "revoke", member="alice")
        for user in [b, c]:
            with self.assertRaises(Failure):
                self.send(user, "check")
        self.clock.return_value += 30
        with self.assertRaises(Failure):
            self.signin()

    def test_idle_checks_do_not_renew(self):
        a = self.signin()
        self.clock.return_value += IDLE - 1
        self.send(a, "check")
        self.clock.return_value += 1
        with self.assertRaises(Failure):
            self.send(a, "check")

    def test_absolute_limit(self):
        a = self.signin()
        for _ in range(LIFETIME // 60 - 1):
            self.clock.return_value += 60
            self.send(a, "state")
        self.clock.return_value += 60
        with self.assertRaises(Failure):
            self.send(a, "state")
