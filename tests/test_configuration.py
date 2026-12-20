"""Contract checks for the publication journal, recovery and broker."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from lab import admin, configuration, custody, worker
from lab.common import CURRENT, Failure


class Configuration(unittest.TestCase):
    def test_lossless_import(self):
        for value in ("", "  =  ", "☁️\n\n", 'quotes " and \\ slash', "x" * 65536):
            record = admin.fixture(value)
            self.assertEqual(configuration.import_record(json.dumps(record)), record)

    def test_unsupported_inputs_do_not_leak_values(self):
        for raw in (
            '{"DEMO_TOKEN":"canary","DEMO_TOKEN":"other"}',
            "canary",
            "[]",
            json.dumps({"unknown": "canary"}),
            json.dumps(admin.fixture("canary\x00")),
            json.dumps(admin.fixture("x" * 65537)),
            json.dumps(admin.fixture(False)),
            json.dumps({**admin.fixture(), "DEMO_TOKEN": "canary"}),
        ):
            with self.assertRaises(Failure) as failure:
                configuration.import_record(raw)
            self.assertNotIn("canary", str(failure.exception))

    def test_preview_names_only(self):
        record = admin.fixture()
        with patch.object(configuration, "api") as api:
            self.assertEqual(configuration.preview(record, json.dumps(record)), [])
            self.assertEqual(
                configuration.preview(
                    record, json.dumps(admin.fixture(record["DEMO_MESSAGE"]))
                ),
                ["DEMO_TOKEN"],
            )
            api.assert_not_called()

    def test_rollback_does_not_restore_retired_token(self):
        old = admin.fixture("before")
        live = admin.fixture("after")
        self.assertEqual(
            configuration.rollback(old, live), {**live, "DEMO_MESSAGE": "before"}
        )

    def test_refuse_drift_and_superseded_revision(self):
        publisher = configuration.Publisher("synthetic")
        old, proposed = admin.fixture(), admin.fixture()

        def version(n=None):
            return (
                {"revision": 1, "values": old}
                if n == 1
                else {"revision": 2, "values": proposed}
            )

        with (
            patch.object(publisher, "version", side_effect=version),
            patch.object(publisher, "current", return_value=admin.fixture()),
            patch.object(configuration, "api") as api,
        ):
            for n in (1, 2):
                with self.assertRaises(Failure):
                    publisher.publish(n)
            api.assert_not_called()

    def test_mismatched_metadata(self):
        with (
            patch.object(
                configuration,
                "api",
                return_value={
                    "data": {"metadata": {"version": 1}, "data": {"revision": 2}}
                },
            ),
            self.assertRaises(Failure),
        ):
            configuration.Publisher("synthetic").version()

    def test_unexpected_policy(self):
        with (
            patch.object(
                worker,
                "api",
                return_value={
                    "auth": {"lease_duration": 60, "policies": ["demo", "extra"]}
                },
            ),
            self.assertRaises(Failure),
        ):
            worker.login({})

    def test_reject_broader_handoff(self):
        envelope = {
            "grant": {"role_id": "x", "secret_id": "x"},
            "expected": "x",
            "root_token": "x",
        }
        with (
            patch("sys.stdin", io.StringIO(json.dumps(envelope))),
            patch.object(worker, "login") as login,
        ):
            with self.assertRaises(Failure):
                worker.run("run")
            login.assert_not_called()


class Audit(unittest.TestCase):
    @staticmethod
    def segment():
        return b"\n".join(
            json.dumps({"type": kind, "request": {"id": str(i), "path": path}}).encode()
            for i, path in enumerate(
                [CURRENT, "auth/approle/login", "auth/token/revoke-accessor"]
            )
            for kind in ("request", "response")
        )

    def test_missing_response(self):
        with self.assertRaises(Failure):
            custody.audit("before", self.segment().rsplit(b"\n", 1)[0])

    def test_reject_disconnected_audit_segments(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(custody, "PRIVATE", Path(directory)),
            redirect_stdout(io.StringIO()),
        ):
            custody.audit("before", self.segment())
            with self.assertRaises(Failure):
                custody.audit("after", self.segment())

    def test_value_marker_is_rejected(self):
        with self.assertRaises(Failure):
            custody.audit("before", b"kp_test_")
