"""One version number: CHANGELOG.md, pyproject.toml and every blueprint agree."""

from __future__ import annotations

import tomllib

import pytest

from .compat import FILES, REPO, latest_version


def test_pyproject_version_matches_changelog():
    project = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]
    assert project["version"] == latest_version()


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_blueprint_description_shows_version(path):
    assert f"Version {latest_version()}" in path.read_text()
