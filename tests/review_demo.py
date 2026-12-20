"""Run a reviewed revision through the complete isolated developer lab."""

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "kplo"


def main():
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        db = folder / "review.db"

        def team(*args):
            subprocess.run([CLI, "team", db, *args], check=True)

        team("init", "--environment", "dev", "--spec", ROOT / "examples/project.json")
        for actor, field in (("alice", "LABEL"), ("bob", "SUFFIX")):
            path = folder / (actor + ".json")
            team("checkout", "--revision", "1", "--out", path)
            spec = json.loads(path.read_text())
            spec["environments"]["dev"]["preview"][field] = actor
            path.write_text(json.dumps(spec))
            team("edit", "--revision", "1", "--actor", actor, "--spec", path)
        team("submit", "--revision", "3", "--actor", "bob")
        review = folder / "review.json"
        team("review", "--revision", "3", "--actor", "casey", "--out", review)
        if json.loads(review.read_text())["environments"]["dev"]["preview"] != {
            "LABEL": "alice",
            "SUFFIX": "bob",
        }:
            raise RuntimeError("merged revision mismatch")
        demo = [
            CLI,
            "demo",
            "--environment",
            "dev",
            "--approved",
            db,
            "--revision",
            "3",
        ]
        refused = subprocess.run(demo, capture_output=True, check=False)
        if refused.returncode != 2 or b"approval required" not in refused.stderr:
            raise RuntimeError("unapproved revision accepted")
        team("approve", "--revision", "3", "--actor", "casey")
        subprocess.run(demo, check=True)


if __name__ == "__main__":
    main()
