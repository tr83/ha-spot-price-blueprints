"""Cross-blueprint checks: shared block drift, YAML hygiene, loading, min_version."""

from __future__ import annotations

import pytest
import yaml

from .conftest import BASE_INPUTS, BLUEPRINTS, CLIMATE, setup_blueprint

FILES = sorted((BLUEPRINTS / "automation" / "spot_price").glob("*.yaml"))
MIN_VERSION = "2025.8.0"  # nordpool.get_price_indices_for_date (2025.8); variable scoping (2025.4)
BEGIN, END = "# BEGIN shared-price-horizon", "# END shared-price-horizon"
REQUIRED = {
    "appliance_price_alert": {**BASE_INPUTS, "appliance_name": "Dishwasher"},
    "price_aware_cooling": {**BASE_INPUTS, "climate_entity": CLIMATE},
    "price_aware_heating": {**BASE_INPUTS, "climate_entity": CLIMATE},
}


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that understands !input and rejects duplicate keys."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep)


StrictLoader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))


def _block(text: str) -> str:
    start = text.index(BEGIN)
    return text[start : text.index(END, start)]


def test_three_blueprints():
    assert [f.stem for f in FILES] == sorted(REQUIRED)


def test_shared_block_identical():
    blocks = [_block(f.read_text()) for f in FILES]
    assert blocks[0].strip()
    assert all(b == blocks[0] for b in blocks)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_no_duplicate_keys(path):
    yaml.load(path.read_text(), Loader=StrictLoader)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_min_version_set(path):
    data = yaml.load(path.read_text(), Loader=StrictLoader)
    assert data["blueprint"]["homeassistant"]["min_version"] == MIN_VERSION


@pytest.mark.parametrize("name", sorted(REQUIRED))
async def test_every_blueprint_loads_with_defaults(hass, name):
    eid = await setup_blueprint(hass, name, REQUIRED[name])
    state = hass.states.get(eid)
    assert state is not None and state.state == "on"


# pynordpool.const.AREAS — a typo in free text would raise a config error on every run.
NORDPOOL_AREAS = ["EE", "LT", "LV", "AT", "BE", "FR", "GER", "NL", "PL", "DK1", "DK2",
                  "FI", "NO1", "NO2", "NO3", "NO4", "NO5", "SE1", "SE2", "SE3", "SE4",
                  "BG", "TEL", "SYS"]


def _all_inputs(inputs: dict) -> dict:
    out = {}
    for key, spec in inputs.items():
        out.update(_all_inputs(spec["input"]) if "input" in spec else {key: spec})
    return out


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_area_is_a_select_of_valid_codes(path):
    data = yaml.load(path.read_text(), Loader=StrictLoader)
    area = _all_inputs(data["blueprint"]["input"])["area"]
    options = area["selector"]["select"]["options"]
    assert area["default"] == ""
    assert [o["value"] for o in options] == ["", *NORDPOOL_AREAS]
