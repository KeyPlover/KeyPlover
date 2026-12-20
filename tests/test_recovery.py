"""Recovery must stop before creating workload access on inconsistent input."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import admin
from lab.common import CURRENT, Failure
from lab.recovery import PARTS, RecoverySet


class ArtifactChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.storage = Path(temp.name) / "archive"
        self.keys = Path(temp.name) / "escrow"
        self.storage.mkdir()
        self.keys.mkdir()
        self.bundle = RecoverySet(self.storage, self.keys, "dev", "one")
        for name in PARTS:
            self.bundle.save(
                name, b"encrypted-" + name.encode(), b"recipient-" + name.encode()
            )
        self.bundle.commit()

    def test_complete_set_readable_by_a_fresh_process(self):
        copy = RecoverySet(self.storage, self.keys, "dev", "one")
        self.assertEqual(set(copy.load()), set(PARTS))

    def test_wrong_environment_or_stale_run(self):
        for env, run in (("dev", "old"), ("staging", "one")):
            with self.assertRaises(Failure):
                RecoverySet(self.storage, self.keys, env, run).load()

    def test_no_overwrites(self):
        with self.assertRaises(FileExistsError):
            self.bundle.save("raft", b"new", b"other")
        self.bundle.load()

    def test_storage_and_keys_must_differ(self):
        with self.assertRaises(Failure):
            RecoverySet(self.storage, self.storage, "dev", "one")

    def test_missing_ledger(self):
        (self.storage / "ledger").unlink()
        with self.assertRaises(FileNotFoundError):
            self.bundle.load()

    def test_replaced_audit_record(self):
        (self.storage / "audit").write_bytes(b"other")
        with self.assertRaises(Failure):
            self.bundle.load()

    def test_wrong_recipient(self):
        (self.keys / "raft").write_bytes((self.keys / "vault").read_bytes())
        with self.assertRaises(Failure):
            self.bundle.load()

    def test_uncommitted_export(self):
        (self.keys / "receipt").unlink()
        with self.assertRaises(FileNotFoundError):
            self.bundle.load()

    def test_incomplete_replay_state(self):
        with patch.object(admin, "PRIVATE", self.storage), self.assertRaises(Failure):
            admin.load_ledger(
                {"format": 1, "path": CURRENT, "base": 3, "head": 4, "state": {}}
            )
        self.assertFalse((self.storage / "bootstrap").exists())
