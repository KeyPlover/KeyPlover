"""Exercise the workspace passkey policy without a real authenticator."""

import secrets
import sqlite3
import time
import unittest
from importlib.util import find_spec

from lab import access, sessions
from lab.common import Failure


@unittest.skipUnless(find_spec("fido2"), "Studio container dependency")
class PasskeyPolicy(unittest.TestCase):
    def setUp(self):
        from studio import passkeys

        self.pk = passkeys
        self.db = db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        access.schema(db, "dev")
        sessions.schema(db)
        passkeys.setup(db)
        passkeys.setup(db)
        self.now = int(time.time())
        self.password = secrets.token_urlsafe(24)
        salt = secrets.token_bytes(16)
        db.execute("INSERT INTO members VALUES('tester','owners',NULL,NULL,0)")
        db.execute(
            "INSERT INTO login VALUES('tester',?,?,0,0)",
            (salt, sessions.derive(self.password, salt)),
        )
        self.raw = sessions.start_session(db, "tester", self.now, "")
        self.sid = sessions.session(db, self.raw, self.now)[0]

    def request(self, action, **fields):
        return self.pk.ceremony(
            self.db,
            "https://app.kp.test",
            self.raw,
            "passkey-" + action,
            dict(session=self.sid, password=self.password, label="Test", **fields),
            self.now,
        )[0]

    def test_discovery_and_single_use(self):
        login = self.request("login")
        self.assertEqual(login["publicKey"]["userVerification"], "required")
        self.assertFalse(login["publicKey"].get("allowCredentials"))
        with self.assertRaises(Failure):
            self.request("finish", ticket=login["ticket"], credential={})
        self.assertFalse(self.db.execute("SELECT 1 FROM challenges").fetchone())

    def test_only_recent_password_sessions_can_enroll(self):
        selection = self.request("add")["publicKey"]["authenticatorSelection"]
        self.assertEqual(selection["residentKey"], "required")
        self.assertEqual(selection["userVerification"], "required")
        self.db.execute("UPDATE sessions SET key_slot='pk-test'")
        with self.assertRaises(Failure):
            self.request("add")
        self.db.execute("UPDATE sessions SET key_slot=NULL,started=started-301")
        with self.assertRaises(Failure):
            self.request("add")

    def test_password_reset_and_revocation_retire_credentials(self):
        for sql in (
            "UPDATE login SET password=randomblob(32)",
            "UPDATE members SET revoked=1",
        ):
            self.db.execute(
                "INSERT INTO passkeys VALUES(randomblob(16),'tester',randomblob(32),X'01',0,1,'pk-test','Test',0)"
            )
            self.db.execute(sql)
            self.assertEqual(self.pk.inventory(self.db, "tester"), [])

    def test_reminders_are_scoped_to_account_and_session(self):
        show = self.pk.guide_available
        dismiss = self.pk.dismiss_guide
        self.assertTrue(show(self.db, "tester", self.sid))
        with self.assertRaises(Failure):
            dismiss(self.db, "tester", self.sid, "false")
        dismiss(self.db, "tester", self.sid, False)
        self.assertFalse(show(self.db, "tester", self.sid))
        self.assertTrue(show(self.db, "tester", "next"))
        self.db.execute("DELETE FROM sessions")
        self.assertFalse(self.db.execute("SELECT 1 FROM guide_seen").fetchone())
        dismiss(self.db, "tester", "next", True)
        self.assertFalse(show(self.db, "tester", "later"))
        self.assertTrue(show(self.db, "other", "different"))
