"""Price-aware heating blueprint."""

from __future__ import annotations

from datetime import date

from .conftest import BASE_INPUTS, CLIMATE, run, setup_blueprint
from .prices import hourly_profile

DAY = date(2026, 1, 15)
NEXT = date(2026, 1, 16)
AFTERNOON = "2026-01-15 14:00:00+02:00"

HEAT = {
    **BASE_INPUTS,
    "climate_entity": CLIMATE,
    "room_sensors": ["sensor.room_a"],
    "test_mode": True,
}
LIVE = {**HEAT, "test_mode": False}


def hours(base: float = 80.0, **over: float) -> list[float]:
    per_hour = [base] * 24
    for key, value in over.items():
        per_hour[int(key[1:])] = value
    return per_hour


def set_prices(nordpool, today, tomorrow=None, day=DAY, nxt=NEXT):
    nordpool.days[day] = hourly_profile(day, today)
    nordpool.days[nxt] = hourly_profile(
        nxt, tomorrow if tomorrow is not None else hours(h2=20, h3=20, h4=20, h5=20)
    )


def room(hass, value) -> None:
    hass.states.async_set("sensor.room_a", str(value), {"unit_of_measurement": "°C"})


async def decide(hass, notes, inputs=HEAT) -> tuple[str, str]:
    eid = await setup_blueprint(hass, "price_aware_heating", inputs)
    await run(hass, eid)
    lines = notes.persistent[-1].data["message"].splitlines()
    return lines[0], lines[1].removeprefix("Rule: ")


async def test_cool_mode_untouched(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23)
    room(hass, 18.0)
    assert await decide(hass, notes) == ("Would: no change", "other_mode")


async def test_off_season_turns_off_heat(hass, freezer, nordpool, climate, notes):
    freezer.move_to("2026-07-15 14:00:00+03:00")
    set_prices(nordpool, hours(), day=date(2026, 7, 15), nxt=date(2026, 7, 16))
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    assert await decide(hass, notes) == ("Would: turn off", "off_season")


async def test_never_below_overrides_price(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("off")
    room(hass, 18.5)
    assert await decide(hass, notes) == ("Would: heat to 21.0 °C", "never_below")


async def test_expensive_lower(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    result = await decide(hass, notes, {**HEAT, "lower_by": 1})
    assert result == ("Would: heat to 20.0 °C", "expensive_lower")


async def test_expensive_lower_clamped(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    result = await decide(hass, notes, {**HEAT, "lower_by": 4, "never_below": 18})
    assert result == ("Would: heat to 18.0 °C", "expensive_lower")


async def test_expensive_off(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("heat", temperature=21)
    room(hass, 20.5)
    result = await decide(hass, notes, {**HEAT, "expensive_action": "off"})
    assert result == ("Would: turn off", "expensive_off")


async def test_expensive_off_hysteresis(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("heat", temperature=21)
    room(hass, 19.6)
    result = await decide(hass, notes, {**HEAT, "expensive_action": "off"})
    assert result == ("Would: no change", "never_below_hysteresis")


async def test_preheat_before_peak(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=20, h15=20, h16=20, h17=20, h18=150), hours())
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    assert await decide(hass, notes) == ("Would: heat to 22.0 °C", "preheat")


async def test_no_preheat_peak_too_far(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=20, h15=20, h16=20, h17=20, h22=150), hours())
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    assert await decide(hass, notes) == ("Would: no change", "comfort")


async def test_no_preheat_in_quiet_hours(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=20, h15=20, h16=20, h17=20, h18=150), hours())
    climate.set("heat", temperature=21)
    room(hass, 21.0)
    result = await decide(
        hass, notes,
        {**HEAT, "quiet_enabled": True, "quiet_start": "13:00:00", "quiet_end": "15:00:00"},
    )
    assert result == ("Would: no change", "comfort")


async def test_comfort_default(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    room(hass, 20.0)
    assert await decide(hass, notes) == ("Would: heat to 21.0 °C", "comfort")


async def test_live_one_command(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    room(hass, 20.0)
    eid = await setup_blueprint(hass, "price_aware_heating", LIVE)
    await run(hass, eid)
    assert climate.calls == [
        ("set_hvac_mode", {"entity_id": [CLIMATE], "hvac_mode": "heat"}),
        ("set_temperature", {"entity_id": [CLIMATE], "temperature": 21.0}),
    ]


async def test_live_min_on_blocks_expensive_off(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("heat", temperature=21, changed_minutes_ago=5)
    room(hass, 21.0)
    eid = await setup_blueprint(
        hass, "price_aware_heating", {**LIVE, "expensive_action": "off"}
    )
    await run(hass, eid)
    assert climate.calls == []


async def test_live_override_notifies(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    room(hass, 18.0)
    eid = await setup_blueprint(
        hass, "price_aware_heating", {**LIVE, "notify_service": "notify.test_phone"}
    )
    await run(hass, eid)
    assert notes.phone[0].data["message"].startswith("Heating to 21.0 °C\nRule: never_below")


async def test_room_dropping_below_limit_triggers_run(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    room(hass, 19.5)
    await setup_blueprint(hass, "price_aware_heating", HEAT)
    await hass.async_block_till_done()
    assert notes.persistent == []
    room(hass, 18.5)
    await hass.async_block_till_done()
    assert notes.persistent[-1].data["message"].splitlines()[1] == "Rule: never_below"



async def test_heating_device_rounding_no_repeat(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("heat", temperature=21, target_temp_step=1)
    room(hass, 20.0)
    eid = await setup_blueprint(hass, "price_aware_heating", {**LIVE, "comfort_target": 20.5})
    await run(hass, eid)
    assert climate.calls == []


async def test_lowered_target_held_within_price_band(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=115.5))  # 14.50 snt, just under the limit
    climate.set("heat", temperature=20)  # lowered during the previous, expensive slot
    room(hass, 21.0)
    eid = await setup_blueprint(hass, "price_aware_heating", {**LIVE, "lower_by": 1})
    await run(hass, eid)
    assert climate.calls == []


async def test_preheat_continues_until_peak(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h17=150))  # now normal (not cheap), peak in 3 h
    climate.set("heat", temperature=22)  # pre-heating started in an earlier cheap slot
    room(hass, 21.5)
    eid = await setup_blueprint(hass, "price_aware_heating", LIVE)
    await run(hass, eid)
    assert climate.calls == []
