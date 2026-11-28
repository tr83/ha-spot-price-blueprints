"""Updates must not break automations people already created.

Re-importing a blueprint keeps every automation's saved inputs. Removing or
renaming an input, making one required, changing its selector type or raising
the minimum HA version breaks those automations. Such a change needs a new
major version: add it to CHANGELOG.md, then `uv run python -m tests.compat`
writes the new tests/compat/v<major>.json.
"""

from __future__ import annotations

import json

import pytest

from .compat import current, latest_version, snapshot_path


def _snapshot():
    major = latest_version().split(".")[0]
    path = snapshot_path(major)
    assert path.exists(), f"no compatibility snapshot for major version {major}: run `uv run python -m tests.compat`"
    return json.loads(path.read_text())


BREAKING = "breaking change for existing automations - needs a new major version (see tests/test_compat.py)"


@pytest.fixture(scope="module")
def pair():
    return _snapshot(), current()


def test_no_blueprint_removed(pair):
    old, now = pair
    assert set(old) <= set(now), BREAKING


def test_no_input_removed_or_renamed(pair):
    old, now = pair
    for bp, spec in old.items():
        missing = set(spec["inputs"]) - set(now[bp]["inputs"])
        assert not missing, f"{bp}: inputs {sorted(missing)} gone - {BREAKING}"


def test_optional_inputs_stay_optional(pair):
    old, now = pair
    for bp, spec in old.items():
        for key, was in spec["inputs"].items():
            if not was["required"] and key in now[bp]["inputs"]:
                assert not now[bp]["inputs"][key]["required"], f"{bp}.{key} lost its default - {BREAKING}"


def test_new_inputs_have_defaults(pair):
    old, now = pair
    for bp, spec in now.items():
        for key, is_ in spec["inputs"].items():
            if key not in old.get(bp, {}).get("inputs", {}):
                assert not is_["required"], f"{bp}.{key} is new and has no default - {BREAKING}"


def test_selector_types_unchanged(pair):
    old, now = pair
    for bp, spec in old.items():
        for key, was in spec["inputs"].items():
            if key in now[bp]["inputs"]:
                assert now[bp]["inputs"][key]["selector"] == was["selector"], f"{bp}.{key} selector changed - {BREAKING}"


def test_min_version_not_raised(pair):
    old, now = pair
    for bp, spec in old.items():
        assert now[bp]["min_version"] == spec["min_version"], f"{bp} min_version changed - {BREAKING}"
