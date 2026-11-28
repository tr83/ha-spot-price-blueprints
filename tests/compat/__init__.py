"""Compatibility snapshots of blueprint inputs, one file per major version.

Regenerate (only when starting a new major version):
    uv run python -m tests.compat
"""

from __future__ import annotations

import json
import pathlib
import re

import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
FILES = sorted((REPO / "blueprints" / "automation" / "spot_price").glob("*.yaml"))
HERE = pathlib.Path(__file__).resolve().parent


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))


def _flat(inputs: dict):
    for key, spec in inputs.items():
        if "input" in spec:  # a section
            yield from _flat(spec["input"])
        else:
            yield key, spec


def current() -> dict:
    """What existing automations depend on, per blueprint."""
    out = {}
    for path in FILES:
        bp = yaml.load(path.read_text(), Loader=_Loader)["blueprint"]
        out[path.stem] = {
            "min_version": bp["homeassistant"]["min_version"],
            "inputs": {
                key: {"required": "default" not in spec,
                      "selector": next(iter(spec.get("selector") or {"none": None}))}
                for key, spec in _flat(bp["input"])
            },
        }
    return out


def latest_version() -> str:
    """Newest released version in CHANGELOG.md ("## [1.2.3] - date")."""
    match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", (REPO / "CHANGELOG.md").read_text(), re.M)
    if not match:
        raise AssertionError("CHANGELOG.md has no '## [x.y.z] - date' entry")
    return match.group(1)


def snapshot_path(major: str) -> pathlib.Path:
    return HERE / f"v{major}.json"

