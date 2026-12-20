"""Private, per-drill storage. Keys never share the encrypted archive directory."""

import hashlib
import json
import os
from pathlib import Path

from .common import require

PARTS = ("raft", "ledger", "audit", "vault")


def write_once(path, data):
    with path.open("xb") as file:
        os.fchmod(file.fileno(), 0o600)
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class RecoverySet:
    def __init__(self, storage, keys, environment, run_id):
        self.storage = Path(storage)
        self.keys = Path(keys)
        self.scope = {"environment": environment, "run": run_id, "version": 1}
        require(
            self.storage.resolve() != self.keys.resolve(), "separate storage required"
        )

    def save(self, name, encrypted, recipient):
        require(name in PARTS and encrypted and recipient, "invalid recovery part")
        write_once(self.storage / name, encrypted)
        write_once(self.keys / name, recipient)

    def _read(self):
        return {
            name: ((self.storage / name).read_bytes(), (self.keys / name).read_bytes())
            for name in PARTS
        }

    def manifest(self, records):
        parts = {
            name: [hashlib.sha256(data).hexdigest() for data in pair]
            for name, pair in records.items()
        }
        return {**self.scope, "parts": parts}

    def commit(self):
        # Trust anchor lives with the independent keys, outside backup storage.
        write_once(
            self.keys / "receipt",
            json.dumps(self.manifest(self._read()), sort_keys=True).encode(),
        )

    def load(self):
        receipt = json.loads((self.keys / "receipt").read_bytes())
        records = self._read()
        require(receipt == self.manifest(records), "recovery set mismatch")
        return records
