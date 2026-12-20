"""Synthetic import and single-writer journal. Never accept user-selected paths."""

import json

from .common import CURRENT, FIELDS, HISTORY, Failure, api, require


def import_record(raw):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "duplicate field")
        return dict(pairs)

    try:
        record = json.loads(raw, object_pairs_hook=unique)
    except ValueError:
        raise Failure("invalid JSON") from None
    require(
        isinstance(record, dict) and set(record) == FIELDS,
        "unsupported or missing field",
    )
    require(
        all(
            isinstance(v, str) and "\x00" not in v and len(v.encode()) <= 65536
            for v in record.values()
        ),
        "invalid field value",
    )
    require(record["DEMO_TOKEN"].startswith("kp_test_"), "synthetic fixtures only")
    return record


def preview(current, raw):
    proposed = import_record(raw)
    return sorted(key for key in FIELDS if proposed[key] != current.get(key))


def rollback(old, current):
    # Only non-credential fields can be restored. Keep the current grant.
    return {"DEMO_TOKEN": current["DEMO_TOKEN"], "DEMO_MESSAGE": old["DEMO_MESSAGE"]}


class Publisher:
    def __init__(self, root):
        self.root = root

    def current(self):
        return api(CURRENT, token=self.root)["data"]

    def version(self, number=None):
        path = HISTORY if number is None else f"{HISTORY}?version={number}"
        entry = api(path, token=self.root)["data"]
        require(
            entry["metadata"]["version"] == entry["data"]["revision"],
            "journal mismatch",
        )
        return entry["data"]

    def stage(self, values, base):
        values = import_record(json.dumps(values))
        previous = self.version(base)["values"] if base else None
        if base:
            require(self.current() == previous, "publication pending or stale base")
        entry = {"revision": base + 1, "values": values}
        api(HISTORY, {"options": {"cas": base}, "data": entry}, self.root)
        return entry["revision"]

    def publish(self, number):
        entry = self.version()
        require(entry["revision"] == number, "superseded revision")
        target = import_record(json.dumps(entry["values"]))
        if number > 1:
            live = self.current()
            if live == target:
                return False
            require(live == self.version(number - 1)["values"], "unexpected live drift")
        api(CURRENT, target, self.root)
        require(self.current() == target, "publication failed")
        return True
