"""Offline recovery fixture. Use OpenSSL CMS with authenticated encryption."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .common import CURRENT, PRIVATE, entry, require

KEY = str(PRIVATE / "key.pem")
CERT = str(PRIVATE / "cert.pem")


def openssl(*args, data=None):
    return subprocess.run(
        ["openssl", *args], input=data, capture_output=True, timeout=20, check=False
    )


def decrypt(data):
    return openssl(
        "cms",
        "-decrypt",
        "-binary",
        "-inform",
        "DER",
        "-recip",
        CERT,
        "-inkey",
        KEY,
        data=data,
    )


def audit(phase, raw):
    require(b"kp_test_" not in raw, "audit marker leak")
    records = [json.loads(line) for line in raw.splitlines()]
    pairs = {}
    for record in records:
        request = record["request"]
        pairs.setdefault((request["id"], request["path"]), set()).add(record["type"])
    complete = {
        path for (_, path), types in pairs.items() if {"request", "response"} <= types
    }
    required = {CURRENT, "auth/approle/login", "auth/token/revoke-accessor"}
    require(required <= complete, "incomplete audit segment")
    (PRIVATE / phase).write_bytes(raw)
    if phase == "before":
        sys.stdout.write(hashlib.sha256(raw).hexdigest())
    else:
        source = (PRIVATE / "before").read_bytes()
        marker = hashlib.sha256(source).hexdigest()
        require("current/checkpoints/" + marker in complete, "audit checkpoint missing")


def run(action):
    if action == "save":
        key = openssl(
            "req",
            "-x509",
            "-newkey",
            "rsa:3072",
            "-nodes",
            "-subj",
            "/CN=synthetic",
            "-days",
            "1",
            "-keyout",
            KEY,
            "-out",
            CERT,
        )
        require(key.returncode == 0, "key generation failed")
        result = openssl(
            "cms",
            "-encrypt",
            "-aes-256-gcm",
            "-binary",
            "-outform",
            "DER",
            CERT,
            data=sys.stdin.buffer.read(),
        )
        require(result.returncode == 0, "archive encryption failed")
        sys.stdout.buffer.write(result.stdout)
    elif action == "export-key":
        sys.stdout.write(json.dumps([Path(KEY).read_text(), Path(CERT).read_text()]))
    elif action == "load-key":
        key, cert = json.load(sys.stdin)
        Path(KEY).write_text(key)
        Path(CERT).write_text(cert)
    elif action == "open":
        archive = sys.stdin.buffer.read()
        require(decrypt(archive[:-16]).returncode != 0, "truncated archive accepted")
        restored = decrypt(archive)
        require(restored.returncode == 0, "archive authentication failed")
        sys.stdout.buffer.write(restored.stdout)
    elif action in ("before", "after"):
        audit(action, sys.stdin.buffer.read())
    else:
        raise ValueError


if __name__ == "__main__":
    entry(run)
