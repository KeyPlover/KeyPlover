"""Offline checks for independent verification limits."""

import secrets
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lab.factor import Custodian, totp


class CustodyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_verification_limits_are_independent(self):
        seed = secrets.token_bytes(20)
        (self.base / "alice").write_bytes(seed)
        guard = Custodian(self.base)
        for _ in range(5):
            self.assertFalse(guard.verify("alice", "bad")["ok"])
        self.assertFalse(guard.verify("alice", totp(seed, time.time()))["ok"])
        with patch("lab.factor.time.time", return_value=time.time() + 61):
            self.assertTrue(guard.verify("alice", totp(seed, time.time()))["ok"])
