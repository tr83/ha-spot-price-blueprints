"""The optional price chart example (examples/price-chart/)."""

from __future__ import annotations

from datetime import date, timedelta

import yaml
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import BASE_INPUTS, REPO
from .prices import flat, make_day, slots_in_day

EXAMPLE = REPO / "examples" / "price-chart"
SENSOR = "sensor.spot_price_with_vat"
DAY = date(2026, 1, 15)
NEXT = date(2026, 1, 16)


def package(**settings) -> dict:
    text = (EXAMPLE / "spot_price_chart.yaml").read_text()
    text = text.replace("YOUR_NORD_POOL_ENTRY_ID", BASE_INPUTS["nordpool_entry"])
    cfg = yaml.safe_load(text)
    for key, value in settings.items():
        cfg["template"][0]["actions"][0]["variables"][key] = value
    return cfg


async def refresh(hass: HomeAssistant, freezer, at: str, **settings) -> None:
    freezer.move_to(at)
    assert await async_setup_component(hass, "template", {"template": package(**settings)["template"]})
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.now().replace(second=45, microsecond=0))
    await hass.async_block_till_done()


async def test_current_price_with_vat_and_margin(hass, freezer, nordpool):
    nordpool.days[DAY] = flat(DAY, 100.0)
    await refresh(hass, freezer, "2026-01-15 10:15:00+02:00", vat=25.5, margin=0.5)
    state = hass.states.get(SENSOR)
    assert float(state.state) == round(100 / 10 * 1.255 + 0.5, 2)
    assert state.attributes["unit_of_measurement"] == "snt/kWh"


async def test_lists_today_from_midnight_and_tomorrow_once_published(hass, freezer, nordpool):
    nordpool.days[DAY] = make_day(DAY, [float(i) for i in range(slots_in_day(DAY))])
    nordpool.days[NEXT] = flat(NEXT, 50.0)
    await refresh(hass, freezer, "2026-01-15 14:15:00+02:00")
    attrs = hass.states.get(SENSOR).attributes
    starts = [dt_util.as_local(dt_util.parse_datetime(s)) for s in attrs["starts"]]
    assert starts[0].date() == DAY and starts[0].hour == 0 and starts[0].minute == 0
    assert starts[-1].date() == NEXT
    assert len(attrs["prices"]) == len(starts) == slots_in_day(DAY) + slots_in_day(NEXT)
    assert all(b - a == timedelta(minutes=15) for a, b in zip(starts, starts[1:]))


async def test_picks_the_chosen_area(hass, freezer, nordpool):
    nordpool.days[DAY] = {**flat(DAY, 100.0, area="SE3"), **flat(DAY, 20.0, area="SE4")}
    await refresh(hass, freezer, "2026-01-15 10:15:00+02:00", area="SE4", vat=0)
    assert float(hass.states.get(SENSOR).state) == 2.0


async def test_card_reads_the_example_sensor():
    card = yaml.safe_load((EXAMPLE / "card.yaml").read_text())
    assert card["type"] == "custom:apexcharts-card"
    assert [s["entity"] for s in card["series"]] == [SENSOR]
    assert package()["recorder"]["exclude"]["entities"] == [SENSOR]
