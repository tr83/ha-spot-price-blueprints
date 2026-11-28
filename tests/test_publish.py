"""Published-repo metadata: re-import URLs and README import buttons."""

from __future__ import annotations

from urllib.parse import quote

import pytest
import yaml

from .conftest import BLUEPRINTS, REPO

GITHUB = "https://github.com/tr83/ha-spot-price-blueprints"
FILES = sorted((BLUEPRINTS / "automation" / "spot_price").glob("*.yaml"))


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))


def _source_url(path):
    return f"{GITHUB}/blob/main/{path.relative_to(REPO).as_posix()}"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_blueprint_source_url_points_to_repo(path):
    meta = yaml.load(path.read_text(), Loader=_Loader)["blueprint"]
    assert meta.get("source_url") == _source_url(path)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_readme_has_import_button(path):
    link = ("https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url="
            + quote(_source_url(path), safe=""))
    assert link in (REPO / "README.md").read_text()


def test_readme_has_no_unpublished_placeholder():
    assert "added when the repository is published" not in (REPO / "README.md").read_text()
