"""Resolve a deliberately narrow synthetic project format. Never execute expressions."""

import json
import re

from .common import Failure, require
from .configuration import import_record

NAMES = {"LABEL", "SUFFIX", "MESSAGE"}
MAPPING = {"MESSAGE": "DEMO_MESSAGE", "DEMO_TOKEN": "DEMO_TOKEN"}
ENVIRONMENTS = ("dev", "staging")
REFERENCE = re.compile(r"\$\{([A-Z_]+)\}")
LIMIT = 65536


def unique(items):
    require(len(items) == len(dict(items)), "duplicate JSON key")
    return dict(items)


def load(path):
    try:
        require(path.is_file(), "regular fixture file required")
        with path.open("rb") as f:
            raw = f.read(131073)
        require(len(raw) <= 131072, "fixture too large")
        spec = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    except (OSError, ValueError, RecursionError):
        raise Failure("unreadable synthetic JSON fixture") from None
    validate(spec)
    return spec


def validate(spec):
    require(
        type(spec) is dict
        and set(spec) == {"version", "project", "defaults", "environments", "mapping"},
        "unexpected project schema",
    )
    require(
        type(spec["version"]) is int
        and spec["version"] == 1
        and spec["project"] == "demo",
        "unsupported project or version",
    )
    require(spec["mapping"] == MAPPING, "unsupported field mapping")
    base = spec["defaults"]
    require(
        type(base) is dict and set(base) == NAMES | {"DEMO_TOKEN"}, "invalid defaults"
    )
    require(
        base["DEMO_TOKEN"] == {"generate": True}
        and base["DEMO_TOKEN"]["generate"] is True,
        "only generated tokens allowed",
    )
    require(
        all(type(base[k]) is str and "\x00" not in base[k] for k in NAMES),
        "invalid default field",
    )
    # Validate defaults even when all environments override them.
    resolve({"defaults": base, "environments": {"dev": {"base": {}}}}, "dev", "base")
    envs = spec["environments"]
    require(
        type(envs) is dict and set(envs) == set(ENVIRONMENTS), "invalid environment set"
    )
    for name in ENVIRONMENTS:
        layers = envs[name]
        require(
            type(layers) is dict and set(layers) == {"base", "preview"},
            "invalid layers",
        )
        for layer in layers.values():
            require(
                type(layer) is dict and set(layer) <= NAMES,
                "unknown or protected field",
            )
        for profile in ("base", "preview"):
            resolve(spec, name, profile)


def resolve(spec, environment, profile):
    require(
        environment in ENVIRONMENTS and profile in ("base", "preview"), "unknown scope"
    )
    layers = spec["environments"][environment]
    values = {k: spec["defaults"][k] for k in NAMES}
    origin = dict.fromkeys(NAMES, "defaults")
    for name in ("base", "preview"):
        for key, value in layers[name].items():
            values[key] = value
            origin[key] = name
        if name == profile:
            break

    cache = {}

    def expand(key, stack):
        require(key in NAMES, "reference outside permitted fields")
        require(key not in stack, "cyclic reference")
        if key in cache:
            return cache[key]
        text = values[key]
        require(type(text) is str and "\x00" not in text, "invalid text field")
        chunks = []
        end = 0
        used = 0
        for match in REFERENCE.finditer(text):
            literal = text[end : match.start()]
            require("$" not in literal, "unsupported expression")
            part = expand(match.group(1), stack | {key})
            used += len(literal) + len(part)
            require(used <= LIMIT, "expansion too large")
            chunks.extend([literal, part])
            end = match.end()
        require("$" not in text[end:], "unsupported expression")
        chunks.append(text[end:])
        result = "".join(chunks)
        try:
            require(len(result.encode()) <= LIMIT, "expanded field too large")
        except UnicodeError:
            raise Failure("invalid Unicode") from None
        cache[key] = result
        return result

    for key in sorted(NAMES):
        expand(key, set())
    return cache, origin


def changes(original, live, desired):
    """Three-way report. Absence and an explicit empty text value differ."""
    require(
        set(original) | set(live) | set(desired) <= NAMES, "invalid comparison field"
    )
    absent = object()
    report = {}
    for key in sorted(set(original) | set(live) | set(desired)):
        old, now, new = (row.get(key, absent) for row in (original, live, desired))
        if now == new:
            state = "unchanged" if old == now else "converged"
        elif old != now:
            state = "drift" if old == new else "conflict"
        else:
            state = "add" if now is absent else "remove" if new is absent else "update"
        report[key] = state
    return report


def config(spec, environment, profile, token):
    values, _ = resolve(spec, environment, profile)
    return import_record(
        json.dumps({"DEMO_MESSAGE": values["MESSAGE"], "DEMO_TOKEN": token})
    )


def report(spec, environment, observed=None):
    original, _ = resolve(spec, environment, "base")
    desired, origins = resolve(spec, environment, "preview")
    live = original if observed is None else resolve(observed, environment, "base")[0]
    diff = changes(original, live, desired)
    blocked = any(x in {"conflict", "drift"} for x in diff.values())
    return {
        "project": "demo",
        "environment": environment,
        "dry_run": True,
        "blocked": blocked,
        "fields": diff,
        "origins": origins,
        "mapping": MAPPING,
        "changes": [
            {"operation": "import", "fields": sorted(MAPPING.values())},
            {
                "operation": "update",
                "fields": sorted(
                    ["DEMO_TOKEN"]
                    + (
                        ["DEMO_MESSAGE"]
                        if live["MESSAGE"] != desired["MESSAGE"]
                        else []
                    )
                ),
            },
            {
                "operation": "rollback",
                "fields": ["DEMO_MESSAGE"]
                if original["MESSAGE"] != desired["MESSAGE"]
                else [],
            },
        ],
    }
