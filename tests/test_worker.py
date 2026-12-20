"""Denials must stop the launch, including failures before the child starts."""

import subprocess
import unittest
from unittest.mock import patch

from lab import worker


class Contract(unittest.TestCase):
    def setUp(self):
        self.api = patch.object(worker, "api").start()
        self.process = patch.object(worker.subprocess, "run").start()
        self.addCleanup(patch.stopall)

    def test_existing_server_is_never_bootstrapped(self):
        self.api.return_value = {"initialized": True}
        with self.assertRaises(worker.Failure):
            worker.setup()
        self.api.assert_called_once_with("sys/init")

    def test_malformed_record_never_runs(self):
        for record in (
            {},
            {"PATH": "x", **worker.fixture()},
            {**worker.fixture(), "DEMO_TOKEN": None},
            {**worker.fixture(), "DEMO_MESSAGE": "a\x00b"},
        ):
            self.api.return_value = {"data": record}
            with self.assertRaises(worker.Failure):
                worker.launch("synthetic", "")
        self.process.assert_not_called()

    def test_no_retry_or_cached_launch(self):
        self.api.side_effect = worker.Failure("unexpected HTTP status 403")
        worker.blocked("synthetic", 403)
        self.api.assert_called_once_with(worker.CURRENT, token="synthetic")
        self.process.assert_not_called()

    def test_sealed_is_not_a_permission_denial(self):
        self.api.side_effect = worker.Failure("unexpected HTTP status 503")
        with self.assertRaises(worker.Failure):
            worker.blocked("synthetic", 403)
        self.process.assert_not_called()

    def test_no_parent_environment_or_secret_arguments(self):
        data = worker.fixture()
        self.api.return_value = {"data": data}
        expected = worker.digest(data)
        self.process.return_value = subprocess.CompletedProcess(
            [], 0, expected.encode(), b""
        )
        worker.launch("synthetic", expected)
        args, kwargs = self.process.call_args
        self.assertEqual(kwargs["env"], data)
        self.assertEqual(kwargs["user"], 65534)
        self.assertNotIn(data["DEMO_TOKEN"], str(args))

    def test_diagnostics_do_not_repeat_child_output(self):
        self.api.return_value = {"data": worker.fixture()}
        self.process.return_value = subprocess.CompletedProcess([], 1, b"", b"canary")
        with self.assertRaises(worker.Failure) as failure:
            worker.launch("synthetic", "")
        self.assertNotIn("canary", str(failure.exception))

    def test_lease_upper_bound(self):
        for ttl in (0, 61):
            self.api.return_value = {"auth": {"lease_duration": ttl}}
            with self.assertRaises(worker.Failure):
                worker.login({})
