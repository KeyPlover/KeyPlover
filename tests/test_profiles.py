"""Offline developer workflow and scope checks."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.common import Failure
from lab.profiles import changes, config, load, report, resolve, validate

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/project.json"


class Profiles(unittest.TestCase):
    def setUp(self):
        self.spec = load(EXAMPLE)
        self.base = self.spec["environments"]["dev"]["base"]

    def test_inheritance_and_mapping(self):
        values, origins = resolve(self.spec, "staging", "preview")
        self.assertEqual(values["MESSAGE"], "Staging\n")
        self.assertEqual(origins["LABEL"], "base")
        self.assertEqual(
            config(self.spec, "dev", "base", "kp_test_fake"),
            {
                "DEMO_MESSAGE": "  Development = 🪶\nsecond line\n",
                "DEMO_TOKEN": "kp_test_fake",
            },
        )

    def test_preview_isolated(self):
        self.base["LABEL"] = "private-marker"
        self.assertNotIn("private-marker", str(resolve(self.spec, "staging", "base")))
        self.assertNotIn("private-marker", json.dumps(report(self.spec, "dev")))

    def test_reject_unsafe_references(self):
        for value in (
            "${DEMO_TOKEN}",
            "${staging.LABEL}",
            "${HOME}",
            "$(bad)",
            "$LABEL",
            "\x00",
            "\ud800",
            "🪶" * 16385,
            False,
        ):
            with self.subTest(value_type=type(value)), self.assertRaises(Failure):
                self.base["MESSAGE"] = value
                validate(self.spec)

    def test_cycles_and_expansion(self):
        self.base.update(LABEL="${MESSAGE}", MESSAGE="${LABEL}")
        with self.assertRaises(Failure):
            validate(self.spec)
        self.base.update(LABEL="x" * 256, MESSAGE="${LABEL}" * 257)
        with self.assertRaises(Failure):
            validate(self.spec)

    def test_hidden_invalid_default(self):
        self.spec["defaults"]["LABEL"] = "${DEMO_TOKEN}"
        with self.assertRaises(Failure):
            validate(self.spec)

    def test_invalid_schema(self):
        for keys, value in [
            (["mapping", "MESSAGE"], "PATH"),
            (["defaults", "DEMO_TOKEN"], "literal"),
            (["environments", "dev", "preview", "DEMO_TOKEN"], "literal"),
            (["environments", "prod"], {}),
            (["version"], True),
        ]:
            spec = load(EXAMPLE)
            obj = spec
            for key in keys[:-1]:
                obj = obj[key]
            obj[keys[-1]] = value
            with self.assertRaises(Failure):
                validate(spec)

    def test_classification(self):
        for old, live, new, state in [
            (None, None, "", "add"),
            ("", "", "", "unchanged"),
            ("a", "a", None, "remove"),
            ("a", "a", "b", "update"),
            ("a", "b", "b", "converged"),
            ("a", "b", "a", "drift"),
            ("a", "b", "c", "conflict"),
        ]:
            rows = [{} if x is None else {"MESSAGE": x} for x in (old, live, new)]
            self.assertEqual(changes(*rows), {"MESSAGE": state})

    def test_token_only_update(self):
        self.spec["environments"]["dev"]["preview"] = {}
        operations = report(self.spec, "dev")["changes"]
        self.assertEqual(operations[1]["fields"], ["DEMO_TOKEN"])
        self.assertEqual(operations[2]["fields"], [])

    def test_cli_blocks_without_echo(self):
        def run(*args):
            return subprocess.run(
                [str(ROOT / "kplo"), *args], check=False, capture_output=True, text=True
            )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.json"
            self.base["LABEL"] = "private-marker"
            path.write_text(json.dumps(self.spec))
            result = run("plan", "--environment", "dev", "--observed", path)
            self.assertEqual(result.returncode, 3)
            self.assertTrue(json.loads(result.stdout)["blocked"])
            self.assertNotIn("private-marker", result.stdout + result.stderr)
            self.assertEqual(run("demo", "--spec", path).returncode, 2)
            for raw in (
                '{"a":"private-marker","a":1}',
                " " * 131073,
                "{private-marker",
            ):
                path.write_text(raw)
                result = run("validate", "--spec", path)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("private-marker", result.stdout + result.stderr)
