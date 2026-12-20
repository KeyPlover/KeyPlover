"""Real SQLite coordination with competing local synthetic editors."""

import copy
import json
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lab.common import Failure
from lab.profiles import load
from lab.team import approved, edit, events, revision, transaction, transition

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "examples/project.json"


class Team(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "review.db"
        self.spec = load(SPEC)
        self.ids = self.folder / "identities"
        self.command(
            "init", "--directory", self.ids, "--environment", "dev", "--spec", SPEC
        )

    def command(self, *args, ok=True):
        result = subprocess.run(
            [ROOT / "kplo", "team", self.path, *args],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        return result.stdout

    def change(self, **fields):
        proposal = copy.deepcopy(self.spec)
        proposal["environments"]["dev"]["preview"].update(fields)
        return proposal

    def race(self, a, b):
        barrier = threading.Barrier(2)

        def run(actor, proposal):
            barrier.wait(timeout=5)
            try:
                with transaction(self.path) as db:
                    return edit(db, 1, actor, proposal)
            except Failure as err:
                return str(err)

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, ["alice", "bob"], [a, b]))

    def test_merge_independent_fields(self):
        self.assertCountEqual(
            self.race(self.change(LABEL="one"), self.change(SUFFIX="two")), [2, 3]
        )
        with transaction(self.path) as db:
            self.assertEqual(revision(db)[2], self.change(LABEL="one", SUFFIX="two"))
            self.assertEqual(revision(db, 1)[2], self.spec)

    def test_same_field_exactly_one_winner(self):
        self.assertCountEqual(
            self.race(self.change(LABEL="one"), self.change(LABEL="two")),
            [2, "conflict on LABEL"],
        )
        with transaction(self.path) as db:
            self.assertEqual(revision(db)[0], 2)

    def test_invalid_combination_rejected(self):
        one = self.change(LABEL="${SUFFIX}")
        two = self.change(SUFFIX="${LABEL}")
        self.assertCountEqual(self.race(one, two), [2, "cyclic reference"])

    def test_scope_and_roles(self):
        proposal = self.change(LABEL="one")
        proposal["environments"]["staging"]["preview"]["SUFFIX"] = "wrong"
        with transaction(self.path) as db:
            for actor, spec in [("bob", proposal), ("casey", self.change(LABEL="one"))]:
                with self.assertRaises(Failure):
                    edit(db, 1, actor, spec)
            with self.assertRaises(Failure):
                transition(db, 1, "bob", "submit")
            transition(db, 1, "alice", "submit")
            for actor, action in (
                ("alice", "approve"),
                ("casey", "approve"),
                ("bob", "review"),
            ):
                with self.assertRaises(Failure):
                    transition(db, 1, actor, action)
            transition(db, 1, "casey", "review")
            with self.assertRaises(Failure):
                transition(db, 1, "drew", "approve")
            transition(db, 1, "casey", "request-changes")
            with self.assertRaises(Failure):
                transition(db, 1, "casey", "approve")
        with self.assertRaises(Failure):
            approved(self.path, 1, "dev", self.ids / "runner.kp-id")

    def test_approval_pinned_to_head(self):
        with transaction(self.path) as db:
            transition(db, 1, "alice", "submit")
            transition(db, 1, "casey", "review")
            transition(db, 1, "casey", "approve")
        self.assertEqual(
            approved(self.path, 1, "dev", self.ids / "runner.kp-id"), self.spec
        )
        with self.assertRaises(Failure):
            approved(self.path, 1, "staging", self.ids / "runner.kp-id")
        with transaction(self.path) as db:
            edit(db, 1, "bob", self.change(LABEL="edited"))
            with self.assertRaises(Failure):
                transition(db, 1, "casey", "approve")
        for rev in (1, 2):
            with self.assertRaises(Failure):
                approved(self.path, rev, "dev", self.ids / "runner.kp-id")

    def test_review_copy_failure_rolls_back(self):
        self.command(
            "submit", "--revision", "1", "--credential", self.ids / "alice.kp-id"
        )
        out = self.folder / "copy.json"
        out.touch()
        result = subprocess.run(
            [
                ROOT / "kplo",
                "team",
                self.path,
                "review",
                "--revision",
                "1",
                "--credential",
                self.ids / "casey.kp-id",
                "--out",
                out,
            ],
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        with transaction(self.path) as db:
            self.assertEqual(events(db, 1)[-1], ("alice", "submit"))

    def test_rework_and_cli_history(self):
        self.command(
            "submit", "--revision", "1", "--credential", self.ids / "alice.kp-id"
        )
        self.command(
            "review",
            "--revision",
            "1",
            "--credential",
            self.ids / "casey.kp-id",
            "--out",
            self.folder / "one",
        )
        self.command(
            "request-changes",
            "--revision",
            "1",
            "--credential",
            self.ids / "casey.kp-id",
        )
        proposal = self.change(LABEL="private-marker")
        path = self.folder / "proposal"
        path.write_text(json.dumps(proposal))
        self.command(
            "edit",
            "--revision",
            "1",
            "--credential",
            self.ids / "bob.kp-id",
            "--spec",
            path,
        )
        self.command(
            "submit", "--revision", "2", "--credential", self.ids / "bob.kp-id"
        )
        review = self.command(
            "review",
            "--revision",
            "2",
            "--credential",
            self.ids / "drew.kp-id",
            "--out",
            self.folder / "two",
        )
        self.assertIn("since_previous_revision", review)
        self.assertEqual(load(self.folder / "two"), proposal)
        self.command(
            "approve", "--revision", "2", "--credential", self.ids / "drew.kp-id"
        )
        history = self.command("history", "--credential", self.ids / "audit.kp-id")
        self.assertNotIn("private-marker", history + review)
        self.assertEqual(json.loads(history)[-1]["event"], "approve")
        self.assertEqual(
            approved(self.path, 2, "dev", self.ids / "runner.kp-id"), proposal
        )

    def test_competing_decisions_close_once(self):
        with transaction(self.path) as db:
            transition(db, 1, "alice", "submit")
            for actor in ("casey", "drew"):
                transition(db, 1, actor, "review")
        barrier = threading.Barrier(2)

        def decide(actor, action):
            barrier.wait(timeout=5)
            try:
                with transaction(self.path) as db:
                    transition(db, 1, actor, action)
                return action
            except Failure as err:
                return str(err)

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(
                pool.map(decide, ("casey", "drew"), ("approve", "request-changes"))
            )
        self.assertEqual(outcomes.count("review is closed"), 1)
        with transaction(self.path) as db:
            self.assertEqual(len(events(db, 1)), 5)
            self.assertIn(events(db, 1)[-1][1], outcomes)

    def test_changed_body_cannot_be_approved(self):
        with transaction(self.path) as db:
            transition(db, 1, "alice", "submit")
            transition(db, 1, "casey", "review")
            db.execute(
                "UPDATE revisions SET body=? WHERE id=1",
                (json.dumps(self.change(LABEL="changed")),),
            )
        with transaction(self.path) as db, self.assertRaises(Failure):
            transition(db, 1, "casey", "approve")
