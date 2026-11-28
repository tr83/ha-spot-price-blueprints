"""Appliance price alert blueprint."""

from __future__ import annotations

from datetime import date

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .conftest import BASE_INPUTS, run, setup_blueprint
from .prices import flat, hourly_profile

TODAY = date(2026, 11, 27)
TOMORROW = date(2026, 11, 28)
EVENING = "2026-11-27 20:00:00+02:00"

DISHWASHER = {**BASE_INPUTS, "appliance_name": "Dishwasher", "cycle_minutes": 120}


def _cheap_tomorrow_night() -> dict:
    per_hour = [200.0] * 24
    per_hour[2] = per_hour[3] = 20.0
    return hourly_profile(TOMORROW, per_hour)


async def _alert(hass, inputs=DISHWASHER) -> str:
    eid = await setup_blueprint(hass, "appliance_price_alert", inputs)
    await run(hass, eid)
    return eid


async def test_uses_tomorrow_prices_across_midnight(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 200)
    nordpool.days[TOMORROW] = _cheap_tomorrow_night()
    await _alert(hass)
    msg = notes.persistent[-1].data["message"]
    assert "Dishwasher: cheapest start tonight 02:00" in msg
    assert "Using today's prices only" not in msg


async def test_today_only_when_tomorrow_raises(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = hourly_profile(TODAY, [200.0] * 22 + [50.0, 200.0])
    nordpool.days[TOMORROW] = ServiceValidationError("not yet")
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60})
    msg = notes.persistent[-1].data["message"]
    assert "cheapest start today 22:00" in msg
    assert msg.endswith("Using today's prices only.")


async def test_today_only_when_tomorrow_empty(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = hourly_profile(TODAY, [200.0] * 22 + [50.0, 200.0])
    nordpool.days[TOMORROW] = {"FI": []}
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60})
    msg = notes.persistent[-1].data["message"]
    assert "cheapest start today 22:00" in msg
    assert msg.endswith("Using today's prices only.")


async def test_tomorrow_not_requested_before_1330(hass, freezer, nordpool, notes):
    freezer.move_to("2026-11-27 10:00:00+02:00")
    nordpool.days[TODAY] = flat(TODAY, 100)
    await _alert(hass)
    assert [str(c.data["date"]) for c in nordpool.calls] == [str(TODAY)]


async def test_effective_price_includes_vat_and_margin(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 100)
    nordpool.days[TOMORROW] = flat(TOMORROW, 100)
    await _alert(hass, {**DISHWASHER, "vat_percent": 25.5, "margin": 0.5})
    msg = notes.persistent[-1].data["message"]
    assert "avg 13.05 snt/kWh" in msg  # 100/10 * 1.255 + 0.5


async def test_resolution_and_area_passed_to_nordpool(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 100, resolution=60, area="SE3")
    nordpool.days[TOMORROW] = flat(TOMORROW, 100, resolution=60, area="SE3")
    await _alert(hass, {**DISHWASHER, "resolution": "60", "area": "SE3"})
    assert nordpool.calls[0].data["areas"] == "SE3"  # string works on HA < 2026.6 too
    assert nordpool.calls[0].data["resolution"] == 60
    assert nordpool.calls[0].data["config_entry"] == "test_entry"
    assert "Dishwasher: cheapest start" in notes.persistent[-1].data["message"]


async def test_multi_area_entry_empty_area_uses_first(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    fi = [200.0] * 24
    fi[3] = 10.0
    se = [200.0] * 24
    se[5] = 10.0
    nordpool.days[TODAY] = {**flat(TODAY, 200), **flat(TODAY, 200, area="SE3")}
    nordpool.days[TOMORROW] = {
        **hourly_profile(TOMORROW, fi),
        **hourly_profile(TOMORROW, se, area="SE3"),
    }
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60})
    assert "areas" not in nordpool.calls[0].data  # omitted: [] is rejected before HA 2026.6
    assert "cheapest start tonight 03:00" in notes.persistent[-1].data["message"]


async def test_no_prices_today_skips_and_warns(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = HomeAssistantError("down")
    nordpool.days[TOMORROW] = flat(TOMORROW, 100)
    await _alert(hass)
    assert notes.persistent == []
    assert len(notes.log) == 1
    assert notes.log[0].data["level"] == "warning"
    assert "No Nord Pool prices for today" in notes.log[0].data["message"]


async def test_notify_service_also_used(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 200)
    nordpool.days[TOMORROW] = _cheap_tomorrow_night()
    await _alert(hass, {**DISHWASHER, "notify_service": "notify.test_phone"})
    assert len(notes.phone) == 1
    assert notes.phone[0].data["message"] == notes.persistent[-1].data["message"]


# ---------- Task 2: constraints, DST, negative prices ----------

from datetime import datetime  # noqa: E402

from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import (  # noqa: E402
    async_fire_time_changed,
)

from .prices import make_day, slots_in_day  # noqa: E402


def _hours(base: float = 200.0, **cheap: float) -> list[float]:
    """24 hourly prices; keyword h<N>=price overrides hour N."""
    per_hour = [base] * 24
    for key, value in cheap.items():
        per_hour[int(key[1:])] = value
    return per_hour


async def test_start_window_respected(hass, freezer, nordpool, notes):
    freezer.move_to("2026-11-27 13:45:00+02:00")
    nordpool.days[TODAY] = hourly_profile(TODAY, _hours(h17=80, h19=50))
    nordpool.days[TOMORROW] = hourly_profile(TOMORROW, _hours(h3=10))
    await _alert(
        hass,
        {**DISHWASHER, "appliance_name": "Sauna", "cycle_minutes": 60,
         "start_window_from": "16:00:00", "start_window_to": "22:00:00"},
    )
    assert "Sauna: cheapest start today 19:00" in notes.persistent[-1].data["message"]


async def test_start_window_wraps_midnight(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = hourly_profile(TODAY, _hours(h21=30))
    nordpool.days[TOMORROW] = hourly_profile(TOMORROW, _hours(h2=50))
    await _alert(
        hass,
        {**DISHWASHER, "cycle_minutes": 60,
         "start_window_from": "22:00:00", "start_window_to": "06:00:00"},
    )
    assert "cheapest start tonight 02:00" in notes.persistent[-1].data["message"]


async def test_finish_by(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 200)
    nordpool.days[TOMORROW] = hourly_profile(
        TOMORROW, _hours(h1=60, h2=60, h3=60, h5=10, h6=10, h7=10)
    )
    await _alert(
        hass,
        {**DISHWASHER, "cycle_minutes": 180,
         "finish_by_enabled": True, "finish_by": "07:00:00"},
    )
    assert "cheapest start tonight 01:00" in notes.persistent[-1].data["message"]


async def test_search_ahead_caps_horizon(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = hourly_profile(TODAY, _hours(h23=100))
    nordpool.days[TOMORROW] = hourly_profile(TOMORROW, _hours(h5=10))
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60, "search_ahead_hours": 6})
    assert "cheapest start today 23:00" in notes.persistent[-1].data["message"]


async def test_min_saving_skips_alert(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = flat(TODAY, 100)
    nordpool.days[TOMORROW] = flat(TOMORROW, 100)
    await _alert(hass, {**DISHWASHER, "min_saving_percent": 10})
    assert notes.persistent == []


async def test_negative_now_price(hass, freezer, nordpool, notes):
    freezer.move_to(EVENING)
    nordpool.days[TODAY] = hourly_profile(TODAY, _hours(h20=-10))
    nordpool.days[TOMORROW] = hourly_profile(TOMORROW, _hours(h3=-30))
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60, "vat_percent": 0})
    msg = notes.persistent[-1].data["message"]
    assert "cheapest start tonight 03:00 (avg -3.00 snt/kWh, −2.00 snt/kWh vs now)" in msg


async def test_dst_autumn_day(hass, freezer, nordpool, notes):
    # 2026-10-25: clocks go back 04:00 EEST -> 03:00 EET, local 03:00 occurs twice.
    today, tomorrow = date(2026, 10, 24), date(2026, 10, 25)
    freezer.move_to("2026-10-24 20:00:00+03:00")
    assert slots_in_day(tomorrow) == 100
    prices = [200.0] * 100
    prices[16:20] = [10.0] * 4  # 5th local hour = second 03:00 (EET)
    nordpool.days[today] = flat(today, 200)
    nordpool.days[tomorrow] = make_day(tomorrow, prices)
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60})
    assert "cheapest start tonight 03:00" in notes.persistent[-1].data["message"]


async def test_dst_spring_day(hass, freezer, nordpool, notes):
    # 2027-03-28: clocks go forward 03:00 EET -> 04:00 EEST, local 03:00 missing.
    today, tomorrow = date(2027, 3, 27), date(2027, 3, 28)
    freezer.move_to("2027-03-27 20:00:00+02:00")
    assert slots_in_day(tomorrow) == 92
    prices = [200.0] * 92
    prices[12:16] = [10.0] * 4  # 4th local hour = 04:00 EEST
    nordpool.days[today] = flat(today, 200)
    nordpool.days[tomorrow] = make_day(tomorrow, prices)
    await _alert(hass, {**DISHWASHER, "cycle_minutes": 60})
    assert "cheapest start tonight 04:00" in notes.persistent[-1].data["message"]


async def test_tomorrow_prices_trigger(hass, freezer, nordpool, notes):
    freezer.move_to("2026-11-27 14:29:50+02:00")
    nordpool.days[TODAY] = flat(TODAY, 200)
    nordpool.days[TOMORROW] = _cheap_tomorrow_night()
    await setup_blueprint(
        hass, "appliance_price_alert", {**DISHWASHER, "alert_on_tomorrow_prices": True}
    )
    freezer.move_to("2026-11-27 14:30:01+02:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert "cheapest start tonight 02:00" in notes.persistent[-1].data["message"]


async def test_tomorrow_prices_trigger_off_by_default(hass, freezer, nordpool, notes):
    freezer.move_to("2026-11-27 14:29:50+02:00")
    nordpool.days[TODAY] = flat(TODAY, 200)
    nordpool.days[TOMORROW] = _cheap_tomorrow_night()
    await setup_blueprint(hass, "appliance_price_alert", DISHWASHER)
    freezer.move_to("2026-11-27 14:30:01+02:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert notes.persistent == []
